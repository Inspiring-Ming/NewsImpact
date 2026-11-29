"""POST /v1/assistant/ask and GET /v1/assistant (routes/assistant.py): without a language
model the assistant says so."""

from fastapi.testclient import TestClient

from newsimpact.app.api import create_app
from newsimpact.app.config import Settings
from newsimpact.app.wiring import build_services


def test_without_a_language_model_the_route_says_so() -> None:
    client = TestClient(create_app(build_services(Settings(env="test", profile="demo"))))
    assert client.get("/v1/assistant").json() == {"available": False}
    answer = client.post("/v1/assistant/ask", json={"question": "Why did Globex fall?"}).json()
    assert answer["status"] == "unavailable"
    assert client.post("/v1/assistant/ask", json={"question": ""}).status_code == 422
