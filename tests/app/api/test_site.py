"""The site shell (app/api/__init__.py): health stays open, a new release shows at once, big
answers are compressed."""

from pathlib import Path

from fastapi.testclient import TestClient

from newsimpact.app.api import create_app
from newsimpact.app.config import Settings
from newsimpact.app.wiring import build_services


def test_health_answers_without_sign_in(empty_site: TestClient) -> None:
    assert empty_site.get("/health").json()["status"] == "ok"


def test_a_new_release_shows_at_once(tmp_path: Path) -> None:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html></html>")
    (tmp_path / "assets" / "index-abc123.js").write_text("")
    settings = Settings(env="test", profile="demo", web_dir=tmp_path)
    client = TestClient(create_app(build_services(settings)))
    assert client.get("/").headers["cache-control"] == "no-cache"  # the page is re-checked
    assert "immutable" in client.get("/assets/index-abc123.js").headers["cache-control"]


def test_big_answers_are_compressed(site: TestClient) -> None:
    page = site.get("/v1/watchlist", headers={"Accept-Encoding": "gzip"})
    assert page.headers.get("content-encoding") == "gzip"
