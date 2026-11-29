"""The How it works page (web/src/features/how-it-works), in one answer
(app/views/how_it_works.py)."""

from __future__ import annotations

from fastapi import APIRouter

from newsimpact.app.api.context import ApiContext
from newsimpact.app.views import snapshot
from newsimpact.app.views.how_it_works import HowItWorksPage, how_it_works


def router(api: ApiContext) -> APIRouter:
    r = APIRouter()

    @r.get("/v1/how-it-works", response_model=HowItWorksPage)
    def page() -> HowItWorksPage:
        """Settings with reasons, sources' trust, each event type's steps and record."""
        return how_it_works(api.svc, snapshot.latest(api.svc))

    return r
