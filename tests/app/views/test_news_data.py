"""The assistant's data (views/news_data.py): its tools read the latest snapshot and the
stored articles, as the website shows them."""

from newsimpact.app.config import Settings
from newsimpact.app.demo import run_demo
from newsimpact.app.views.news_data import SnapshotNewsData
from newsimpact.app.wiring import build_services


def _demo():  # type: ignore[no-untyped-def]
    svc = build_services(Settings(env="test", profile="demo"))
    run_demo(svc)
    return svc


def test_the_tools_read_live_events_and_articles_from_the_snapshot() -> None:
    svc = _demo()
    data = SnapshotNewsData(svc)
    events = data.events(None, 3650)  # the demo news is dated in the past
    assert events and {"event_id", "company", "stock_vs_index", "confirmed"} <= set(events[0])
    detail = data.event(events[0]["event_id"])
    assert detail and detail["updates"] and detail["updates"][0]["articles"][0]["url"]
    word = detail["updates"][0]["articles"][0]["title"].split()[0]
    assert data.articles(word, None, 3650)
    assert data.event("missing") is None
