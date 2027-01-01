"""Tests for CSV/TSV/XLSX table parsing and the /api/tables/parse endpoint."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook

from backend.app import create_app
from backend.table_import import parse_table_bytes


def _make_xlsx_bytes(sheets: dict[str, list[list[object]]]) -> bytes:
    wb = Workbook()
    first = True
    for name, rows in sheets.items():
        if first:
            ws = wb.active
            ws.title = name
            first = False
        else:
            ws = wb.create_sheet(title=name)
        for row in rows:
            ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_parse_csv_autodetect_and_override() -> None:
    data = b"epsilon;comparison;p_raw\n0.0;IPPO vs HetIPPO;0.158678\n0.0;GPPO vs HetIPPO;0.004619\n"
    res = parse_table_bytes(data, "results.csv")
    assert res["delimiter"] == ";"
    assert res["row_count"] == 3
    assert res["col_count"] == 3
    assert res["rows"][1] == ["0.0", "IPPO vs HetIPPO", "0.158678"]

    # Explicit delimiter override works.
    tsv = parse_table_bytes(b"a\tb\n1\t2\n", "data.txt", delimiter="\t")
    assert tsv["delimiter"] == "\t"
    assert tsv["rows"] == [["a", "b"], ["1", "2"]]


def test_parse_xlsx_multiple_sheets() -> None:
    raw = _make_xlsx_bytes(
        {
            "Summary": [["Method", "Score"], ["Ours", 0.91234]],
            "Ablation": [["Variant", "Delta"], ["NoProp", -0.14]],
        }
    )
    res = parse_table_bytes(raw, "experiments.xlsx")
    assert res["sheets"] == ["Summary", "Ablation"]
    assert res["active_sheet"] == "Summary"
    assert res["rows"] == [["Method", "Score"], ["Ours", "0.91234"]]

    res2 = parse_table_bytes(raw, "experiments.xlsx", sheet="Ablation")
    assert res2["active_sheet"] == "Ablation"
    assert res2["rows"] == [["Variant", "Delta"], ["NoProp", "-0.14"]]


def test_parse_legacy_xls_raises_clear_error() -> None:
    with pytest.raises(ValueError, match="Legacy binary .xls"):
        parse_table_bytes(b"\xd0\xcf\x11\xe0", "old.xls")


def test_api_tables_parse_endpoint(tmp_path: Path) -> None:
    app = create_app(workspace_dir=tmp_path)
    client = TestClient(app)

    csv_bytes = b"Method,Reward\nBaseline,10.5\nOurs,14.2\n"
    resp = client.post(
        "/api/tables/parse",
        files={"file": ("scores.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["filename"] == "scores.csv"
    assert body["row_count"] == 3
    assert body["col_count"] == 2

    bad = client.post(
        "/api/tables/parse",
        files={"file": ("legacy.xls", b"fake", "application/vnd.ms-excel")},
    )
    assert bad.status_code == 400
    assert ".xlsx or .csv" in bad.json()["detail"]
