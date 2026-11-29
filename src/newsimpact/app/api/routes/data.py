"""Raw data for API users and tools (the website uses the page endpoints instead):
companies, events in the engine's terms (storylines), sources, articles, and the research
checks (calibration across events, reading accuracy on the labelled set)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import TypeAdapter

from newsimpact.app.api.auth import member_user
from newsimpact.app.api.context import ApiContext
from newsimpact.app.views import snapshot
from newsimpact.app.views.companies import CompanyCard
from newsimpact.app.views.event import price_path
from newsimpact.app.views.how_it_works import Evaluation, SourceTrust, evaluation
from newsimpact.market.models import PricePath
from newsimpact.reliability.models import ReliabilityScore
from newsimpact.shared.events import Model
from newsimpact.sources.models import Article, OutletCoverage
from newsimpact.storylines.models import Storyline
from newsimpact.validation.models import (
    Assessment,
    StageChannelCalibration,
    WindowCalibration,
)

CARDS = TypeAdapter(tuple[CompanyCard, ...])


class Calibration(Model):
    reactions: tuple[StageChannelCalibration, ...]
    windows: tuple[WindowCalibration, ...]


def router(api: ApiContext) -> APIRouter:
    # For signed-in API users, not public demo visitors: some calls fetch prices from the
    # paid vendor or compute over every event, which an anonymous crowd must not trigger.
    r = APIRouter(dependencies=[Depends(member_user(api))])
    svc = api.svc

    @r.get("/v1/companies", response_model=list[CompanyCard])
    def companies() -> Response:
        """Every followed company with its events (the latest snapshot)."""
        return Response(CARDS.dump_json(snapshot.latest(svc).companies),
                        media_type="application/json")  # fmt: skip

    @r.get("/v1/storylines", response_model=list[Storyline])
    def list_storylines(ticker: str | None = None) -> list[Storyline]:
        items = svc.storyline_store.all()
        return [s for s in items if ticker is None or s.ticker == ticker.upper()]

    @r.get("/v1/storylines/{storyline_id}", response_model=Storyline)
    def get_storyline(storyline_id: str) -> Storyline:
        storyline = svc.storyline_store.get(storyline_id)
        if storyline is None:
            raise HTTPException(404, "unknown storyline")
        return storyline

    @r.get("/v1/storylines/{storyline_id}/assessment", response_model=Assessment)
    def assess_storyline(storyline_id: str) -> Assessment:
        """Evidence check of every update (the latest stored one, else assessed now)."""
        storyline = get_storyline(storyline_id)
        return svc.validation.latest(storyline_id) or svc.validation.assess(storyline)

    @r.get("/v1/storylines/{storyline_id}/prices", response_model=PricePath | None)
    def storyline_prices(storyline_id: str) -> PricePath | None:
        return price_path(svc, get_storyline(storyline_id))

    @r.get("/v1/sources", response_model=list[SourceTrust])
    def list_sources() -> list[SourceTrust]:
        enabled = {s.source_id: s.enabled for s in svc.sources.listed()}
        return [SourceTrust(source=s, reliability=svc.reliability.score_source(s.source_id),
                            enabled=enabled.get(s.source_id, True))
                for s in svc.reliability.sources()]  # fmt: skip

    @r.get("/v1/sources/{source_id}/reliability", response_model=ReliabilityScore)
    def source_reliability(source_id: str, topic: str = "all") -> ReliabilityScore:
        if source_id not in {s.source_id for s in svc.reliability.sources()}:
            raise HTTPException(404, "unknown source")
        return svc.reliability.score_source(source_id, topic)

    @r.get("/v1/coverage", response_model=list[OutletCoverage])
    def coverage() -> list[OutletCoverage]:
        """Each source's volume and use (which to keep, add or drop; docs/07)."""
        return list(snapshot.latest(svc).outlets)

    @r.get("/v1/articles", response_model=list[Article])
    def recent_articles(limit: int = Query(50, ge=1, le=200)) -> list[Article]:
        return list(svc.articles.recent(limit))

    @r.get("/v1/calibration", response_model=Calibration)
    def calibration() -> Calibration:
        """Across events: does each update move each measure as expected? Do windows fit?"""
        reactions, windows = svc.validation.calibrate(svc.storyline_store.all())
        return Calibration(reactions=tuple(reactions), windows=tuple(windows))

    @r.get("/v1/evaluation", response_model=Evaluation)
    def reading_accuracy() -> Evaluation:
        """Reading quality on the hand-labelled set, computed once per server start (it only
        changes with a deploy, and with an AI preset each run costs money)."""
        if "evaluation" not in api.cache:
            api.cache["evaluation"] = evaluation(svc)
        result: Evaluation = api.cache["evaluation"]
        return result

    return r
