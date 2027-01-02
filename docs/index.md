# MarkDiff Documentation

**MarkDiff** is a lightweight, **100% offline** web application for drafting research papers in Markdown with visual 4-color diff tracking, Jupyter-style titled blocks, isolated per-draft Git repositories, scientific notation rendering, venue LaTeX/PDF export, and interactive LaTeX math assistance.

- **Repository:** [github.com/HamBa-m/markdiff](https://github.com/HamBa-m/markdiff)
- **Latest Release:** [v0.5.0](https://github.com/HamBa-m/markdiff/releases/tag/v0.5.0)
- **License:** [MITNC-1.1](https://github.com/HamBa-m/markdiff/blob/main/LICENSE) (`LicenseRef-MITNC-1.1`)

![MarkDiff Demo](assets/demo.gif)

> More clips: [Tables & References](assets/tables-and-refs.gif) · [Multi-Author, Templates & System Status](assets/templates-and-git.gif)

## Guides

| Guide | Purpose |
| --- | --- |
| [User Guide](USER_GUIDE.md) | Day-to-day drafting workflow: draft repos, multi-author metadata, collapsible blocks, slicing, undo/redo, tables, `@key` citations, global templates (`main`/`bib`), System Status, and troubleshooting |
| [Architecture](ARCHITECTURE.md) | System overview diagram, backend/frontend module map, sidecar manifest format, diff-engine rules, and `pdflatex` pipeline |
| [API Reference](API.md) | Complete REST endpoint reference, request/response schemas, upload limits, and error codes |
| [Contributing](CONTRIBUTING.md) | Local development setup, branch/PR workflow, required checks (`black`, `pytest`, Playwright E2E, `node --check`), and offline invariants |
