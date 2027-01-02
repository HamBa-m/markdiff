"""Project-per-folder manager where each draft is an isolated Git repository.

Design decision (Option A, 1 `.md` file per repo):
    <workspace>/<slug>/
    ├── .git/
    ├── <slug>.md
    ├── .markdiff/<slug>.json
    ├── figures/
    └── templates/
"""

from __future__ import annotations

import re
import shutil
import uuid
from pathlib import Path

from backend.git_ops import WorkspaceGit
from backend.models import Block, ProjectInfo
from backend.storage import (
    FIGURES_DIRNAME,
    MANIFEST_DIRNAME,
    TEMPLATES_DIRNAME,
    PaperStorage,
)

RESERVED_DIRNAMES = {
    ".git",
    MANIFEST_DIRNAME,
    FIGURES_DIRNAME,
    TEMPLATES_DIRNAME,
}
SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,80}$")


def normalize_project_id(name: str) -> str:
    """Convert a draft name into a safe directory slug."""
    cleaned = name.strip()
    if cleaned.lower().endswith(".md"):
        cleaned = cleaned[:-3]
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", cleaned).strip("_-")
    if not cleaned or cleaned.lower() in RESERVED_DIRNAMES:
        raise ValueError(
            f"Invalid project name '{name}': use letters, numbers, '_', or '-'."
        )
    if not SAFE_SLUG_RE.match(cleaned):
        raise ValueError(
            f"Invalid project name '{name}': use letters, numbers, '_', or '-'."
        )
    return cleaned


class ProjectManager:
    """Manages isolated project-per-folder draft repositories inside a workspace."""

    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir.resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

    def _project_dir(self, project_id: str) -> Path:
        safe = normalize_project_id(project_id)
        if safe != project_id:
            raise ValueError(f"Invalid project id '{project_id}'.")
        path = (self.workspace_dir / safe).resolve()
        if path.parent != self.workspace_dir:
            raise ValueError(f"Path escape detected for project '{project_id}'.")
        return path

    def resolve(self, project_id: str) -> tuple[Path, PaperStorage, WorkspaceGit, str]:
        """Return `(project_dir, storage, git, md_filename)` for an existing project."""
        project_dir = self._project_dir(project_id)
        if not project_dir.is_dir():
            raise FileNotFoundError(f"Project '{project_id}' not found.")
        storage = PaperStorage(project_dir)
        docs = storage.list_documents()
        if not docs:
            raise FileNotFoundError(
                f"Project '{project_id}' does not contain a Markdown draft file."
            )
        git = WorkspaceGit(project_dir)
        return project_dir, storage, git, docs[0]

    def list_projects(self) -> list[ProjectInfo]:
        """List all valid project subdirectories sorted alphabetically."""
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        projects: list[ProjectInfo] = []
        for entry in sorted(self.workspace_dir.iterdir(), key=lambda p: p.name.lower()):
            if (
                not entry.is_dir()
                or entry.name.startswith(".")
                or entry.name in RESERVED_DIRNAMES
            ):
                continue
            md_files = sorted(
                p.name
                for p in entry.iterdir()
                if p.is_file() and p.suffix.lower() == ".md"
            )
            if not md_files:
                continue
            storage = PaperStorage(entry)
            git = WorkspaceGit(entry)
            filename = md_files[0]
            paths = [filename, storage.relative_manifest_path(filename)]
            history = git.log(paths=paths, limit=1)
            last = history[0] if history else None
            projects.append(
                ProjectInfo(
                    id=entry.name,
                    filename=filename,
                    branch=git.current_branch(),
                    dirty=git.is_file_dirty(paths),
                    head_commit=git.head_commit(),
                    last_commit_message=last.message if last else None,
                    last_commit_date=last.date if last else None,
                )
            )
        return projects

    def create_project(
        self,
        name: str,
        *,
        title: str = "Abstract",
        initial_content: str = "",
        git_author_name: str = "",
        git_author_email: str = "",
    ) -> tuple[str, Path, PaperStorage, WorkspaceGit, str, list[Block]]:
        """Create a new isolated draft Git repository `<workspace>/<slug>/`."""
        slug = normalize_project_id(name)
        project_dir = (self.workspace_dir / slug).resolve()
        if project_dir.parent != self.workspace_dir:
            raise ValueError(f"Path escape detected for project '{name}'.")
        if project_dir.exists():
            raise FileExistsError(f"Project '{slug}' already exists.")

        storage = PaperStorage(project_dir)
        git = WorkspaceGit(project_dir)
        git.ensure_repo()
        if git_author_name or git_author_email:
            git.set_author(git_author_name, git_author_email)

        filename = f"{slug}.md"
        blocks = [
            Block(
                id=uuid.uuid4().hex[:8],
                title=title.strip() or "Abstract",
                content=initial_content,
            )
        ]
        storage.save_document(filename, blocks)
        return slug, project_dir, storage, git, filename, blocks

    def rename_project(self, project_id: str, new_name: str) -> ProjectInfo:
        """Rename a project folder (and preserve its `.git/` history)."""
        src_dir = self._project_dir(project_id)
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Project '{project_id}' not found.")
        new_slug = normalize_project_id(new_name)
        if new_slug == project_id:
            # No-op rename returns current info cleanly.
            return next(p for p in self.list_projects() if p.id == project_id)
        dst_dir = (self.workspace_dir / new_slug).resolve()
        if dst_dir.parent != self.workspace_dir:
            raise ValueError(f"Path escape detected for project '{new_name}'.")
        if dst_dir.exists():
            raise FileExistsError(f"Project '{new_slug}' already exists.")
        src_dir.rename(dst_dir)
        return next(p for p in self.list_projects() if p.id == new_slug)

    def delete_project(self, project_id: str) -> None:
        """Delete an entire project directory from disk."""
        project_dir = self._project_dir(project_id)
        if not project_dir.is_dir():
            raise FileNotFoundError(f"Project '{project_id}' not found.")
        shutil.rmtree(project_dir)
