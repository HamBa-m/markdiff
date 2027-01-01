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
    expected_ids = {
        "article",
        "neurips",
        "iclr",
        "icml",
        "ijcai",
        "aaai",
        "ecai",
        "aamas",
        "acm",
        "ieee",
    }
    assert expected_ids.issubset(set(LATEX_PRESETS.keys()))
    assert len(list_latex_presets()) == len(LATEX_PRESETS)

    blocks = [Block(id="b1", title="Intro", content="Test draft.")]
    for preset_id in expected_ids:
        tex = blocks_to_latex(blocks, preset=preset_id)
        assert r"\documentclass" in tex
        assert r"\begin{document}" in tex


def test_template_class_auto_detected_from_templates_dir(tmp_path: Path) -> None:
    templates_dir = tmp_path / "templates"
    templates_dir.mkdir()
    (templates_dir / "IEEEtran.cls").write_text("% stub class", encoding="utf-8")

    blocks = [Block(id="b1", title="Intro", content="Test IEEE draft.")]
    tex = blocks_to_latex(blocks, preset="ieee", workspace_dir=tmp_path)
    assert r"\documentclass[conference]{IEEEtran}" in tex
    assert r"\usepackage[" not in tex or "geometry" not in tex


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
