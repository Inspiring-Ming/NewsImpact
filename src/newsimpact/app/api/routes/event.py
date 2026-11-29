"""The Event page (web/src/features/event), in one answer (app/views/event.py)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from newsimpact.app.api.context import ApiContext
from newsimpact.app.views.event import EventPage, event_page


def router(api: ApiContext) -> APIRouter:
    r = APIRouter()

    @r.get("/v1/events/{event_id}", response_model=EventPage)
    def event(event_id: str) -> EventPage:
        page = event_page(api.svc, event_id)
        if page is None:
            raise HTTPException(404, "unknown event")
        return page

    return r
