"""/v1/monitor: is the system running (the header's status); running a round and loading the
demo data are for admins (routes/monitor.py)."""

from fastapi.testclient import TestClient


def test_a_round_needs_data_first_and_the_demo_loads_once(empty_site: TestClient) -> None:
    assert empty_site.post("/v1/monitor/run").status_code == 409  # demo needs its data first
    assert empty_site.post("/v1/demo/load").json() == {"from_feeds": 5, "from_follow_up": 5}
    assert empty_site.post("/v1/demo/load").status_code == 409
    assert empty_site.post("/v1/monitor/run").json()["last_new_articles"] == 0


def test_the_status_says_what_it_reads_and_spends(site: TestClient) -> None:
    status = site.get("/v1/monitor").json()
    assert status["articles"] == 10 and status["llm"] == "off" and status["profile"] == "demo"
    assert status["market_data"] == "synthetic demo prices" and status["events_open"] >= 1


def test_failed_messages_are_counted_and_an_admin_can_replay_them(site: TestClient) -> None:
    assert site.get("/v1/monitor").json()["failed_messages"] == 0
    assert site.post("/v1/monitor/replay").json() == {"delivered": 0, "still_failing": 0}
