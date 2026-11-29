"""The Event page: one event of one company, with everything the page shows in one answer:
the event card (from the snapshot), its updates, the reaction check, and the price path."""

from __future__ import annotations

from typing import TYPE_CHECKING

from newsimpact.app.views import snapshot
from newsimpact.app.views.companies import CompanyCard, price_path
from newsimpact.market.models import PricePath
from newsimpact.shared.events import Model
from newsimpact.storylines.models import Storyline
from newsimpact.validation.models import Assessment

if TYPE_CHECKING:  # type hints only: the wiring imports app/stores.py, which imports the views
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
