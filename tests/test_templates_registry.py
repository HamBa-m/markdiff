"""Tests for global TemplateRegistry CRUD, Settings auto-reset, and project rename."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app


def test_global_templates_crud_and_settings_reset(tmp_path: Path) -> None:
    app = create_app(
        workspace_dir=tmp_path / "papers",
        settings_path=tmp_path / "settings.json",
    )
    client = TestClient(app)

    # Upload a main .sty template
    up_main = client.post(
        "/api/templates",
        files={"file": ("ijcai27.sty", b"% stub sty", "text/plain")},
        data={"name": "IJCAI 2027", "type": "main", "options": ""},
    )
    assert up_main.status_code == 201
    assert up_main.json()["name"] == "IJCAI 2027"
    assert up_main.json()["type"] == "main"

    # Upload a bib .bst template
    up_bib = client.post(
        "/api/templates",
        files={"file": ("named.bst", b"% stub bst", "text/plain")},
        data={"name": "Named Bib", "type": "bib"},
    )
    assert up_bib.status_code == 201
    assert up_bib.json()["type"] == "bib"

    # Select both in Settings
    cur = client.get("/api/settings").json()["settings"]
    cur["latex_preset"] = "ijcai27.sty"
    cur["bib_style"] = "named.bst"
    saved = client.put("/api/settings", json=cur)
    assert saved.status_code == 200
    assert saved.json()["settings"]["latex_preset"] == "ijcai27.sty"
    assert saved.json()["settings"]["bib_style"] == "named.bst"

    # Edit display name & options
    ed = client.put(
        "/api/templates/ijcai27.sty",
        json={"name": "IJCAI 2027 Official", "options": "final"},
    )
    assert ed.status_code == 200
    assert ed.json()["name"] == "IJCAI 2027 Official"
    assert ed.json()["options"] == "final"

    # Deleting active templates auto-resets Settings to article / builtin
    assert client.delete("/api/templates/ijcai27.sty").status_code == 200
    assert client.delete("/api/templates/named.bst").status_code == 200
    after = client.get("/api/settings").json()["settings"]
    assert after["latex_preset"] == "article"
    assert after["bib_style"] == "builtin"


def test_project_rename_preserves_git_history(tmp_path: Path) -> None:
    app = create_app(
        workspace_dir=tmp_path / "papers",
        settings_path=tmp_path / "settings.json",
    )
    client = TestClient(app)

    created = client.post(
        "/api/projects",
        json={"name": "draft_one", "title": "Intro", "initial_content": "Hello."},
    )
    assert created.status_code == 201

    committed = client.post(
        "/api/projects/draft_one/commit",
        json={"message": "initial commit"},
    )
    assert committed.status_code == 200

    renamed = client.patch(
        "/api/projects/draft_one",
        json={"name": "final_paper"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["id"] == "final_paper"

    history = client.get("/api/projects/final_paper/history").json()
    assert len(history) == 1
    assert history[0]["message"] == "initial commit"
