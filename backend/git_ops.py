"""Git-backed versioning for the MarkDiff papers workspace.

Design decision (5B):
- The papers workspace maintains its own isolated Git repository (`papers/.git`)
  so paper commits and reverts never interfere with MarkDiff's own source repo.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from backend.models import CommitInfo

logger = logging.getLogger("markdiff.git")


class GitError(RuntimeError):
    """Raised when a Git command fails unexpectedly."""


class WorkspaceGit:
    """Thin, transparent wrapper around the `git` CLI for a papers workspace."""

    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir.resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

    def _run(
        self, args: list[str], *, check: bool = True, timeout: int = 30
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=str(self.workspace_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except FileNotFoundError as exc:
            logger.error("git executable not found on PATH while running %s", args)
            raise GitError(
                "Git executable was not found on PATH. Install Git to use versioning."
            ) from exc
        except subprocess.TimeoutExpired as exc:
            logger.error(
                "git %s timed out after %ss in %s",
                " ".join(args),
                timeout,
                self.workspace_dir.name,
            )
            raise GitError(f"git {' '.join(args)} timed out after {timeout}s.") from exc

        if check and result.returncode != 0:
            stderr = result.stderr.strip() or result.stdout.strip()
            logger.error(
                "git %s failed in %s: %s",
                " ".join(args),
                self.workspace_dir.name,
                stderr,
            )
            raise GitError(f"git {' '.join(args)} failed: {stderr}")
        return result

    def is_initialized(self) -> bool:
        """Return True if the workspace is already a Git repository."""
        return (self.workspace_dir / ".git").exists()

    def ensure_repo(self) -> None:
        """Initialize the workspace Git repository if it does not yet exist."""
        if self.is_initialized():
            return
        self._run(["init", "-b", "main"])
        # Ensure local commits work even on machines without global git identity.
        if not self._run(["config", "user.name"], check=False).stdout.strip():
            self._run(["config", "user.name", "MarkDiff Researcher"])
        if not self._run(["config", "user.email"], check=False).stdout.strip():
            self._run(["config", "user.email", "researcher@markdiff.local"])

    def set_author(self, name: str, email: str) -> None:
        """Update local Git author identity for commits in this workspace."""
        self.ensure_repo()
        cleaned_name = name.strip()
        cleaned_email = email.strip()
        if cleaned_name:
            self._run(["config", "user.name", cleaned_name])
        if cleaned_email:
            self._run(["config", "user.email", cleaned_email])

    def has_commits(self) -> bool:
        """Return True if the repository has at least one commit."""
        if not self.is_initialized():
            return False
        res = self._run(["rev-parse", "--verify", "HEAD"], check=False)
        return res.returncode == 0

    def head_commit(self) -> str | None:
        """Return the current HEAD short commit hash, or None if unborn."""
        if not self.has_commits():
            return None
        res = self._run(["rev-parse", "--short", "HEAD"], check=False)
        return res.stdout.strip() if res.returncode == 0 else None

    def current_branch(self) -> str | None:
        """Return the active branch name, or None if detached/uninitialized."""
        if not self.is_initialized():
            return None
        res = self._run(["symbolic-ref", "--short", "HEAD"], check=False)
        return res.stdout.strip() if res.returncode == 0 else None

    def commit_paths(self, paths: list[str], message: str) -> CommitInfo:
        """Stage specified workspace-relative paths and create a commit."""
        self.ensure_repo()
        cleaned_message = message.strip()
        if not cleaned_message:
            raise GitError("Commit message cannot be empty.")

        # Use -A on each path so deletions are staged cleanly too.
        self._run(["add", "-A", "--", *paths])
        status = self._run(["status", "--porcelain", "--", *paths])
        if not status.stdout.strip():
            raise GitError("No changes to commit for this document.")

        self._run(["commit", "-m", cleaned_message])
        history = self.log(limit=1)
        if not history:
            raise GitError("Commit succeeded but failed to read commit metadata.")
        logger.info(
            "committed %s in %s: %s",
            history[0].short_hash,
            self.workspace_dir.name,
            cleaned_message,
        )
        return history[0]

    def log(self, paths: list[str] | None = None, limit: int = 50) -> list[CommitInfo]:
        """Return commit history ordered newest-first."""
        if not self.has_commits():
            return []
        sep = "\x1f"
        fmt = f"%H{sep}%h{sep}%an{sep}%ad{sep}%s"
        cmd = [
            "log",
            f"-n{limit}",
            "--date=short",
            f"--pretty=format:{fmt}",
        ]
        if paths:
            cmd.extend(["--", *paths])
        res = self._run(cmd, check=False)
        if res.returncode != 0 or not res.stdout.strip():
            return []

        commits: list[CommitInfo] = []
        for line in res.stdout.splitlines():
            parts = line.split(sep)
            if len(parts) == 5:
                commits.append(
                    CommitInfo(
                        hash=parts[0],
                        short_hash=parts[1],
                        author=parts[2],
                        date=parts[3],
                        message=parts[4],
                    )
                )
        return commits

    def show_file(self, commit_hash: str, rel_path: str) -> str | None:
        """Return file contents at a specific commit, or None if absent."""
        if not self.has_commits():
            return None
        posix_path = rel_path.replace("\\", "/")
        res = self._run(["show", f"{commit_hash}:{posix_path}"], check=False)
        if res.returncode != 0:
            return None
        return res.stdout

    def is_file_dirty(self, rel_paths: list[str]) -> bool:
        """Return True if any of the given paths differ from HEAD or are untracked."""
        if not self.is_initialized():
            return True
        if not self.has_commits():
            return True
        res = self._run(["status", "--porcelain", "--", *rel_paths], check=False)
        return bool(res.stdout.strip())

    def revert_paths_to_commit(self, commit_hash: str, rel_paths: list[str]) -> None:
        """Restore specified paths from a given historical commit into working tree."""
        self.ensure_repo()
        if not self.has_commits():
            raise GitError("No commits exist yet to revert to.")
        # Verify commit exists.
        verify = self._run(["rev-parse", "--verify", commit_hash], check=False)
        if verify.returncode != 0:
            raise GitError(f"Commit '{commit_hash}' not found.")

        for rel_path in rel_paths:
            posix_path = rel_path.replace("\\", "/")
            exists_in_commit = self._run(
                ["cat-file", "-e", f"{commit_hash}:{posix_path}"], check=False
            )
            if exists_in_commit.returncode == 0:
                self._run(["checkout", commit_hash, "--", posix_path])
            else:
                target = self.workspace_dir / rel_path
                if target.is_file():
                    target.unlink()
        logger.info(
            "reverted %s in %s to %s",
            rel_paths,
            self.workspace_dir.name,
            commit_hash[:8],
        )
