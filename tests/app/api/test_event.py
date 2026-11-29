"""GET /v1/events/{id}: the Event page in one answer (web/src/features/event)."""

from fastapi.testclient import TestClient


def test_the_page_has_the_card_its_updates_the_reaction_check_and_prices(site: TestClient) -> None:
    globex = next(c for c in site.get("/v1/watchlist").json()["companies"] if c["ticker"] == "GLBX")
    change = next(e for e in globex["events"] if e["event_type"] == "Leadership change")
    event = site.get(f"/v1/events/{change['event_id']}").json()
    assert event["company"]["name"] == "Globex Motors"
    assert [e["event_id"] for e in event["company"]["events"]] == [change["event_id"]]
    assert event["storyline"]["theme"] == "leadership_crisis"
    assert event["assessment"]["conclusion"] and event["assessment"]["provenance"]["components"]
    assert event["prices"]["points"] and event["prices"]["benchmark"] == "MKT"


def test_an_unknown_event_is_not_found(site: TestClient) -> None:
    assert site.get("/v1/events/missing").status_code == 404
