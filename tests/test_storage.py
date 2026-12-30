"""Tests for plain Markdown + sidecar JSON manifest storage."""

from pathlib import Path

import pytest

from backend.models import Block
from backend.storage import (
    PaperStorage,
    normalize_md_filename,
    sanitize_figure_filename,
    sanitize_template_filename,
)


def test_normalize_md_filename_accepts_and_rejects() -> None:
    assert normalize_md_filename("draft") == "draft.md"
    assert normalize_md_filename("my_paper-v1.md") == "my_paper-v1.md"
    with pytest.raises(ValueError):
        normalize_md_filename("../escape.md")
    with pytest.raises(ValueError):
        normalize_md_filename("sub/dir.md")
    with pytest.raises(ValueError):
        normalize_md_filename(".hidden.md")


def test_roundtrip_keeps_md_clean_without_markers(tmp_path: Path) -> None:
    storage = PaperStorage(tmp_path)
    blocks = [
        Block(id="b1", title="Abstract", content="We prove $x + y = z$."),
        Block(
            id="b2",
            title="Algorithm",
            content="```python\nprint('hi')\n```",
        ),
    ]
    saved = storage.save_document("paper.md", blocks)
    assert saved == "paper.md"

    raw_md = (tmp_path / "paper.md").read_text(encoding="utf-8")
    assert "markdiff" not in raw_md.lower()
    assert "<!--" not in raw_md
    assert "We prove $x + y = z$." in raw_md

    loaded = storage.load_document("paper.md")
    assert loaded == blocks


def test_external_edit_without_manifest_preserves_content(tmp_path: Path) -> None:
    storage = PaperStorage(tmp_path)
    (tmp_path / "plain.md").write_text("# Hello\n\nWorld", encoding="utf-8")
    loaded = storage.load_document("plain.md")
    assert len(loaded) == 1
    assert loaded[0].content == "# Hello\n\nWorld"


def test_figure_upload_and_sanitization(tmp_path: Path) -> None:
    storage = PaperStorage(tmp_path)
    name, rel = storage.save_figure("My Figure (1).PNG", b"png-bytes")
    assert name.endswith(".png")
    assert rel == f"figures/{name}"
    assert (tmp_path / rel).read_bytes() == b"png-bytes"

    with pytest.raises(ValueError):
        sanitize_figure_filename("malware.exe")


def test_templates_dir_autocreated_and_lifecycle(tmp_path: Path) -> None:
    storage = PaperStorage(tmp_path)
    assert (tmp_path / "templates").is_dir()

    name, rel = storage.save_template("neurips_2026.sty", b"% sty")
    assert name == "neurips_2026.sty"
    assert rel == "templates/neurips_2026.sty"
    assert storage.list_templates() == ["neurips_2026.sty"]

    storage.delete_template("neurips_2026.sty")
    assert storage.list_templates() == []

    with pytest.raises(ValueError):
        sanitize_template_filename("../evil.sty")
    with pytest.raises(ValueError):
        sanitize_template_filename("bad.exe")
