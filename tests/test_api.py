"""End-to-end FastAPI endpoint tests for MarkDiff."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app


def test_document_lifecycle_diff_commit_revert_export(tmp_path: Path) -> None:
    client = TestClient(create_app(workspace_dir=tmp_path))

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
