"""Tests for 4-color token diff engine (decision 3A)."""

from backend.diff_engine import compute_text_spans, diff_documents, tokenize
from backend.models import Block


def test_tokenize_keeps_math_and_code_atomic() -> None:
    text = "Let $a + b = c$ and:\n$$\nx^2 + y^2 = r^2\n$$\n```py\nx=1\n```"
    tokens = tokenize(text)
    assert "$a + b = c$" in tokens
    assert "$$\nx^2 + y^2 = r^2\n$$" in tokens
    assert "```py\nx=1\n```" in tokens


def test_adjacent_replace_emits_blue_edit_span() -> None:
    spans = compute_text_spans("The cat sat on mat.", "The dog sat on mat.")
    edit_spans = [s for s in spans if s.kind == "edit"]
    assert len(edit_spans) == 1
    assert edit_spans[0].old_text == "cat"
    assert edit_spans[0].text == "dog"


def test_standalone_insert_and_delete() -> None:
    add_spans = compute_text_spans("alpha beta", "alpha extra beta")
    assert any(s.kind == "add" and "extra" in s.text for s in add_spans)

    del_spans = compute_text_spans("alpha extra beta", "alpha beta")
    assert any(s.kind == "delete" and "extra" in s.text for s in del_spans)


def test_diff_documents_handles_legacy_add_edit_delete_blocks() -> None:
    baseline = [
        Block(id="1", title="Intro", content="Unchanged text."),
        Block(id="2", title="Method", content="Old formula $x=1$."),
        Block(id="3", title="Removed", content="Old section."),
    ]
    working = [
        Block(id="1", title="Intro", content="Unchanged text."),
        Block(id="2", title="Method", content="New formula $x=2$."),
        Block(id="4", title="Conclusion", content="Brand new conclusion."),
    ]
    diffs, summary = diff_documents(baseline, working)
    assert summary == {"legacy": 1, "add": 1, "edit": 1, "delete": 1}
    by_id = {d.id: d for d in diffs}
    assert by_id["1"].status == "legacy"
    assert by_id["2"].status == "edit"
    assert by_id["3"].status == "delete"
    assert by_id["4"].status == "add"
