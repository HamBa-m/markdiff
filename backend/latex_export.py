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
    parse_bibtex,
    replace_at_citations_with_latex,
)
from backend.models import AuthorEntry, Block

logger = logging.getLogger("markdiff.latex")

LATEX_PRESETS: dict[str, dict[str, str]] = {
    "article": {
        "label": "Default (Standard Article)",
        "description": "11pt, A4, 1-column, 1in margins",
        "documentclass": r"\documentclass[11pt,a4paper]{article}",
        "geometry": r"\usepackage[margin=1in]{geometry}",
        "note": "Default article layout. Upload custom .cls/.sty/.bst templates via Templates.",
    },
}


def list_latex_presets() -> list[dict[str, str]]:
    """Return ordered built-in preset metadata for the Settings UI."""
    return [
        {"id": key, "label": spec["label"], "description": spec["description"]}
        for key, spec in LATEX_PRESETS.items()
    ]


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


def _format_authors_latex(
    authors: list[AuthorEntry] | None,
    fallback_author: str,
    fallback_email: str | None,
    *,
    use_ijcai_macros: bool = False,
) -> str:
    """Format single or multiple authors with deduplicated superscript affiliations."""
    cleaned: list[AuthorEntry] = []
    for entry in authors or []:
        name = entry.name.strip()
        affs = [a.strip() for a in entry.affiliations if a.strip()]
        emails = [e.strip() for e in entry.emails if e.strip()]
        if name or affs or emails:
            cleaned.append(AuthorEntry(name=name, affiliations=affs, emails=emails))

    if not cleaned:
        res = escape_latex_text(fallback_author)
        if fallback_email and fallback_email.strip():
            res += rf" \\ \texttt{{{escape_latex_text(fallback_email.strip())}}}"
        return res

    # Deduplicate affiliations in order of first appearance (1-indexed).
    aff_index: dict[str, int] = {}
    aff_list: list[str] = []
    for entry in cleaned:
        for aff in entry.affiliations:
            if aff not in aff_index:
                aff_index[aff] = len(aff_list) + 1
                aff_list.append(aff)

    has_multiple_affs = len(aff_list) > 1
    author_parts: list[str] = []
    all_emails: list[str] = []
    for entry in cleaned:
        label = escape_latex_text(entry.name or "Author")
        if entry.affiliations and (has_multiple_affs or len(cleaned) > 1):
            nums = ",".join(str(aff_index[a]) for a in entry.affiliations)
            label += f"$^{{{nums}}}$"
        author_parts.append(label)
        for em in entry.emails:
            if em not in all_emails:
                all_emails.append(em)

    if use_ijcai_macros:
        lines: list[str] = ["\n\\and\n".join(author_parts) + r"\\"]
        if aff_list:
            lines.append(r"\affiliations")
            for idx, aff in enumerate(aff_list, 1):
                prefix = f"$^{idx}$" if (has_multiple_affs or len(cleaned) > 1) else ""
                lines.append(rf"{prefix}{escape_latex_text(aff)}\\")
        if all_emails:
            lines.append(r"\emails")
            lines.append(", ".join(escape_latex_text(em) for em in all_emails))
        return "\n" + "\n".join(lines) + "\n"

    # Universal fallback (compiles in standard article and most venue classes).
    lines = [" \\and ".join(author_parts)]
    for idx, aff in enumerate(aff_list, 1):
        prefix = f"$^{idx}$" if (has_multiple_affs or len(cleaned) > 1) else ""
        lines.append(rf"{prefix}{escape_latex_text(aff)}")
    if all_emails:
        lines.append(
            r"\texttt{" + ", ".join(escape_latex_text(em) for em in all_emails) + "}"
        )
    return " \\\\\n".join(lines)


def blocks_to_latex(
    blocks: list[Block],
    *,
    title: str = "Untitled Research Draft",
    author: str = "Author",
    email: str | None = None,
    date: str | None = None,
    authors: list[AuthorEntry] | None = None,
    references_bib: str = "",
    preset: str = "article",
    workspace_dir: Path | None = None,
    main_template: dict[str, str] | None = None,
    bib_template: dict[str, str] | None = None,
) -> str:
    """Convert ordered MarkDiff blocks into a standalone LaTeX document."""
    default_spec = LATEX_PRESETS["article"]
    docclass_line = default_spec["documentclass"]
    extra_packages: list[str] = []
    use_default_geometry = True
    template_label = default_spec["label"]

    custom_preamble = ""
    if main_template:
        stem = str(main_template.get("stem") or Path(main_template["filename"]).stem)
        ext = str(
            main_template.get("extension") or Path(main_template["filename"]).suffix
        ).lower()
        opts = str(main_template.get("options") or "").strip()
        opt_part = f"[{opts}]" if opts else ""
        template_label = str(main_template.get("name") or main_template["filename"])
        custom_preamble = str(main_template.get("preamble") or "").strip()
        if ext == ".cls":
            docclass_line = rf"\documentclass{opt_part}{{{stem}}}"
            use_default_geometry = False
        elif ext == ".sty":
            # Drop default 11pt,a4paper so venue .sty files control page size/font.
            docclass_line = r"\documentclass{article}"
            extra_packages.append(rf"\usepackage{opt_part}{{{stem}}}")
            use_default_geometry = False

    header = [
        f"% MarkDiff Template: {template_label}",
        docclass_line,
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{amsmath,amssymb,amsthm}",
        r"\usepackage{booktabs}",
        r"\usepackage{graphicx}",
        r"\usepackage{listings}",
        r"\usepackage{xcolor}",
        r"\usepackage{url}",
        r"\urlstyle{same}",
    ]
    header.extend(extra_packages)
    if custom_preamble:
        header.append(custom_preamble)
    if use_default_geometry:
        header.append(default_spec["geometry"])

    use_ijcai_macros = bool(
        main_template
        and "ijcai"
        in str(main_template.get("stem") or main_template["filename"]).lower()
    )
    author_tex = _format_authors_latex(
        authors, author, email, use_ijcai_macros=use_ijcai_macros
    )

    header.extend(
        [
            r"\usepackage[hidelinks]{hyperref}",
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
    use_bst = bool(bib_template and references_bib and references_bib.strip())

    bib_block = ""
    valid_keys: set[str] = set()
    if use_bst:
        parsed_entries = parse_bibtex(references_bib)
        valid_keys = {e.key for e in parsed_entries}
        bst_stem = str(bib_template.get("stem") or Path(bib_template["filename"]).stem)
        bib_block = "\n".join(
            [
                rf"\bibliographystyle{{{bst_stem}}}",
                r"\bibliography{references}",
            ]
        )
    else:
        bib_block, valid_keys = build_thebibliography(
            references_bib, escape_latex_text, cited_keys=cited_keys
        )

    body: list[str] = []
    abstract_heading_re = re.compile(r"^\s*#{1,3}\s+abstract\s*$", re.IGNORECASE)
    any_heading_re = re.compile(r"^\s*#{1,4}\s+\S")
    abstract_title_re = re.compile(r"^\s*abstract(?:\b|[\s:\-\[])", re.IGNORECASE)
    in_abstract = False

    def _close_abstract() -> None:
        nonlocal in_abstract
        if in_abstract:
            body.append(r"\end{abstract}")
            body.append("")
            in_abstract = False

    for block in blocks:
        raw_lines = block.content.splitlines()
        first_non_empty = next((ln for ln in raw_lines if ln.strip()), "")
        starts_with_abstract_heading = (
            abstract_heading_re.match(first_non_empty) is not None
        )
        starts_with_other_heading = (
            not starts_with_abstract_heading
            and any_heading_re.match(first_non_empty) is not None
        )
        title_is_abstract = abstract_title_re.match(block.title) is not None

        if starts_with_abstract_heading or (title_is_abstract and not in_abstract):
            if not in_abstract:
                body.append(r"\begin{abstract}")
                in_abstract = True
            body.append(f"% --- MarkDiff Block [{block.id}]: {block.title} ---")
            if starts_with_abstract_heading:
                idx_h = raw_lines.index(first_non_empty)
                content_for_tex = "\n".join(raw_lines[idx_h + 1 :]).lstrip("\n")
            else:
                content_for_tex = block.content
            if content_for_tex.strip():
                body.append(convert_block_body(content_for_tex, valid_keys or None))
                body.append("")
            continue

        if in_abstract:
            # Sidecar block titles are narrative notes (e.g. "Approach", "Main Results").
            # Stay inside \begin{abstract} until the next Markdown section heading.
            if starts_with_other_heading:
                _close_abstract()
            else:
                body.append(f"% --- MarkDiff Block [{block.id}]: {block.title} ---")
                if block.content.strip():
                    body.append(convert_block_body(block.content, valid_keys or None))
                    body.append("")
                continue

        body.append(f"% --- MarkDiff Block [{block.id}]: {block.title} ---")
        body.append(convert_block_body(block.content, valid_keys or None))
        body.append("")

    _close_abstract()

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
    global_templates_dir: Path | None = None,
    references_bib: str = "",
    use_bibtex: bool = False,
) -> bytes:
    """Compile a LaTeX script to PDF bytes using local `pdflatex` (and optional `bibtex`)."""
    pdflatex = find_pdflatex(pdflatex_override)
    if not pdflatex:
        raise LatexCompileError(
            "Local `pdflatex` executable was not found on PATH. "
            "Install MiKTeX or TeX Live, or set a custom path in Settings."
        )

    bibtex_bin: str | None = None
    if use_bibtex:
        bibtex_bin = shutil.which("bibtex")
        if not bibtex_bin:
            raise LatexCompileError(
                "A .bst bibliography style is selected, but `bibtex` was not found on PATH. "
                "Install BibTeX or switch Bibliography Style back to Built-in."
            )

    with tempfile.TemporaryDirectory(prefix="markdiff_pdf_") as tmp:
        tmp_path = Path(tmp)
        tex_file = tmp_path / "draft.tex"
        tex_file.write_text(tex_source, encoding="utf-8")

        if use_bibtex and references_bib.strip():
            (tmp_path / "references.bib").write_text(references_bib, encoding="utf-8")

        # Copy figures/ into temp dir so relative \includegraphics{figures/...} work.
        figures_src = workspace_dir / "figures"
        if figures_src.is_dir():
            shutil.copytree(figures_src, tmp_path / "figures", dirs_exist_ok=True)

        # Copy global templates first, then any project-local template overrides.
        for tdir in [global_templates_dir, workspace_dir / "templates"]:
            if tdir and tdir.is_dir():
                for item in tdir.iterdir():
                    if item.is_file() and item.name != "registry.json":
                        shutil.copy2(item, tmp_path / item.name)

        cmd = [
            pdflatex,
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-output-directory",
            str(tmp_path),
            str(tex_file),
        ]

        def _run_pdflatex() -> None:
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

            if result.returncode != 0:
                log_tail = "\n".join(result.stdout.splitlines()[-25:])
                logger.error(
                    "pdflatex failed (exit %s) in %s:\n%s",
                    result.returncode,
                    workspace_dir.name,
                    log_tail,
                )
                raise LatexCompileError(
                    f"pdflatex failed (exit code {result.returncode}):\n{log_tail}"
                )

        t0 = time.perf_counter()
        if use_bibtex and bibtex_bin:
            _run_pdflatex()
            try:
                b_res = subprocess.run(
                    [bibtex_bin, "draft"],
                    cwd=str(tmp_path),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
            except subprocess.TimeoutExpired as exc:
                raise LatexCompileError("bibtex timed out after 30s.") from exc
            if b_res.returncode != 0:
                tail = "\n".join(
                    (b_res.stdout + "\n" + b_res.stderr).strip().splitlines()[-20:]
                )
                raise LatexCompileError(
                    f"bibtex failed (exit code {b_res.returncode}):\n{tail}"
                )
            _run_pdflatex()
            _run_pdflatex()
        else:
            _run_pdflatex()
            _run_pdflatex()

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
