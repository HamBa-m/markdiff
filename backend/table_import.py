"""Server-side spreadsheet/CSV table parser for MarkDiff's Table Import Modal.

Supports:
- Delimited text: `.csv`, `.tsv`, `.txt` (stdlib `csv`, UTF-8-SIG with Latin-1 fallback,
  delimiter auto-detection among `,`, `\\t`, `;`, `|`).
- Modern Excel workbooks: `.xlsx` (via `openpyxl`, read-only, `data_only=True`).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ALLOWED_TABLE_EXTENSIONS = {".csv", ".tsv", ".txt", ".xlsx"}
CANDIDATE_DELIMITERS = (",", "\t", ";", "|")
MAX_TABLE_ROWS = 500
MAX_TABLE_COLS = 50


def is_table_filename(filename: str) -> bool:
    """Return True if the filename has a supported spreadsheet/CSV extension."""
    return Path(filename).suffix.lower() in ALLOWED_TABLE_EXTENSIONS


def _decode_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


def _detect_delimiter(sample_text: str, ext: str) -> str:
    if ext == ".tsv":
        return "\t"
    non_empty = [line for line in sample_text.splitlines() if line.strip()][:20]
    if not non_empty:
        return ","
    try:
        dialect = csv.Sniffer().sniff("\n".join(non_empty), delimiters=",\t;|")
        if dialect.delimiter in CANDIDATE_DELIMITERS:
            return dialect.delimiter
    except csv.Error:
        pass
    # Fallback: pick candidate with the highest average count per line.
    best_delim = ","
    best_score = 0
    for d in CANDIDATE_DELIMITERS:
        score = sum(line.count(d) for line in non_empty)
        if score > best_score:
            best_score = score
            best_delim = d
    return best_delim


def _normalize_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\r", " ").replace("\n", " ")
    return text.strip()


def _parse_delimited(
    data: bytes, ext: str, delimiter: str | None = None
) -> dict[str, Any]:
    text = _decode_text(data)
    chosen = (
        delimiter if delimiter in CANDIDATE_DELIMITERS else _detect_delimiter(text, ext)
    )
    reader = csv.reader(io.StringIO(text), delimiter=chosen)
    rows: list[list[str]] = []
    truncated = False
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if len(rows) >= MAX_TABLE_ROWS:
            truncated = True
            break
        rows.append([_normalize_cell(c) for c in row[:MAX_TABLE_COLS]])

    if not rows:
        raise ValueError("The uploaded table file contains no data rows.")

    col_count = max(len(r) for r in rows)
    return {
        "rows": rows,
        "row_count": len(rows),
        "col_count": col_count,
        "delimiter": chosen,
        "sheets": [],
        "active_sheet": "",
        "truncated": truncated,
    }


def _parse_xlsx(data: bytes, sheet: str | None = None) -> dict[str, Any]:
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:
        raise ValueError(f"Could not read .xlsx workbook: {exc}") from exc

    try:
        sheets = list(wb.sheetnames)
        if not sheets:
            raise ValueError("The .xlsx workbook has no sheets.")
        active_sheet = sheet if sheet and sheet in sheets else sheets[0]
        ws = wb[active_sheet]

        rows: list[list[str]] = []
        truncated = False
        for row in ws.iter_rows(values_only=True):
            normalized = [_normalize_cell(c) for c in row[:MAX_TABLE_COLS]]
            if not any(normalized):
                continue
            if len(rows) >= MAX_TABLE_ROWS:
                truncated = True
                break
            rows.append(normalized)
    finally:
        wb.close()

    if not rows:
        raise ValueError(f"Sheet '{active_sheet}' contains no data rows.")

    col_count = max(len(r) for r in rows)
    return {
        "rows": rows,
        "row_count": len(rows),
        "col_count": col_count,
        "delimiter": None,
        "sheets": sheets,
        "active_sheet": active_sheet,
        "truncated": truncated,
    }


def parse_table_bytes(
    data: bytes,
    filename: str,
    delimiter: str | None = None,
    sheet: str | None = None,
) -> dict[str, Any]:
    """Parse uploaded `.csv`, `.tsv`, `.txt`, or `.xlsx` bytes into normalized rows."""
    ext = Path(filename or "").suffix.lower()
    if ext == ".xls":
        raise ValueError(
            "Legacy binary .xls files are not supported. "
            "Please save or export as .xlsx or .csv and try again."
        )
    if ext not in ALLOWED_TABLE_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_TABLE_EXTENSIONS))
        raise ValueError(
            f"Unsupported table file extension '{ext}'. Allowed: {allowed}"
        )
    if ext == ".xlsx":
        result = _parse_xlsx(data, sheet=sheet)
    else:
        result = _parse_delimited(data, ext=ext, delimiter=delimiter)
    result["filename"] = Path(filename).name
    return result
