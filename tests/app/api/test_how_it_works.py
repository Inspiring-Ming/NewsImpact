"""GET /v1/how-it-works: the How it works page in one answer (web/src/features/how-it-works)."""

from fastapi.testclient import TestClient


def test_sources_are_listed_with_their_starting_trust_before_any_news(
    empty_site: TestClient,
) -> None:
    sources = empty_site.get("/v1/how-it-works").json()["sources"]
    assert {s["source"]["source_id"] for s in sources} == {"wire-alpha", "daily-markets",
                                                          "rumor-blog", "globex-ir"}  # fmt: skip


def test_every_number_comes_with_its_reason(site: TestClient) -> None:
    page = site.get("/v1/how-it-works").json()
    assert "rationale" in page["settings"]["market"]
    assert page["llm_presets"]["quality"]["model"] == "claude-opus-5-5"
    assert page["source_priors"]["wire"]["why"] and page["prior_strength"] == 10
    assert {c["source_id"]: c for c in page["outlets"]}["wire-alpha"]["in_stories"] > 0
    assert 0 <= page["recent_confirmed"] <= page["recent_events"]


def test_each_event_type_has_steps_a_window_and_cases_judged_against_chance(
    site: TestClient,
) -> None:
    page = site.get("/v1/how-it-works").json()
    types = {t["theme"]: t for t in page["types"]}
    assert set(types) == {p["theme"] for p in page["event_types"]}
    for t in types.values():
        assert t["window_why"] and t["steps"] and t["confirmed"] <= t["events"]
        assert all(c["finding"] and c["source"] and 0 < c["chance"] < 1 for c in t["cases"])
    takeover = [c["label"] for c in types["m_and_a"]["cases"][:2]]
    assert takeover == ["company is the target", "company is the buyer"]
