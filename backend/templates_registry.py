"""Global LaTeX template registry stored under `<workspace>/templates/`.

Each uploaded template has explicit metadata in `registry.json`:
- `filename`: sanitized file name inside `<workspace>/templates/`
- `name`: user-chosen display name (e.g., "IJCAI 2027", "IEEE Conference")
- `type`: `"main"` (`.cls` / `.sty` layout/style) or `"bib"` (`.bst` bibliography style)
- `options`: optional LaTeX class/package options (e.g., `"conference"`, `"sigconf"`)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.storage import ALLOWED_TEMPLATE_EXTENSIONS, sanitize_template_filename

REGISTRY_FILENAME = "registry.json"
VALID_TEMPLATE_TYPES = {"main", "bib"}


def infer_template_type(filename: str) -> str:
    """Infer default template type from extension (`.bst` → `bib`, else `main`)."""
    return "bib" if Path(filename).suffix.lower() == ".bst" else "main"


def _default_display_name(filename: str) -> str:
    stem = Path(filename).stem
    return stem.replace("_", " ").replace("-", " ").strip() or filename


class TemplateRegistry:
    """Manages global LaTeX templates shared across all MarkDiff drafts."""

    def __init__(self, templates_dir: Path) -> None:
        self.templates_dir = templates_dir.resolve()
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.templates_dir / REGISTRY_FILENAME

    def _load_raw(self) -> dict[str, dict[str, Any]]:
        if not self.registry_path.is_file():
            return {}
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(k): v for k, v in data.items() if isinstance(v, dict)}

    def _save_raw(self, data: dict[str, dict[str, Any]]) -> None:
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path.write_text(
            json.dumps(data, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def _build_entry(self, filename: str, meta: dict[str, Any]) -> dict[str, Any]:
        ext = Path(filename).suffix.lower()
        t_type = str(meta.get("type") or infer_template_type(filename)).lower()
        if t_type not in VALID_TEMPLATE_TYPES:
            t_type = infer_template_type(filename)
        name = str(meta.get("name") or _default_display_name(filename)).strip()
        if not name:
            name = _default_display_name(filename)
        options = str(meta.get("options") or "").strip()
        preamble = str(meta.get("preamble") or "").strip()
        file_path = self.templates_dir / filename
        size_bytes = file_path.stat().st_size if file_path.is_file() else 0
        return {
            "filename": filename,
            "stem": Path(filename).stem,
            "extension": ext,
            "name": name,
            "type": t_type,
            "options": options,
            "preamble": preamble,
            "size_bytes": size_bytes,
            "relative_path": f"templates/{filename}",
        }

    def list_templates(self) -> list[dict[str, Any]]:
        """List all template files in `<workspace>/templates/` merged with registry metadata."""
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        raw = self._load_raw()
        entries: list[dict[str, Any]] = []
        dirty = False

        disk_files = sorted(
            p.name
            for p in self.templates_dir.iterdir()
            if p.is_file()
            and p.name != REGISTRY_FILENAME
            and p.suffix.lower() in ALLOWED_TEMPLATE_EXTENSIONS
        )
        disk_set = set(disk_files)

        # Prune stale registry entries whose files were removed manually.
        for key in list(raw.keys()):
            if key not in disk_set:
                raw.pop(key, None)
                dirty = True

        for fname in disk_files:
            meta = raw.get(fname, {})
            entry = self._build_entry(fname, meta)
            if fname not in raw:
                raw[fname] = {
                    "name": entry["name"],
                    "type": entry["type"],
                    "options": entry["options"],
                    "preamble": entry["preamble"],
                }
                dirty = True
            entries.append(entry)

        if dirty:
            self._save_raw(raw)
        return entries

    def get_template(self, filename: str) -> dict[str, Any] | None:
        """Return metadata for a single registered template, or None if missing."""
        safe = sanitize_template_filename(filename)
        if not (self.templates_dir / safe).is_file():
            return None
        raw = self._load_raw()
        return self._build_entry(safe, raw.get(safe, {}))

    def save_template(
        self,
        filename: str,
        data: bytes,
        *,
        name: str | None = None,
        template_type: str | None = None,
        options: str = "",
        preamble: str = "",
    ) -> dict[str, Any]:
        """Save template bytes and register its display name, type, and options."""
        safe = sanitize_template_filename(filename)
        target = (self.templates_dir / safe).resolve()
        if target.parent != self.templates_dir:
            raise ValueError(f"Path escape detected for template '{filename}'.")
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

        t_type = (template_type or infer_template_type(safe)).strip().lower()
        if t_type not in VALID_TEMPLATE_TYPES:
            raise ValueError(
                f"Invalid template type '{template_type}'. Must be 'main' or 'bib'."
            )
        clean_name = (name or "").strip() or _default_display_name(safe)
        clean_options = (options or "").strip()

        raw = self._load_raw()
        raw[safe] = {
            "name": clean_name,
            "type": t_type,
            "options": clean_options,
            "preamble": (preamble or "").strip(),
        }
        self._save_raw(raw)
        return self._build_entry(safe, raw[safe])

    def update_template(
        self,
        filename: str,
        *,
        name: str | None = None,
        template_type: str | None = None,
        options: str | None = None,
        preamble: str | None = None,
    ) -> dict[str, Any]:
        """Update metadata (name, type, options) of an existing global template."""
        safe = sanitize_template_filename(filename)
        if not (self.templates_dir / safe).is_file():
            raise FileNotFoundError(f"Template '{safe}' not found.")

        raw = self._load_raw()
        cur = dict(raw.get(safe, {}))
        if name is not None:
            cleaned = name.strip()
            if not cleaned:
                raise ValueError("Template name cannot be empty.")
            cur["name"] = cleaned
        if template_type is not None:
            cleaned_type = template_type.strip().lower()
            if cleaned_type not in VALID_TEMPLATE_TYPES:
                raise ValueError(
                    f"Invalid template type '{template_type}'. Must be 'main' or 'bib'."
                )
            cur["type"] = cleaned_type
        if options is not None:
            cur["options"] = options.strip()
        if preamble is not None:
            cur["preamble"] = preamble.strip()

        raw[safe] = cur
        self._save_raw(raw)
        return self._build_entry(safe, cur)

    def delete_template(self, filename: str) -> None:
        """Delete a template file and remove it from `registry.json`."""
        safe = sanitize_template_filename(filename)
        target = (self.templates_dir / safe).resolve()
        if target.parent != self.templates_dir:
            raise ValueError(f"Path escape detected for template '{filename}'.")
        if not target.is_file():
            raise FileNotFoundError(f"Template '{safe}' not found.")
        target.unlink()
        raw = self._load_raw()
        if safe in raw:
            raw.pop(safe, None)
            self._save_raw(raw)
