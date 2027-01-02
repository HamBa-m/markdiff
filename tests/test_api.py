"""End-to-end FastAPI endpoint tests for MarkDiff."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app


def test_document_lifecycle_diff_commit_revert_export(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            workspace_dir=tmp_path,
            settings_path=tmp_path / "settings.json",
        )
    )

    # Health check
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # Create file
    created = client.post(
        "/api/files",
        json={
            "filename": "paper.md",
            "title": "Abstract",
            "initial_content": "Initial draft sentence.",
        },
    )
    assert created.status_code == 201
    doc = created.json()
    block_id = doc["blocks"][0]["id"]

    # Commit v1
    c1 = client.post(
        "/api/files/paper.md/commit",
        json={"message": "Initial commit", "blocks": doc["blocks"]},
    )
    assert c1.status_code == 200
    c1_hash = c1.json()["hash"]

    # Edit text & save
    updated_blocks = [
        {"id": block_id, "title": "Abstract", "content": "Revised draft sentence."}
    ]
    saved = client.put("/api/files/paper.md", json={"blocks": updated_blocks})
    assert saved.status_code == 200
    assert saved.json()["dirty"] is True

    # Diff detects blue edit
    diff = client.get("/api/files/paper.md/diff")
    assert diff.status_code == 200
    assert diff.json()["summary"]["edit"] == 1
    spans = diff.json()["blocks"][0]["spans"]
    assert any(s["kind"] == "edit" and s["old_text"] == "Initial" for s in spans)

    # Export LaTeX
    tex = client.post("/api/files/paper.md/export/latex", json={})
    assert tex.status_code == 200
    assert r"\begin{document}" in tex.json()["tex_source"]

    # Upload figure
    fig = client.post(
        "/api/figures",
        files={"file": ("plot.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert fig.status_code == 201
    assert fig.json()["relative_path"].startswith("figures/")

    # Revert back to c1
    reverted = client.post("/api/files/paper.md/revert", json={"commit_hash": c1_hash})
    assert reverted.status_code == 200
    assert reverted.json()["blocks"][0]["content"] == "Initial draft sentence."

    # Delete
    deleted = client.delete("/api/files/paper.md")
    assert deleted.status_code == 200
    assert client.get("/api/files").json() == []


def test_settings_get_update_and_latex_author(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    cfg = tmp_path / "settings.json"
    client = TestClient(create_app(workspace_dir=ws, settings_path=cfg))

    initial = client.get("/api/settings")
    assert initial.status_code == 200
    assert initial.json()["settings"]["default_author"] == "Author"
    assert initial.json()["restart_required"] is False

    updated = client.put(
        "/api/settings",
        json={
            "workspace_dir": str(ws),
            "default_author": "Hamza Ba-mohammed",
            "git_author_name": "Hamza",
            "git_author_email": "hamza@example.com",
            "pdflatex_path": "",
            "autosave_delay_ms": 500,
            "spellcheck": True,
        },
    )
    assert updated.status_code == 200
    data = updated.json()
    assert data["settings"]["default_author"] == "Hamza Ba-mohammed"
    assert data["settings"]["autosave_delay_ms"] == 500
    assert data["settings"]["spellcheck"] is True
    assert data["restart_required"] is False

    # Verify default_author flows into LaTeX export
    client.post(
        "/api/files",
        json={
            "filename": "notes.md",
            "title": "Intro",
            "initial_content": "Hello world.",
        },
    )
    tex = client.post("/api/files/notes.md/export/latex", json={})
    assert tex.status_code == 200
    assert r"\author{Hamza Ba-mohammed}" in tex.json()["tex_source"]

    # Changing workspace_dir flags restart_required
    other = tmp_path / "other_ws"
    changed = client.put(
        "/api/settings",
        json={
            "workspace_dir": str(other),
            "default_author": "Hamza Ba-mohammed",
            "git_author_name": "",
            "git_author_email": "",
            "pdflatex_path": "",
            "autosave_delay_ms": 350,
            "spellcheck": False,
        },
    )
    assert changed.status_code == 200
    assert changed.json()["restart_required"] is True
    assert other.is_dir()


def test_template_upload_list_and_delete(tmp_path: Path) -> None:
    client = TestClient(
        create_app(workspace_dir=tmp_path, settings_path=tmp_path / "settings.json")
    )
    assert (tmp_path / "templates").is_dir()
    assert client.get("/api/templates").json() == []

    uploaded = client.post(
        "/api/templates",
        files={"file": ("icml2026.sty", b"% stub sty", "text/plain")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["relative_path"] == "templates/icml2026.sty"
    assert [t["filename"] for t in client.get("/api/templates").json()] == [
        "icml2026.sty"
    ]

    deleted = client.delete("/api/templates/icml2026.sty")
    assert deleted.status_code == 200
    assert client.get("/api/templates").json() == []


def test_metadata_block_persists_in_sidecar_and_exports_to_latex(
    tmp_path: Path,
) -> None:
    client = TestClient(
        create_app(workspace_dir=tmp_path, settings_path=tmp_path / "settings.json")
    )
    created = client.post(
        "/api/projects",
        json={"name": "meta_paper", "title": "Intro", "initial_content": "Body text."},
    )
    assert created.status_code == 201
    blocks = created.json()["blocks"]

    meta = {
        "title": "Adaptive MARL Bounds",
        "author": "Hamza Ba-mohammed",
        "email": "hamza.bamohammed@um6p.ma",
        "date": "December 2026",
    }
    saved = client.put(
        "/api/projects/meta_paper",
        json={"blocks": blocks, "metadata": meta},
    )
    assert saved.status_code == 200
    assert saved.json()["metadata"] == {**meta, "authors": []}

    # Verify plain .md file stays completely untouched by metadata.
    raw_md = (tmp_path / "meta_paper" / "meta_paper.md").read_text(encoding="utf-8")
    assert raw_md == "Body text."

    # Verify LaTeX export uses the metadata fields.
    tex = client.post("/api/projects/meta_paper/export/latex", json={})
    assert tex.status_code == 200
    src = tex.json()["tex_source"]
    assert r"\title{Adaptive MARL Bounds}" in src
    assert r"Hamza Ba-mohammed" in src
    assert r"\texttt{hamza.bamohammed@um6p.ma}" in src
    assert r"\date{December 2026}" in src
