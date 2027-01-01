"""Tests for BibTeX parsing, `@key` citations, and `thebibliography` PDF export."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.bib import (
    extract_cited_keys,
    parse_bibtex,
    replace_at_citations_with_latex,
)
from backend.latex_export import blocks_to_latex, compile_latex_to_pdf, find_pdflatex
from backend.models import Block

SAMPLE_BIB = """
@inproceedings{lin2020,
  author = {Lin, Jieyu and Dzeparoska, Kristina and others},
  title = {{On the Robustness of Cooperative Multi-Agent RL}},
  booktitle = {NeurIPS},
  year = {2020}
}

@article{zeng2018,
  author = "Zeng, Kexiong and Chen, Shuai",
  title = "All Your GPS Are Belong To Us",
  journal = "USENIX Security",
  year = "2018"
}
"""


def test_parse_bibtex_handles_braces_and_quotes() -> None:
    entries = parse_bibtex(SAMPLE_BIB)
    assert [e.key for e in entries] == ["lin2020", "zeng2018"]
    assert entries[0].title == "{On the Robustness of Cooperative Multi-Agent RL}"
    assert entries[0].venue == "NeurIPS"
    assert entries[1].venue == "USENIX Security"
    assert entries[1].year == "2018"


def test_at_citation_ignores_emails_and_code() -> None:
    text = (
        "Contact hamza@um6p.ma about @lin2020 and @zeng2018.\n"
        "Inline `@lin2020` and ```\n@fake2099\n```"
    )
    keys = extract_cited_keys([text])
    assert keys == ["lin2020", "zeng2018"]

    converted = replace_at_citations_with_latex(
        "Contact hamza@um6p.ma about @lin2020 and @unknown.",
        {"lin2020"},
    )
    assert "hamza@um6p.ma" in converted
    assert r"\cite{lin2020}" in converted
    assert "@unknown" in converted


def test_blocks_to_latex_emits_cite_and_thebibliography(tmp_path: Path) -> None:
    blocks = [
        Block(
            id="b1",
            title="Intro",
            content="Prior work @lin2020 and @zeng2018 studied attacks. Email a@b.com.",
        )
    ]
    tex = blocks_to_latex(
        blocks,
        title="MARL Study",
        author="Hamza",
        references_bib=SAMPLE_BIB,
    )
    assert r"\cite{lin2020}" in tex
    assert r"\cite{zeng2018}" in tex
    assert "a@b.com" in tex
    assert r"\begin{thebibliography}" in tex
    assert r"\bibitem{lin2020}" in tex
    assert r"\bibitem{zeng2018}" in tex

    if find_pdflatex():
        pdf_bytes = compile_latex_to_pdf(tex, tmp_path)
        assert pdf_bytes.startswith(b"%PDF")


def test_references_bib_persists_separately_in_project_repo(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            workspace_dir=tmp_path,
            settings_path=tmp_path / "settings.json",
            log_dir=tmp_path / "logs",
        )
    )
    created = client.post(
        "/api/projects",
        json={
            "name": "ref_paper",
            "title": "Intro",
            "initial_content": "See @lin2020.",
        },
    )
    assert created.status_code == 201
    blocks = created.json()["blocks"]

    saved = client.put(
        "/api/projects/ref_paper",
        json={"blocks": blocks, "references_bib": SAMPLE_BIB},
    )
    assert saved.status_code == 200
    assert "lin2020" in saved.json()["references_bib"]

    # Plain .md stays completely clean; BibTeX lives in references.bib.
    assert (tmp_path / "ref_paper" / "references.bib").is_file()
    raw_md = (tmp_path / "ref_paper" / "ref_paper.md").read_text(encoding="utf-8")
    assert raw_md == "See @lin2020."

    tex = client.post("/api/projects/ref_paper/export/latex", json={})
    assert tex.status_code == 200
    assert r"\cite{lin2020}" in tex.json()["tex_source"]
    assert r"\bibitem{lin2020}" in tex.json()["tex_source"]
