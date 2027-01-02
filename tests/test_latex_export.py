"""Tests for Markdown-to-LaTeX conversion."""

from pathlib import Path

from backend.latex_export import (
    LATEX_PRESETS,
    blocks_to_latex,
    convert_inline_markdown,
    list_latex_presets,
)
from backend.models import Block


def test_inline_markdown_preserves_math_and_escapes_prose() -> None:
    rendered = convert_inline_markdown("Gain is 50% with **bold** and $a_1 + b_2$.")
    assert r"50\%" in rendered
    assert r"\textbf{bold}" in rendered
    assert "$a_1 + b_2$" in rendered


def test_blocks_to_latex_handles_sections_math_code_figures() -> None:
    blocks = [
        Block(
            id="b1",
            title="Core Formulation",
            content=(
                "# Introduction\n\n"
                "$$\nE = mc^2\n$$\n\n"
                "```python\nx = 42\n```\n\n"
                "![System Diagram](figures/arch.png)"
            ),
        )
    ]
    tex = blocks_to_latex(blocks, title="Test Paper", author="Hamza")
    assert r"\section{Introduction}" in tex
    assert r"\[" in tex and "E = mc^2" in tex and r"\]" in tex
    assert r"\begin{lstlisting}[language=python]" in tex
    assert r"\includegraphics[width=0.85\linewidth]{figures/arch.png}" in tex
    assert "% --- MarkDiff Block [b1]: Core Formulation ---" in tex


def test_all_venue_presets_generate_valid_preamble() -> None:
    assert set(LATEX_PRESETS.keys()) == {"article"}
    assert len(list_latex_presets()) == 1

    blocks = [Block(id="b1", title="Intro", content="Test draft.")]
    tex = blocks_to_latex(blocks)
    assert r"\documentclass[11pt,a4paper]{article}" in tex
    assert r"\begin{document}" in tex


def test_main_cls_and_sty_templates() -> None:
    blocks = [Block(id="b1", title="Intro", content="Test draft.")]

    cls_tex = blocks_to_latex(
        blocks,
        main_template={
            "filename": "IEEEtran.cls",
            "stem": "IEEEtran",
            "extension": ".cls",
            "name": "IEEE Conference",
            "options": "conference",
        },
    )
    assert r"\documentclass[conference]{IEEEtran}" in cls_tex
    assert "geometry" not in cls_tex

    sty_tex = blocks_to_latex(
        blocks,
        main_template={
            "filename": "ijcai27.sty",
            "stem": "ijcai27",
            "extension": ".sty",
            "name": "IJCAI 2027",
            "options": "",
            "preamble": "\\pdfpagewidth=8.5in\n\\pdfpageheight=11in\n\\usepackage{times}",
        },
    )
    assert r"\documentclass{article}" in sty_tex
    assert r"\usepackage{ijcai27}" in sty_tex
    assert r"\usepackage{booktabs}" in sty_tex
    assert r"\usepackage[hidelinks]{hyperref}" in sty_tex
    assert r"\pdfpagewidth=8.5in" in sty_tex
    assert "geometry" not in sty_tex


def test_abstract_block_wraps_in_abstract_environment() -> None:
    blocks = [
        Block(
            id="a1",
            title="Context / Problem Statement",
            content="# Abstract\n\nFirst para.",
        ),
        Block(id="a2", title="Approach", content="Second para."),
        Block(id="a3", title="Main Results", content="Third para."),
        Block(id="b1", title="Intro", content="## 1. Introduction\n\nBody text."),
    ]
    tex = blocks_to_latex(blocks)
    assert tex.count(r"\begin{abstract}") == 1
    assert tex.count(r"\end{abstract}") == 1
    start = tex.index(r"\begin{abstract}")
    end = tex.index(r"\end{abstract}")
    assert "First para." in tex[start:end]
    assert "Second para." in tex[start:end]
    assert "Third para." in tex[start:end]
    assert "Body text." in tex[end:]


def test_bib_bst_template_emits_bibliographystyle() -> None:
    blocks = [Block(id="b1", title="Intro", content="See @lin2020 for details.")]
    bib = "@article{lin2020, author={Lin, J.}, title={MARL}, journal={NeurIPS}, year={2020}}"
    tex = blocks_to_latex(
        blocks,
        references_bib=bib,
        bib_template={
            "filename": "named.bst",
            "stem": "named",
            "extension": ".bst",
            "name": "Named BST",
            "options": "",
        },
    )
    assert r"\cite{lin2020}" in tex
    assert r"\bibliographystyle{named}" in tex
    assert r"\bibliography{references}" in tex
    assert r"\begin{thebibliography}" not in tex


def test_gfm_table_converts_to_latex_tabular() -> None:
    blocks = [
        Block(
            id="t1",
            title="Results",
            content=(
                "| Method | Score | Gain |\n"
                "| :--- | :---: | ---: |\n"
                "| Baseline | 0.80 | 0% |\n"
                "| Ours | **0.91** | +11% |"
            ),
        )
    ]
    tex = blocks_to_latex(blocks)
    assert r"\begin{table}[htbp]" in tex
    assert r"\begin{tabular}{l|c|r}" in tex
    assert r"Method & Score & Gain \\" in tex
    assert r"Ours & \textbf{0.91} & +11\% \\" in tex
    assert r"\end{tabular}" in tex
    assert r"\end{table}" in tex


def test_multi_author_deduplicated_affiliations_ijcai_and_default() -> None:
    from backend.models import AuthorEntry

    blocks = [Block(id="b1", title="Intro", content="Body.")]
    authors = [
        AuthorEntry(
            name="Hamza Ba-mohammed",
            affiliations=["UM6P, Morocco"],
            emails=["hamza@um6p.ma"],
        ),
        AuthorEntry(
            name="Jamal Bentahar",
            affiliations=["KU, UAE", "Concordia, Canada"],
            emails=["jb@ku.ac.ae", "jb@concordia.ca"],
        ),
        AuthorEntry(
            name="Mustapha Hedabou",
            affiliations=["UM6P, Morocco"],
            emails=["mh@um6p.ma"],
        ),
    ]

    ijcai_tex = blocks_to_latex(
        blocks,
        authors=authors,
        main_template={
            "filename": "ijcai27.sty",
            "stem": "ijcai27",
            "extension": ".sty",
            "name": "IJCAI 2027",
        },
    )
    assert r"Hamza Ba-mohammed$^{1}$" in ijcai_tex
    assert r"Jamal Bentahar$^{2,3}$" in ijcai_tex
    assert r"Mustapha Hedabou$^{1}$" in ijcai_tex
    assert r"\affiliations" in ijcai_tex
    assert ijcai_tex.count("UM6P, Morocco") == 1
    assert r"\emails" in ijcai_tex
    assert "jb@ku.ac.ae, jb@concordia.ca" in ijcai_tex

    default_tex = blocks_to_latex(blocks, authors=authors)
    assert r"\affiliations" not in default_tex
    assert r"\emails" not in default_tex
    assert r"Hamza Ba-mohammed$^{1}$" in default_tex
    assert r"\texttt{hamza@um6p.ma" in default_tex
