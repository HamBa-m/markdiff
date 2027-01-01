# MarkDiff Documentation

**MarkDiff** is a lightweight, **100% offline** web application for drafting research papers in Markdown with visual 4-color diff tracking, Jupyter-style titled blocks, isolated per-draft Git repositories, scientific notation rendering, venue LaTeX/PDF export, and interactive LaTeX math assistance.

- **Repository:** [github.com/HamBa-m/markdiff](https://github.com/HamBa-m/markdiff)
- **Latest Release:** [v0.4.0](https://github.com/HamBa-m/markdiff/releases/tag/v0.4.0)
- **License:** [MITNC-1.1](https://github.com/HamBa-m/markdiff/blob/main/LICENSE) (`LicenseRef-MITNC-1.1`)

![MarkDiff Demo](assets/demo.gif)

## Guides

| Guide | Purpose |
| --- | --- |
| [User Guide](USER_GUIDE.md) | Day-to-day drafting workflow: draft repos, titled blocks, Markdown & LaTeX autocomplete, 4-color diffs, commits/reverts, venue presets, templates, troubleshooting |
| [Architecture](ARCHITECTURE.md) | System overview diagram, backend/frontend module map, sidecar manifest format, diff-engine rules, and `pdflatex` pipeline |
| [API Reference](API.md) | Complete REST endpoint reference, request/response schemas, upload limits, and error codes |
| [Contributing](CONTRIBUTING.md) | Local development setup, branch/PR workflow, required checks (`black`, `pytest`, Playwright E2E, `node --check`), and offline invariants |
