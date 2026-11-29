"""GET /v1/watchlist: the Watchlist page in one answer (web/src/features/watchlist)."""

from fastapi.testclient import TestClient


def test_the_page_has_the_news_of_the_day_and_every_followed_company(site: TestClient) -> None:
    page = site.get("/v1/watchlist").json()
    assert page["news"]["sources_enabled"] == 4 and page["news"]["source_order"]
    companies = page["companies"]
    assert companies[0]["events"], "companies with events come first"
    orbit = next(c for c in companies if c["ticker"] == "ORBT")
    assert orbit["events"] == [] and orbit["name"] == "Orbit Auto"


def test_an_event_card_carries_everything_a_row_and_the_map_show(site: TestClient) -> None:
    globex = next(c for c in site.get("/v1/watchlist").json()["companies"] if c["ticker"] == "GLBX")
    assert globex["sector"] == "Consumer Discretionary" and globex["index_name"] == "market index"
    change = next(e for e in globex["events"] if e["event_type"] == "Leadership change")
    assert [u["title"] for u in change["updates"]] == [
        "Leader under pressure", "Leader steps down", "New leader named"]  # fmt: skip
    assert change["stock_move"] < 0 and change["stock_move_unusual"] is True
    assert change["stock_move_status"] == "measured" and change["move_so_far"] is None
    assert change["verified"] and change["latest_url"].startswith("http")
    assert change["priority"] in {"act", "check"} and change["checks"][0]["url"]
    assert len(change["brief"]) == 3 and change["brief_by"] == "rules"
    assert change["record"]["n"] == 0  # the only such event: it is not its own evidence
    assert all(u["articles"] for u in change["updates"])
    assert -1 <= change["tone"] <= 1 and change["next_update"] is None
    assert change["sources"] >= 3 and change["notes"] and change["watch"]
    assert change["research"][0]["source"] and change["expectation"]["source"]


def test_events_carry_a_small_price_line_from_before_the_event(site: TestClient) -> None:
    events = [e for c in site.get("/v1/watchlist").json()["companies"] for e in c["events"]]
    lines = [e for e in events if len(e["spark"]) > 1]
    assert lines, "the demo has prices, so measured events get a line"
    e = lines[0]
    assert 0 < e["spark_event_at"] < len(e["spark"])  # a few closes before the event day
    assert e["spark"][e["spark_event_at"] - 1] == 0  # the close before the event is the zero line


def test_a_companys_events_come_newest_first(site: TestClient) -> None:
    for company in site.get("/v1/watchlist").json()["companies"]:
        newest = [e["last_update_at"] for e in company["events"]]
        assert newest == sorted(newest, reverse=True), company["ticker"]
        for e in company["events"]:  # the newest update, whatever order reports arrived in
            assert e["last_update_at"] == max(u["published_at"] for u in e["updates"])
