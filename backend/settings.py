"""Local JSON persistence for MarkDiff application settings."""

from __future__ import annotations

import json
from pathlib import Path

from backend.models import AppSettings

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SETTINGS_PATH = BASE_DIR / ".markdiff-settings.json"


class SettingsStore:
    """Reads and writes validated `AppSettings` to a local JSON file."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = (path or DEFAULT_SETTINGS_PATH).resolve()

    def load(self, *, default_workspace: str) -> AppSettings:
        """Load persisted settings, falling back to defaults if absent or invalid."""
        if not self.path.is_file():
            return AppSettings(workspace_dir=default_workspace)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppSettings(workspace_dir=default_workspace)
        if not raw.get("workspace_dir"):
            raw["workspace_dir"] = default_workspace
        try:
            return AppSettings(**raw)
        except ValueError:
            return AppSettings(workspace_dir=default_workspace)

    def save(self, settings: AppSettings) -> AppSettings:
        """Persist validated settings to disk."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(settings.model_dump(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return settings
