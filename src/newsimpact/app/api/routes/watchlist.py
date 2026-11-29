"""The Watchlist page (web/src/features/watchlist), in one answer (app/views/watchlist.py)."""

from __future__ import annotations

from fastapi import APIRouter, Response
from pydantic import TypeAdapter

from newsimpact.app.api.context import ApiContext
from newsimpact.app.views import snapshot
from newsimpact.app.views.companies import CompanyCard
from newsimpact.app.views.watchlist import WatchlistPage, news_today

CARDS = TypeAdapter(tuple[CompanyCard, ...])


def router(api: ApiContext) -> APIRouter:
    r = APIRouter()
    svc = api.svc

    @r.get("/v1/watchlist", response_model=WatchlistPage)
    def watchlist() -> Response:
        """Every followed company with its events, and the news of the last 24 hours. The
        companies' JSON (~0.5 MB) is made once per snapshot and reused until the next round."""
        snap = snapshot.latest(svc)
        cached = api.cache.get("companies_json")
        if cached is None or cached[0] != snap.computed_at:
            cached = (snap.computed_at, CARDS.dump_json(snap.companies))
            api.cache["companies_json"] = cached
        news = news_today(svc).model_dump_json().encode()
        return Response(b'{"news":' + news + b',"companies":' + cached[1] + b"}",
                        media_type="application/json")  # fmt: skip

    return r
