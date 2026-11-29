"""/v1/account and sign-in (routes/account.py, api/auth.py): every /v1 route needs a user,
admin routes need an admin, each person stars their own companies, and a public demo lets
visitors read while only the owner changes things."""

from dataclasses import replace

from fastapi.testclient import TestClient

from newsimpact.app.api import create_app
from newsimpact.app.config import Settings
from newsimpact.app.wiring import build_services
from newsimpact.identity.models import ADMIN, User

USERS = {"ana-token": User(user_id="ana"), "boss-token": User(user_id="boss", roles=(ADMIN,))}


class TokenAuth:
    """Stands in for a real provider (Cognito): a known token -> its user."""

    def user_for(self, token: str | None) -> User | None:
        return USERS.get(token or "")


def _client() -> TestClient:
    svc = build_services(Settings(env="test", profile="demo"))
    return TestClient(create_app(replace(svc, auth=TokenAuth())))


def _as(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_routes_need_sign_in_but_health_stays_open() -> None:
    client = _client()
    assert client.get("/health").status_code == 200
    assert client.get("/v1/companies").status_code == 401
    assert client.get("/v1/companies", headers=_as("wrong")).status_code == 401
    assert client.get("/v1/companies", headers=_as("ana-token")).status_code == 200


def test_admin_routes_need_an_admin() -> None:
    client = _client()
    assert client.post("/v1/demo/load", headers=_as("ana-token")).status_code == 403
    assert client.post("/v1/demo/load", headers=_as("boss-token")).status_code == 200


def test_each_user_has_their_own_starred_companies() -> None:
    client = _client()
    client.put("/v1/account/starred/GLBX", headers=_as("ana-token"))
    assert client.get("/v1/account/starred", headers=_as("ana-token")).json() == ["GLBX"]
    assert client.get("/v1/account/starred", headers=_as("boss-token")).json() == []


def test_alert_routes_answer_per_user() -> None:
    client = _client()
    assert client.get("/v1/account", headers=_as("ana-token")).json()["alerts"] == "off"
    assert client.post("/v1/account/alerts/test", headers=_as("ana-token")).status_code == 409
    client.put("/v1/account/starred/GLBX", headers=_as("ana-token"))
    assert client.delete("/v1/account/starred/GLBX", headers=_as("ana-token")).json() == []
    assert client.put("/v1/account/starred/NOPE", headers=_as("ana-token")).status_code == 404


def test_a_public_demo_lets_everyone_read_and_only_the_owner_change_things() -> None:
    import pytest
    from pydantic import SecretStr

    key = "k" * 32
    settings = Settings(env="test", profile="demo", auth="demo", admin_token=SecretStr(key))
    client = TestClient(create_app(build_services(settings)))
    owner = {"Authorization": f"Bearer {key}"}
    assert client.get("/v1/account").json() == {"user_id": "visitor", "admin": False,
                                                 "guest": True, "alerts": "off"}  # fmt: skip
    assert client.get("/v1/watchlist").status_code == 200  # reading needs no sign-in
    assert client.get("/v1/evaluation").status_code == 403  # raw data: signed-in API users
    assert client.put("/v1/account/starred/GLBX").status_code == 403  # the followed list is shared
    assert client.post("/v1/monitor/run").status_code == 403  # rounds cost money
    assert client.post("/v1/account/alerts/test").status_code == 403
    assert client.get("/v1/account", headers=owner).json()["admin"] is True
    assert client.put("/v1/account/starred/GLBX", headers=owner).json() == ["GLBX"]
    assert client.get("/v1/evaluation", headers=owner).status_code == 200
    with pytest.raises(ValueError, match="everyone admin"):
        build_services(Settings(env="prod", profile="demo", auth="local"))
    with pytest.raises(ValueError, match="at least 24"):
        build_services(
            Settings(env="test", profile="demo", auth="demo", admin_token=SecretStr("short"))
        )
