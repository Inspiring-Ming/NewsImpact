"""Raw data for API users and tools (routes/data.py; the website does not use it)."""

from fastapi.testclient import TestClient


def test_events_in_the_engines_terms_with_their_checks_and_prices(site: TestClient) -> None:
    assert site.get("/v1/companies").json()[0]["events"]
    storylines = site.get("/v1/storylines?ticker=GLBX").json()
    assert {s["theme"] for s in storylines} == {"leadership_crisis", "product_safety"}
    crisis = next(s for s in storylines if s["theme"] == "leadership_crisis")
    assert site.get(f"/v1/storylines/{crisis['storyline_id']}/assessment").json()["conclusion"]
    assert site.get(f"/v1/storylines/{crisis['storyline_id']}/prices").json()["points"]
    assert site.get("/v1/storylines/missing").status_code == 404


def test_sources_articles_and_the_research_checks(site: TestClient) -> None:
    assert len(site.get("/v1/sources").json()) == 4 and site.get("/v1/coverage").json()
    assert site.get("/v1/sources/nope/reliability").status_code == 404
    assert len(site.get("/v1/articles?limit=3").json()) == 3
    assert site.get("/v1/articles?limit=0").status_code == 422
    assert site.get("/v1/calibration").json()["reactions"]
    assert site.get("/v1/evaluation").json()["examples"] >= 50
