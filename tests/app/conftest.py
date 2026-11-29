"""Shared by the app tests: the website's API on the fictional demo data, through the real
wiring (no network, no keys, no cost)."""

import pytest
from fastapi.testclient import TestClient

from newsimpact.app.api import create_app
from newsimpact.app.config import Settings
from newsimpact.app.wiring import build_services


def _demo_site(**settings: object) -> TestClient:
    return TestClient(create_app(build_services(Settings(env="test", profile="demo", **settings))))


@pytest.fixture
def empty_site() -> TestClient:
    """A fresh site on the demo profile, before any news is read."""
    return _demo_site()


@pytest.fixture
def site() -> TestClient:
    """A fresh demo site with the demo news read (one round: feeds, follow-up, checks)."""
    client = _demo_site()
    assert client.post("/v1/demo/load").json() == {"from_feeds": 5, "from_follow_up": 5}
    return client
