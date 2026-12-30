"""Tests for isolated Git workspace versioning."""

from pathlib import Path

from backend.git_ops import WorkspaceGit
from backend.models import Block
from backend.storage import PaperStorage


def test_git_commit_history_and_revert(tmp_path: Path) -> None:
    storage = PaperStorage(tmp_path)
    git = WorkspaceGit(tmp_path)
    git.ensure_repo()

    v1 = [Block(id="b1", title="Intro", content="Version one.")]
    storage.save_document("draft.md", v1)
    paths = ["draft.md", storage.relative_manifest_path("draft.md")]
    c1 = git.commit_paths(paths, "First commit")

    v2 = [Block(id="b1", title="Intro v2", content="Version two.")]
    storage.save_document("draft.md", v2)
    assert git.is_file_dirty(paths) is True
    c2 = git.commit_paths(paths, "Second commit")
    assert git.is_file_dirty(paths) is False

    history = git.log(paths=paths)
    assert [c.hash for c in history] == [c2.hash, c1.hash]

    git.revert_paths_to_commit(c1.hash, paths)
    reverted = storage.load_document("draft.md")
    assert reverted == v1
