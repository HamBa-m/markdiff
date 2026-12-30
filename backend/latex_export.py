"""Deterministic Markdown-to-LaTeX converter and local `pdflatex` compiler.

Design decisions (6):
- Converts MarkDiff blocks into a standalone, compilable `.tex` script.
- Compiles `.tex` -> `.pdf` using the local `pdflatex` binary.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from backend.models import Block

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


def convert_inline_markdown(text: str) -> str:
    """Convert inline Markdown formatting while keeping inline math intact."""
    parts: list[str] = []
    cursor = 0
    for match in INLINE_TOKEN_RE.finditer(text):
        if match.start() > cursor:
            parts.append(escape_latex_text(text[cursor : match.start()]))

        math_tok, code_tok, bold_tok, italic_tok = match.groups()
        if math_tok is not None:
            parts.append(math_tok)
        elif code_tok is not None:
            parts.append(r"\texttt{" + escape_latex_text(code_tok[1:-1]) + "}")
        elif bold_tok is not None:
            parts.append(r"\textbf{" + convert_inline_markdown(bold_tok[2:-2]) + "}")
        elif italic_tok is not None:
            parts.append(r"\textit{" + convert_inline_markdown(italic_tok[1:-1]) + "}")
        cursor = match.end()

    if cursor < len(text):
        parts.append(escape_latex_text(text[cursor:]))
    return "".join(parts)


def convert_block_body(content: str) -> str:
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

        # Headings.
        heading_match = HEADING_RE.match(stripped)
        if heading_match:
            close_lists()
            level = len(heading_match.group(1))
            title_tex = convert_inline_markdown(heading_match.group(2).strip())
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
            out.append(rf"  \item {convert_inline_markdown(ul_match.group(1))}")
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
            out.append(rf"  \item {convert_inline_markdown(ol_match.group(1))}")
            i += 1
            continue

        # Blockquote.
        quote_match = QUOTE_RE.match(stripped)
        if quote_match:
            close_lists()
            out.append(r"\begin{quote}")
            out.append(convert_inline_markdown(quote_match.group(1)))
            out.append(r"\end{quote}")
            i += 1
            continue

        # Regular paragraph line.
        close_lists()
        out.append(convert_inline_markdown(line))
        i += 1

    close_lists()
    return "\n".join(out)


def blocks_to_latex(
    blocks: list[Block],
    *,
    title: str = "Untitled Research Draft",
    author: str = "Author",
) -> str:
    """Convert ordered MarkDiff blocks into a standalone LaTeX document."""
    header = [
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{amsmath,amssymb,amsthm}",
        r"\usepackage{graphicx}",
        r"\usepackage{listings}",
        r"\usepackage{xcolor}",
        r"\usepackage[margin=1in]{geometry}",
        r"\usepackage{hyperref}",
        r"\lstset{",
        r"  basicstyle=\ttfamily\small,",
        r"  breaklines=true,",
        r"  frame=single,",
        r"  backgroundcolor=\color{gray!8}",
        r"}",
        rf"\title{{{escape_latex_text(title)}}}",
        rf"\author{{{escape_latex_text(author)}}}",
        r"\date{\today}",
        "",
        r"\begin{document}",
        r"\maketitle",
        "",
    ]

    body: list[str] = []
    for block in blocks:
        body.append(f"% --- MarkDiff Block [{block.id}]: {block.title} ---")
        body.append(convert_block_body(block.content))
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

        cmd = [
            pdflatex,
            "-interaction=nonstopmode",
            "-halt-on-error",
            "-output-directory",
            str(tmp_path),
            str(tex_file),
        ]

        last_stdout = ""
        for _ in range(2):
            result = subprocess.run(
                cmd,
                cwd=str(tmp_path),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            last_stdout = result.stdout
            if result.returncode != 0:
                log_tail = "\n".join(last_stdout.splitlines()[-25:])
                raise LatexCompileError(
                    f"pdflatex failed (exit code {result.returncode}):\n{log_tail}"
                )

        pdf_file = tmp_path / "draft.pdf"
        if not pdf_file.is_file():
            raise LatexCompileError("pdflatex finished but did not produce a PDF file.")
        return pdf_file.read_bytes()
