# API Reference

All REST endpoints are served locally by FastAPI (default base URL: `http://127.0.0.1:8000`).

## Error Format & Limits

Errors return JSON with `detail` (and `code` for global handlers):

```json
{
  "detail": "Invalid request — filename: String should have at least 1 character",
  "code": "validation_error"
}
```

| Status | Meaning |
| --- | --- |
| `400` | Invalid filename, unsupported extension, or bad commit ref |
| `404` | Draft, project, figure, or template not found |
| `409` | Duplicate name or commit with no staged changes |
| `413` | Upload exceeds limit (**25 MB** figures, **10 MB** tables, **5 MB** templates) |
| `422` | Request payload validation error (`code: "validation_error"`) |
| `500` | Unhandled server error (`code: "internal_error"`) or `pdflatex` failure |

---

## System, Settings & Logs

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Status, active workspace, `uptime_seconds`, `pdflatex_available`, tool probes (`pdflatex`, `bibtex`, `git` with `available`, `path`, `version`), `active_template`, `active_bib_style`, and root `git_head`. |
| `GET` | `/api/settings` | Persisted `AppSettings` (including `latex_preset` and `bib_style`), `effective_workspace`, `detected_pdflatex`, `latex_presets`, registered `templates`, and `restart_required`. |
| `PUT` | `/api/settings` | Validate and persist `AppSettings` (`latex_preset`: `"article"` or a `main` template filename; `bib_style`: `"builtin"` or a `bib` template filename). Applies `log_level` and workspace Git author immediately. |
| `GET` | `/api/logs?tail=200` | Return up to the last `tail` (`1`–`2000`) lines from `logs/markdiff.log`. |
| `POST` | `/api/tables/parse` | Parse uploaded `.csv`, `.tsv`, `.txt`, or `.xlsx` (`multipart/form-data`, max **10 MB**; optional query params `delimiter`, `sheet`) into normalized rows for the Table Import Modal. Legacy `.xls` returns `400`. |

---

## Draft Repositories (`/api/projects`)

Recommended layout (Option A): each project lives in `<workspace>/<slug>/` with its own `.git/`, single `<slug>.md`, `.markdiff/<slug>.json`, `figures/`, and `templates/`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/projects` | List all draft repositories (`id`, `filename`, `branch`, `dirty`, `head_commit`, `last_commit_message`, `last_commit_date`). |
| `POST` | `/api/projects` | Create a new isolated draft repo (`{ name, title, initial_content }`). Returns `201 Document`. |
| `GET` | `/api/projects/{id}` | Load the project's single `.md` draft (`blocks`, `metadata`, `dirty`, `branch`, `head_commit`). |
| `PUT` | `/api/projects/{id}` | Save `{ blocks, metadata }` (including multi-author `authors[]` entries with `affiliations[]` and `emails[]`) to disk. |
| `PATCH` | `/api/projects/{id}` | Rename project directory (`{ name }`), preserving its `.git/` history. |
| `DELETE` | `/api/projects/{id}` | Delete the project directory from disk. |
| `GET` | `/api/projects/{id}/history` | Return Git commit history (newest first). |
| `POST` | `/api/projects/{id}/commit` | Save optional `blocks`/`metadata`, stage `.md`, sidecar, `figures/`, and `templates/`, and commit (`{ message }`). |
| `POST` | `/api/projects/{id}/revert` | Restore `.md` and sidecar manifest to `{ commit_hash }`. |
| `GET` | `/api/projects/{id}/diff?baseline=` | Compute 4-state diff (`legacy`, `add`, `edit`, `delete`) against `baseline` commit (defaults to `HEAD`). |
| `POST` | `/api/projects/{id}/figures` | Multipart upload (`file`) into `<project>/figures/` (max **25 MB**). Returns `markdown_snippet`. |
| `GET` | `/project-figures/{id}/{filename}` | Serve a project-scoped figure file. |
| `GET` | `/api/projects/{id}/templates` | List uploaded template files in `<project>/templates/`. |
| `POST` | `/api/projects/{id}/templates` | Multipart upload (`file`, max **5 MB**). Allowed: `.sty`, `.cls`, `.bst`, `.def`, `.clo`, `.bbx`, `.cbx`. |
| `DELETE` | `/api/projects/{id}/templates/{filename}` | Remove a template file. |
| `POST` | `/api/projects/{id}/export/latex` | Convert blocks & metadata into `.tex` (`{ filename, tex_source }`). |
| `POST` | `/api/projects/{id}/export/pdf` | Compile `.tex` using local `pdflatex` and return `application/pdf`. |

---

## Legacy Flat Drafts (`/api/files`)

Supported for existing flat drafts inside `papers/`:

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/files` | List flat `.md` files in the workspace root. |
| `POST` | `/api/files` | Create a new flat `.md` draft (`{ filename, title, initial_content }`). |
| `GET` | `/api/files/{filename}` | Load draft blocks and sidecar metadata. |
| `PUT` | `/api/files/{filename}` | Save `{ blocks, metadata, new_filename? }`. |
| `DELETE` | `/api/files/{filename}` | Delete `.md` and sidecar JSON from disk. |
| `GET` | `/api/files/{filename}/history` | Commit history for this file. |
| `POST` | `/api/files/{filename}/commit` | Commit this file and sidecar (+ `figures/`). |
| `POST` | `/api/files/{filename}/revert` | Revert to `{ commit_hash }`. |
| `GET` | `/api/files/{filename}/diff?baseline=` | Compute 4-state diff against `baseline` (or `HEAD`). |
| `POST` | `/api/files/{filename}/export/latex` | Export as `.tex`. |
| `POST` | `/api/files/{filename}/export/pdf` | Compile and download `.pdf`. |
| `POST` | `/api/figures` | Upload figure into root `figures/` (served at `/figures/{filename}`). |
| `GET` | `/api/templates` | List global templates (`TemplateEntry[]`: `filename`, `stem`, `extension`, `name`, `type`, `options`, `preamble`, `size_bytes`, `relative_path`). |
| `POST` | `/api/templates` | Upload a global template (`multipart/form-data`: `file`, optional `name`, `type` = `main` \| `bib`, `options`, `preamble`; max **5 MB**). |
| `PUT` | `/api/templates/{filename}` | Update a global template's `name`, `type`, `options`, or `preamble`. |
| `DELETE` | `/api/templates/{filename}` | Delete a global template file and registry entry (auto-resets active Settings to `article` / `builtin`). |
