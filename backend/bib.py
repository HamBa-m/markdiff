"""Lightweight BibTeX parser, `@key` citation resolver, and `thebibliography` emitter.

Design decisions:
- Citations in Markdown use WhatsApp-style `@key` syntax (ignoring emails, code, and math).
- PDF/LaTeX export uses Option A: self-contained `\\begin{thebibliography}` so plain
  `pdflatex` compiles cleanly in 2 passes with zero external `bibtex` dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

ENTRY_HEADER_RE = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,")
FIELD_RE = re.compile(r"([A-Za-z][A-Za-z0-9_-]*)\s*=\s*")
# Matches `@key` when NOT preceded by an email/identifier character or backslash.
CITATION_RE = re.compile(r"(?<![A-Za-z0-9._%+\-\\])@([A-Za-z][A-Za-z0-9_:\-]*)")


@dataclass
class BibEntry:
    """Structured metadata parsed from a single BibTeX entry."""

    key: str
    entry_type: str
    author: str = ""
    title: str = ""
    venue: str = ""
    year: str = ""
    doi: str = ""
    url: str = ""


def _read_braced(text: str, start: int) -> tuple[str, int]:
    """Read a `{...}` value starting at `start` (handling nested braces)."""
    depth = 0
    i = start
    out: list[str] = []
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
            if depth > 1:
                out.append(ch)
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return "".join(out).strip(), i + 1
            out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out).strip(), i


def _read_quoted(text: str, start: int) -> tuple[str, int]:
    """Read a quoted `\"...\"` BibTeX field value starting at `start`."""
    i = start + 1
    out: list[str] = []
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            out.append(text[i + 1])
            i += 2
            continue
        if ch == '"':
            return "".join(out).strip(), i + 1
        out.append(ch)
        i += 1
    return "".join(out).strip(), i


def _clean_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def parse_bibtex(bib_text: str) -> list[BibEntry]:
    """Parse raw BibTeX text into an ordered list of `BibEntry` objects."""
    if not bib_text or not bib_text.strip():
        return []

    entries: list[BibEntry] = []
    seen_keys: set[str] = set()
    pos = 0
    while pos < len(bib_text):
        match = ENTRY_HEADER_RE.search(bib_text, pos)
        if not match:
            break
        entry_type = match.group(1).lower()
        key = match.group(2).strip()
        brace_start = bib_text.find("{", match.start())
        body, end_pos = _read_braced(bib_text, brace_start)
        pos = end_pos

        if entry_type in {"comment", "preamble", "string"} or not key:
            continue

        # Drop the leading `key,` inside the entry body.
        comma_idx = body.find(",")
        fields_text = body[comma_idx + 1 :] if comma_idx != -1 else ""
        fields: dict[str, str] = {}
        fi = 0
        while fi < len(fields_text):
            fmatch = FIELD_RE.search(fields_text, fi)
            if not fmatch:
                break
            fname = fmatch.group(1).lower()
            vi = fmatch.end()
            while vi < len(fields_text) and fields_text[vi].isspace():
                vi += 1
            if vi >= len(fields_text):
                break
            if fields_text[vi] == "{":
                val, next_i = _read_braced(fields_text, vi)
            elif fields_text[vi] == '"':
                val, next_i = _read_quoted(fields_text, vi)
            else:
                end_tok = fields_text.find(",", vi)
                if end_tok == -1:
                    end_tok = len(fields_text)
                val = fields_text[vi:end_tok].strip()
                next_i = end_tok + 1
            fields[fname] = _clean_whitespace(val)
            fi = next_i

        if key in seen_keys:
            continue
        seen_keys.add(key)

        venue = (
            fields.get("booktitle")
            or fields.get("journal")
            or fields.get("publisher")
            or fields.get("school")
            or ""
        )
        entries.append(
            BibEntry(
                key=key,
                entry_type=entry_type,
                author=fields.get("author", ""),
                title=fields.get("title", ""),
                venue=venue,
                year=fields.get("year", ""),
                doi=fields.get("doi", ""),
                url=fields.get("url", ""),
            )
        )
    return entries


def extract_cited_keys(texts: list[str]) -> list[str]:
    """Return unique `@key` citation keys in first-appearance order."""
    ordered: list[str] = []
    seen: set[str] = set()
    for text in texts:
        # Ignore fenced code blocks and inline code.
        stripped = re.sub(r"```[\s\S]*?```", " ", text)
        stripped = re.sub(r"`[^`\n]+`", " ", stripped)
        for match in CITATION_RE.finditer(stripped):
            key = match.group(1)
            if key not in seen:
                seen.add(key)
                ordered.append(key)
    return ordered


def replace_at_citations_with_latex(text: str, valid_keys: set[str]) -> str:
    """Convert `@key` citations to `\\cite{key}` for known keys (safe outside emails)."""

    def _repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key in valid_keys:
            return rf"\cite{{{key}}}"
        return match.group(0)

    return CITATION_RE.sub(_repl, text)


def format_entry_latex(entry: BibEntry, escape_fn) -> str:
    """Render a single `BibEntry` as a LaTeX `\\bibitem` line."""
    parts: list[str] = []
    if entry.author:
        parts.append(escape_fn(entry.author) + ".")
    if entry.title:
        parts.append(rf"\textit{{{escape_fn(entry.title)}}}.")
    if entry.venue:
        parts.append(escape_fn(entry.venue) + ",")
    if entry.year:
        parts.append(escape_fn(entry.year) + ".")
    if entry.doi:
        parts.append(rf"doi:\texttt{{{escape_fn(entry.doi)}}}.")
    elif entry.url:
        parts.append(rf"\url{{{entry.url}}}.")
    body = " ".join(parts) if parts else escape_fn(entry.key)
    return rf"\bibitem{{{entry.key}}} {body}"


def build_thebibliography(
    bib_text: str,
    escape_fn,
    *,
    cited_keys: list[str] | None = None,
) -> tuple[str, set[str]]:
    """Build a self-contained `\\begin{thebibliography}` block from BibTeX text.

    Returns `(latex_block, valid_keys)`. If `cited_keys` is provided, cited entries
    appear first in citation order, followed by any uncited entries? Actually only
    include cited entries if any match, otherwise list all entries so nothing is lost.
    """
    entries = parse_bibtex(bib_text)
    if not entries:
        return "", set()

    by_key = {e.key: e for e in entries}
    valid_keys = set(by_key.keys())

    selected: list[BibEntry] = []
    if cited_keys:
        for k in cited_keys:
            if k in by_key:
                selected.append(by_key[k])
    if not selected:
        selected = entries

    width = "99" if len(selected) >= 10 else "9"
    lines = [rf"\begin{{thebibliography}}{{{width}}}"]
    for entry in selected:
        lines.append(format_entry_latex(entry, escape_fn))
    lines.append(r"\end{thebibliography}")
    return "\n".join(lines), valid_keys
