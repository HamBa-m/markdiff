"""Tests for Markdown-to-LaTeX conversion."""

from backend.latex_export import blocks_to_latex, convert_inline_markdown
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
