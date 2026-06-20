from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient

from src.config import OutputConfig, SwarmConfig
from src.server.server import app


def test_kb_list_empty():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg = SwarmConfig(output=OutputConfig(dir=tmpdir))
        with patch("src.server.server.load_config", return_value=cfg):
            client = TestClient(app)
            response = client.get("/api/kb")
            assert response.status_code == 200
            assert response.json() == {"files": []}


def test_kb_list_with_files():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)

        # New structure: slug/main.md + slug/references/
        for slug in ("article-1", "article-2"):
            run_dir = tmp_path / slug
            run_dir.mkdir()
            (run_dir / "main.md").write_text("Content", encoding="utf-8")
            refs = run_dir / "references"
            refs.mkdir()
            feat_dir = refs / "event-loop"
            feat_dir.mkdir()
            (feat_dir / "index.md").write_text("Event Loop", encoding="utf-8")

        # Non-md file should be ignored
        (tmp_path / "ignored.txt").write_text("Ignored", encoding="utf-8")

        cfg = SwarmConfig(output=OutputConfig(dir=tmpdir))
        with patch("src.server.server.load_config", return_value=cfg):
            client = TestClient(app)
            response = client.get("/api/kb")
            assert response.status_code == 200
            data = response.json()
            assert "files" in data
            files = data["files"]
            assert len(files) == 2
            slugs = {f["slug"] for f in files}
            assert slugs == {"article-1", "article-2"}
            for f in files:
                assert "modified" in f
                assert f["features"] == [{"name": "event-loop", "files": ["index.md"]}]


def test_kb_content_found():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        run_dir = tmp_path / "article-1"
        run_dir.mkdir()
        (run_dir / "main.md").write_text("Markdown Content", encoding="utf-8")

        cfg = SwarmConfig(output=OutputConfig(dir=tmpdir))
        with patch("src.server.server.load_config", return_value=cfg):
            client = TestClient(app)
            response = client.get("/api/kb/article-1/main.md")
            assert response.status_code == 200
            data = response.json()
            assert data["content"] == "Markdown Content"
            assert "features" in data


def test_kb_content_not_found():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg = SwarmConfig(output=OutputConfig(dir=tmpdir))
        with patch("src.server.server.load_config", return_value=cfg):
            client = TestClient(app)
            response = client.get("/api/kb/nonexistent.md")
            assert response.status_code == 404
            assert "error" in response.json()


def test_kb_content_path_traversal_denied():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg = SwarmConfig(output=OutputConfig(dir=tmpdir))
        with patch("src.server.server.load_config", return_value=cfg):
            client = TestClient(app)
            response = client.get("/api/kb/%2E%2E%2Fsecret.txt")
            assert response.status_code == 403
            assert response.json() == {"error": "access denied"}
