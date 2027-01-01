"""Deterministic Markdown-to-LaTeX converter and local `pdflatex` compiler.

Design decisions (6):
- Converts MarkDiff blocks into a standalone, compilable `.tex` script.
- Compiles `.tex` -> `.pdf` using the local `pdflatex` binary.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from backend.bib import (
    build_thebibliography,
    extract_cited_keys,
    replace_at_citations_with_latex,
)
from backend.models import Block

logger = logging.getLogger("markdiff.latex")

LATEX_PRESETS: dict[str, dict[str, str]] = {
    "article": {
        "label": "Standard Article",
        "description": "11pt, A4, 1-column, 1in margins",
        "documentclass": r"\documentclass[11pt,a4paper]{article}",
        "geometry": r"\usepackage[margin=1in]{geometry}",
        "note": "Standard article draft layout.",
    },
    "neurips": {
        "label": "NeurIPS (draft)",
        "description": "10pt, US Letter, 1-column (5.5in width)",
        "documentclass": r"\documentclass[10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,textwidth=5.5in,textheight=9in,centering]{geometry}",
        "note": "Drop official neurips_*.sty in papers/templates/ to use camera-ready styling.",
    },
    "iclr": {
        "label": "ICLR (draft)",
        "description": "10pt, US Letter, 1-column (5.5in width)",
        "documentclass": r"\documentclass[10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,textwidth=5.5in,textheight=9in,centering]{geometry}",
        "note": "Drop official iclr*_conference.sty in papers/templates/ for submission styling.",
    },
    "icml": {
        "label": "ICML (draft)",
        "description": "10pt, US Letter, 2-column",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.75in,columnsep=0.25in]{geometry}",
        "note": "Drop official icml*.sty in papers/templates/ for submission styling.",
    },
    "ijcai": {
        "label": "IJCAI (draft)",
        "description": "10pt, US Letter, 2-column",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.75in,columnsep=0.25in]{geometry}",
        "note": "Drop official ijcai*.sty in papers/templates/ for submission styling.",
    },
    "aaai": {
        "label": "AAAI (draft)",
        "description": "10pt, US Letter, 2-column",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.75in,columnsep=0.25in]{geometry}",
        "note": "Drop official aaai*.sty in papers/templates/ for submission styling.",
    },
    "ecai": {
        "label": "ECAI (draft)",
        "description": "10pt, A4, 2-column (uses ecai.cls if in templates/)",
        "documentclass": r"\documentclass[twocolumn,10pt,a4paper]{article}",
        "geometry": r"\usepackage[a4paper,margin=1.9cm,columnsep=0.7cm]{geometry}",
        "template_class": "ecai",
        "template_options": "",
        "note": "Drop official ecai.cls in papers/templates/ to switch automatically.",
    },
    "aamas": {
        "label": "AAMAS (draft)",
        "description": "10pt, US Letter, 2-column (uses acmart.cls if in templates/)",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.75in,columnsep=0.25in]{geometry}",
        "template_class": "acmart",
        "template_options": "sigconf",
        "note": "Drop official acmart.cls in papers/templates/ to switch automatically.",
    },
    "acm": {
        "label": "ACM (draft)",
        "description": "10pt, US Letter, 2-column (uses acmart.cls if in templates/)",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.75in,columnsep=0.25in]{geometry}",
        "template_class": "acmart",
        "template_options": "sigconf",
        "note": "Drop official acmart.cls in papers/templates/ to switch automatically.",
    },
    "ieee": {
        "label": "IEEE Conference (draft)",
        "description": "10pt, US Letter, 2-column (uses IEEEtran.cls if in templates/)",
        "documentclass": r"\documentclass[twocolumn,10pt,letterpaper]{article}",
        "geometry": r"\usepackage[letterpaper,margin=0.7in,columnsep=0.2in]{geometry}",
        "template_class": "IEEEtran",
        "template_options": "conference",
        "note": "Drop official IEEEtran.cls in papers/templates/ to switch automatically.",
    },
}


def list_latex_presets() -> list[dict[str, str]]:
    """Return ordered preset metadata for the Settings UI."""
    return [
        {"id": key, "label": spec["label"], "description": spec["description"]}
        for key, spec in LATEX_PRESETS.items()
    ]


def _resolve_template_class(
    preset: dict[str, str], workspace_dir: Path | None
) -> str | None:
    """Return a venue `\\documentclass` line if its `.cls` exists in `templates/`."""
    cls_name = preset.get("template_class")
    if not cls_name or workspace_dir is None:
        return None
    templates_dir = workspace_dir / "templates"
    if (templates_dir / f"{cls_name}.cls").is_file():
        opts = preset.get("template_options", "")
        opt_part = f"[{opts}]" if opts else ""
        return rf"\documentclass{opt_part}{{{cls_name}}}"
    return None


IMAGE_LINE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
UL_RE = re.compile(r"^[-*+]\s+(.*)$")
OL_RE = re.compile(r"^\d+\.\s+(.*)$")
QUOTE_RE = re.compile(r"^>\s?(.*)$")
FENCE_START_RE = re.compile(r"^```([A-Za-z0-9_+-]*)\s*$")

# Matches protected inline spans before escaping plain text.
INLINE_TOKEN_RE = re.compile(
    r"(\$(?!\s)(?:\\.|[^$\n])+?(?<!\s)\$)"  # inline math
    r"|(`[^`\n]+`)"  # inline code
    r"|(\*\*[^*\n]+\*\*)"  # bold
    r"|(\*[^*\n]+\*)"  # italic
)

LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


class LatexCompileError(RuntimeError):
    """Raised when `pdflatex` is unavailable or fails to compile."""


def escape_latex_text(text: str) -> str:
    """Escape LaTeX special characters in plain prose."""
    return "".join(LATEX_ESCAPES.get(ch, ch) for ch in text)


COLOR_SPAN_RE = re.compile(
    r'<span\s+style="color:(#2563eb|#dc2626);font-weight:600">(.*?)</span>'
)


def convert_inline_markdown(text: str, valid_cite_keys: set[str] | None = None) -> str:
    """Convert inline Markdown formatting while keeping math and `@key` citations."""
    # Convert MarkDiff table extreme-value color spans cleanly into xcolor commands.
    if "<span " in text:
        out_chunks: list[str] = []
        last = 0
        for cm in COLOR_SPAN_RE.finditer(text):
            if cm.start() > last:
                out_chunks.append(
                    convert_inline_markdown(text[last : cm.start()], valid_cite_keys)
                )
            color_name = "blue" if cm.group(1) == "#2563eb" else "red"
            inner_tex = convert_inline_markdown(cm.group(2), valid_cite_keys)
            out_chunks.append(rf"\textcolor{{{color_name}}}{{\textbf{{{inner_tex}}}}}")
            last = cm.end()
        if last < len(text):
            out_chunks.append(convert_inline_markdown(text[last:], valid_cite_keys))
        return "".join(out_chunks)

    parts: list[str] = []
    cursor = 0
    for match in INLINE_TOKEN_RE.finditer(text):
        if match.start() > cursor:
            prose = escape_latex_text(text[cursor : match.start()])
            if valid_cite_keys:
                prose = replace_at_citations_with_latex(prose, valid_cite_keys)
            parts.append(prose)

        math_tok, code_tok, bold_tok, italic_tok = match.groups()
        if math_tok is not None:
            parts.append(math_tok)
        elif code_tok is not None:
            parts.append(r"\texttt{" + escape_latex_text(code_tok[1:-1]) + "}")
        elif bold_tok is not None:
            parts.append(
                r"\textbf{"
                + convert_inline_markdown(bold_tok[2:-2], valid_cite_keys)
                + "}"
            )
        elif italic_tok is not None:
            parts.append(
                r"\textit{"
                + convert_inline_markdown(italic_tok[1:-1], valid_cite_keys)
                + "}"
            )
        cursor = match.end()

    if cursor < len(text):
        prose = escape_latex_text(text[cursor:])
        if valid_cite_keys:
            prose = replace_at_citations_with_latex(prose, valid_cite_keys)
        parts.append(prose)
    return "".join(parts)


def convert_block_body(content: str, valid_cite_keys: set[str] | None = None) -> str:
    """Convert a single Markdown block body into LaTeX body text."""
    lines = content.splitlines()
    out: list[str] = []
    i = 0
    in_ul = False
    in_ol = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append(r"\end{itemize}")
            in_ul = False
        if in_ol:
            out.append(r"\end{enumerate}")
            in_ol = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Blank line closes active lists.
        if not stripped:
            close_lists()
            out.append("")
            i += 1
            continue

        # Fenced code block.
        fence_match = FENCE_START_RE.match(stripped)
        if fence_match:
            close_lists()
            lang = fence_match.group(1)
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # consume closing fence if present
            lang_opt = f"[language={lang}]" if lang else ""
            out.append(f"\\begin{{lstlisting}}{lang_opt}")
            out.extend(code_lines)
            out.append(r"\end{lstlisting}")
            continue

        # Display math block `$$ ... $$`.
        if stripped.startswith("$$"):
            close_lists()
            if stripped.endswith("$$") and len(stripped) > 4:
                inner = stripped[2:-2].strip()
                out.append(r"\[")
                out.append(inner)
                out.append(r"\]")
                i += 1
                continue
            math_lines: list[str] = []
            remainder = stripped[2:].strip()
            if remainder:
                math_lines.append(remainder)
            i += 1
            while i < len(lines):
                cur = lines[i].strip()
                if cur.endswith("$$"):
                    before = cur[:-2].strip()
                    if before:
                        math_lines.append(before)
                    i += 1
                    break
                math_lines.append(lines[i])
                i += 1
            out.append(r"\[")
            out.extend(math_lines)
            out.append(r"\]")
            continue

        # Standalone figure line `![caption](figures/file.png)`.
        img_match = IMAGE_LINE_RE.match(stripped)
        if img_match:
            close_lists()
            caption = img_match.group(1).strip() or "Imported figure"
            path = img_match.group(2).strip().replace("\\", "/")
            out.append(r"\begin{figure}[htbp]")
            out.append(r"  \centering")
            out.append(rf"  \includegraphics[width=0.85\linewidth]{{{path}}}")
            out.append(rf"  \caption{{{convert_inline_markdown(caption)}}}")
            out.append(r"\end{figure}")
            i += 1
            continue

        # GFM Markdown table (header row + separator row `| --- | --- |` + body rows).
        if (
            stripped.startswith("|")
            and stripped.endswith("|")
            and i + 1 < len(lines)
            and re.match(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$", lines[i + 1].strip())
        ):
            close_lists()

            def _split_row(row_line: str) -> list[str]:
                inner = row_line.strip().strip("|")
                parts = re.split(r"(?<!\\)\|", inner)
                return [p.replace(r"\|", "|").strip() for p in parts]

            header_cells = _split_row(stripped)
            sep_cells = _split_row(lines[i + 1])
            alignments: list[str] = []
            for cell in sep_cells:
                if cell.startswith(":") and cell.endswith(":"):
                    alignments.append("c")
                elif cell.endswith(":"):
                    alignments.append("r")
                else:
                    alignments.append("l")
            ncols = max(len(header_cells), len(alignments))
            while len(alignments) < ncols:
                alignments.append("l")
            while len(header_cells) < ncols:
                header_cells.append("")

            col_spec = "|".join(alignments)
            out.append(r"\begin{table}[htbp]")
            out.append(r"  \centering")
            out.append(rf"  \begin{{tabular}}{{{col_spec}}}")
            out.append(r"    \hline")
            header_tex = " & ".join(
                convert_inline_markdown(c, valid_cite_keys) for c in header_cells
            )
            out.append(rf"    {header_tex} \\")
            out.append(r"    \hline")
            i += 2
            while i < len(lines):
                row_s = lines[i].strip()
                if not (row_s.startswith("|") and row_s.endswith("|")):
                    break
                row_cells = _split_row(row_s)
                while len(row_cells) < ncols:
                    row_cells.append("")
                row_tex = " & ".join(
                    convert_inline_markdown(c, valid_cite_keys)
                    for c in row_cells[:ncols]
                )
                out.append(rf"    {row_tex} \\")
                i += 1
            out.append(r"    \hline")
            out.append(r"  \end{tabular}")
            out.append(r"\end{table}")
            continue

        # Headings.
        heading_match = HEADING_RE.match(stripped)
        if heading_match:
            close_lists()
            level = len(heading_match.group(1))
            title_tex = convert_inline_markdown(
                heading_match.group(2).strip(), valid_cite_keys
            )
            cmd_map = {
                1: "section",
                2: "subsection",
                3: "subsubsection",
                4: "paragraph",
            }
            out.append(rf"\{cmd_map[level]}{{{title_tex}}}")
            i += 1
            continue

        # Unordered list item.
        ul_match = UL_RE.match(stripped)
        if ul_match:
            if in_ol:
                out.append(r"\end{enumerate}")
                in_ol = False
            if not in_ul:
                out.append(r"\begin{itemize}")
                in_ul = True
            out.append(
                rf"  \item {convert_inline_markdown(ul_match.group(1), valid_cite_keys)}"
            )
            i += 1
            continue

        # Ordered list item.
        ol_match = OL_RE.match(stripped)
        if ol_match:
            if in_ul:
                out.append(r"\end{itemize}")
                in_ul = False
            if not in_ol:
                out.append(r"\begin{enumerate}")
                in_ol = True
            out.append(
                rf"  \item {convert_inline_markdown(ol_match.group(1), valid_cite_keys)}"
            )
            i += 1
            continue

        # Blockquote.
        quote_match = QUOTE_RE.match(stripped)
        if quote_match:
            close_lists()
            out.append(r"\begin{quote}")
            out.append(convert_inline_markdown(quote_match.group(1), valid_cite_keys))
            out.append(r"\end{quote}")
            i += 1
            continue

        # Regular paragraph line.
        close_lists()
        out.append(convert_inline_markdown(line, valid_cite_keys))
        i += 1

    close_lists()
    return "\n".join(out)


def blocks_to_latex(
    blocks: list[Block],
    *,
    title: str = "Untitled Research Draft",
    author: str = "Author",
    email: str | None = None,
    date: str | None = None,
    references_bib: str = "",
    preset: str = "article",
    workspace_dir: Path | None = None,
) -> str:
    """Convert ordered MarkDiff blocks into a standalone LaTeX document."""
    spec = LATEX_PRESETS.get(preset, LATEX_PRESETS["article"])
    template_docclass = _resolve_template_class(spec, workspace_dir)
    docclass_line = template_docclass or spec["documentclass"]

    header = [
        f"% MarkDiff Preset: {spec['label']}",
        f"% Note: {spec['note']}",
        docclass_line,
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{amsmath,amssymb,amsthm}",
        r"\usepackage{graphicx}",
        r"\usepackage{listings}",
        r"\usepackage{xcolor}",
    ]
    if not template_docclass and spec.get("geometry"):
        header.append(spec["geometry"])

    author_tex = escape_latex_text(author)
    if email and email.strip():
        author_tex += rf" \\ \texttt{{{escape_latex_text(email.strip())}}}"

    header.extend(
        [
            r"\usepackage{hyperref}",
            r"\lstset{",
            r"  basicstyle=\ttfamily\small,",
            r"  breaklines=true,",
            r"  frame=single,",
            r"  backgroundcolor=\color{gray!8}",
            r"}",
            rf"\title{{{escape_latex_text(title)}}}",
            rf"\author{{{author_tex}}}",
            (
                rf"\date{{{escape_latex_text(date.strip())}}}"
                if date and date.strip()
                else r"\date{\today}"
            ),
            "",
            r"\begin{document}",
            r"\maketitle",
            "",
        ]
    )

    cited_keys = extract_cited_keys([b.content for b in blocks])
    bib_block, valid_keys = build_thebibliography(
        references_bib, escape_latex_text, cited_keys=cited_keys
    )

    body: list[str] = []
    for block in blocks:
        body.append(f"% --- MarkDiff Block [{block.id}]: {block.title} ---")
        body.append(convert_block_body(block.content, valid_keys or None))
        body.append("")

    if bib_block:
        body.append(bib_block)
        body.append("")

    footer = [r"\end{document}", ""]
    return "\n".join(header + body + footer)


def find_pdflatex(override: str | None = None) -> str | None:
    """Locate the local `pdflatex` executable, respecting an optional override."""
    if override and override.strip():
        candidate = override.strip()
        if Path(candidate).is_file():
            return candidate
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
        return None
    return shutil.which("pdflatex")


def compile_latex_to_pdf(
    tex_source: str,
    workspace_dir: Path,
    *,
    pdflatex_override: str | None = None,
) -> bytes:
    """Compile a LaTeX script to PDF bytes using local `pdflatex`."""
    pdflatex = find_pdflatex(pdflatex_override)
    if not pdflatex:
        raise LatexCompileError(
            "Local `pdflatex` executable was not found on PATH. "
            "Install MiKTeX or TeX Live, or set a custom path in Settings."
        )

    with tempfile.TemporaryDirectory(prefix="markdiff_pdf_") as tmp:
        tmp_path = Path(tmp)
        tex_file = tmp_path / "draft.tex"
        tex_file.write_text(tex_source, encoding="utf-8")

        # Copy figures/ into temp dir so relative \includegraphics{figures/...} work.
        figures_src = workspace_dir / "figures"
        if figures_src.is_dir():
            shutil.copytree(figures_src, tmp_path / "figures", dirs_exist_ok=True)

        # Copy optional venue template files (.sty/.cls/.bst/.def) from templates/.
        templates_src = workspace_dir / "templates"
        if templates_src.is_dir():
            for item in templates_src.iterdir():
                if item.is_file():
                    shutil.copy2(item, tmp_path / item.name)

        cmd = [
            pdflatex,
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-output-directory",
            str(tmp_path),
            str(tex_file),
        ]

        t0 = time.perf_counter()
        last_stdout = ""
        for _ in range(2):
            try:
                result = subprocess.run(
                    cmd,
                    cwd=str(tmp_path),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=60,
                )
            except FileNotFoundError as exc:
                logger.error("pdflatex executable disappeared: %s", pdflatex)
                raise LatexCompileError(
                    f"Could not execute pdflatex at '{pdflatex}'. "
                    "Check your installation or Settings path override."
                ) from exc
            except subprocess.TimeoutExpired as exc:
                logger.error("pdflatex timed out after 60s in %s", workspace_dir.name)
                raise LatexCompileError(
                    "pdflatex timed out after 60s. Check for infinite macros or "
                    "missing packages waiting for interactive input."
                ) from exc

            last_stdout = result.stdout
            if result.returncode != 0:
                log_tail = "\n".join(last_stdout.splitlines()[-25:])
                logger.error(
                    "pdflatex failed (exit %s) in %s:\n%s",
                    result.returncode,
                    workspace_dir.name,
                    log_tail,
                )
                raise LatexCompileError(
                    f"pdflatex failed (exit code {result.returncode}):\n{log_tail}"
                )

        pdf_file = tmp_path / "draft.pdf"
        if not pdf_file.is_file():
            raise LatexCompileError("pdflatex finished but did not produce a PDF file.")
        pdf_bytes = pdf_file.read_bytes()
        elapsed = time.perf_counter() - t0
        logger.info(
            "pdflatex compiled %s (%d bytes) in %.2fs",
            workspace_dir.name,
            len(pdf_bytes),
            elapsed,
        )
        return pdf_bytes
