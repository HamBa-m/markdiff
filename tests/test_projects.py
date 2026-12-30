"""Tests for project-per-folder draft Git repositories (Option A)."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app


def test_projects_are_isolated_git_repos_with_single_md(tmp_path: Path) -> None:
    client = TestClient(
        create_app(workspace_dir=tmp_path, settings_path=tmp_path / "settings.json")
    )

    # Create two independent draft repos.
    p1 = client.post(
        "/api/projects",
        json={
            "name": "neurips_2026",
            "title": "Abstract",
            "initial_content": "NeurIPS draft v1.",
        },
    )
    p2 = client.post(
        "/api/projects",
        json={
            "name": "aamas_2026",
            "title": "Abstract",
            "initial_content": "AAMAS draft v1.",
        },
    )
    assert p1.status_code == 201
    assert p2.status_code == 201
    assert (tmp_path / "neurips_2026" / ".git").is_dir()
    assert (tmp_path / "neurips_2026" / "figures").is_dir()
    assert (tmp_path / "neurips_2026" / "templates").is_dir()
    assert (tmp_path / "neurips_2026" / "neurips_2026.md").is_file()
    assert (tmp_path / "aamas_2026" / ".git").is_dir()

    # Commit p1 without affecting p2.
    c1 = client.post(
        "/api/projects/neurips_2026/commit",
        json={"message": "Initial NeurIPS commit", "blocks": p1.json()["blocks"]},
    )
    assert c1.status_code == 200

    projects = {p["id"]: p for p in client.get("/api/projects").json()}
    assert projects["neurips_2026"]["dirty"] is False
    assert projects["neurips_2026"]["head_commit"] == c1.json()["short_hash"]
    assert projects["aamas_2026"]["dirty"] is True
    assert projects["aamas_2026"]["head_commit"] is None

    # Upload figure and template scoped to neurips_2026 only.
    fig = client.post(
        "/api/projects/neurips_2026/figures",
        files={"file": ("curve.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert fig.status_code == 201
    assert client.get("/project-figures/neurips_2026/curve.png").status_code == 200
    assert client.get("/project-figures/aamas_2026/curve.png").status_code == 404

    tpl = client.post(
        "/api/projects/neurips_2026/templates",
        files={"file": ("neurips_2026.sty", b"% sty", "text/plain")},
    )
    assert tpl.status_code == 201
    assert client.get("/api/projects/neurips_2026/templates").json() == [
        "neurips_2026.sty"
    ]
    assert client.get("/api/projects/aamas_2026/templates").json() == []

    # Edit, diff, revert on neurips_2026.
    b_id = p1.json()["blocks"][0]["id"]
    client.put(
        "/api/projects/neurips_2026",
        json={
            "blocks": [
                {"id": b_id, "title": "Abstract", "content": "NeurIPS draft v2."}
            ]
        },
    )
    diff = client.get("/api/projects/neurips_2026/diff")
    assert diff.status_code == 200
    assert diff.json()["summary"]["edit"] == 1

    reverted = client.post(
        "/api/projects/neurips_2026/revert",
        json={"commit_hash": c1.json()["hash"]},
    )
    assert reverted.status_code == 200
    assert reverted.json()["blocks"][0]["content"] == "NeurIPS draft v1."

    # Delete p2 only.
    deleted = client.delete("/api/projects/aamas_2026")
    assert deleted.status_code == 200
    assert [p["id"] for p in client.get("/api/projects").json()] == ["neurips_2026"]
