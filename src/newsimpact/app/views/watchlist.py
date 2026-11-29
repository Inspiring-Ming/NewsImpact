"""The Watchlist page: every followed company with its events (from the snapshot), and how
much news came in over the last 24 hours (the "News in 24 hours" key number)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from pydantic import Field

from newsimpact.app.views.companies import CompanyCard, source_names
from newsimpact.shared.events import Model

if TYPE_CHECKING:  # type hints only: the wiring imports app/stores.py, which imports the views
    from newsimpact.app.wiring import Services


class NewsToday(Model):
    sources_enabled: int
    articles_24h: int = Field(description="articles published in the last 24 hours")
    by_source: dict[str, int] = Field(description="source name -> those articles")
    source_order: tuple[str, ...] = Field(description="enabled sources in list order (colours)")


class WatchlistPage(Model):
    """Everything the Watchlist page shows, in one answer."""

    news: NewsToday
    companies: tuple[CompanyCard, ...]


def news_today(svc: Services) -> NewsToday:
    names = source_names(svc)
    last_day = svc.articles.since(datetime.now(UTC) - timedelta(days=1))
    enabled = [s for s in svc.sources.listed() if s.enabled]
    return NewsToday(
        sources_enabled=len(enabled), articles_24h=len(last_day),
        by_source=dict(Counter(names.get(a.source_id, a.source_id) for a in last_day)),
        source_order=tuple(s.name.split(" - ")[0] for s in enabled),
    )  # fmt: skip
