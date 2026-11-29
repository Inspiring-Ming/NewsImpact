"""The Event page: one event of one company, with everything the page shows in one answer:
the event card (from the snapshot), its updates, the reaction check, and the price path."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from newsimpact.app.views import snapshot
from newsimpact.app.views.companies import CompanyCard
from newsimpact.market.models import PricePath
from newsimpact.shared.events import Model
from newsimpact.storylines.models import Storyline
from newsimpact.validation.models import Assessment

if TYPE_CHECKING:  # type hints only: the wiring imports the views' stores
    from newsimpact.app.wiring import Services


class EventPage(Model):
    company: CompanyCard  # with only this event in `events`
    storyline: Storyline  # the event's updates and their reports (the engine's name)
    assessment: Assessment  # the reaction check of every update ("Expected vs actual")
    prices: PricePath | None  # stock vs its index around the event; None without prices


def event_page(svc: Services, event_id: str) -> EventPage | None:
    company = snapshot.event_summary(svc, event_id)
    storyline = svc.storyline_store.get(event_id)
    if company is None or storyline is None:
        return None
    assessment = svc.validation.latest(event_id) or svc.validation.assess(storyline)
    return EventPage(company=company, storyline=storyline, assessment=assessment,
                     prices=price_path(svc, storyline))  # fmt: skip


def price_path(svc: Services, storyline: Storyline) -> PricePath | None:
    """Stock vs its index from a month before the event to a few weeks after (rebased to 100)."""
    if svc.market is None:
        return None
    first = min(e.published_at for e in storyline.events).date()
    last = max(e.published_at for e in storyline.events).date()
    try:
        return svc.market.price_path(storyline.ticker, first - timedelta(days=30),
                                     last + timedelta(days=20))  # fmt: skip
    except ValueError:
        return None
