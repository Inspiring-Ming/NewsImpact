"""Caches any MarketData in SQLite, so repeated validation rounds cost no API calls.

Each ticker's bars are stored once, as one range that only ever grows: a
request outside it fetches the union, so an old event never shrinks the range
a recent event needs. The stored end is the last day known at the fetch (never a
future day), so a range reaching into the future is fetched again once a day while
its days pass, and never again once they are all known.

When the vendor says its call allowance is used up (`limit_reached`), no more calls are
made until the next UTC day: one refusal must not turn into hundreds (every page asks for
several ranges per company). Meanwhile stored bars are served, even if a day old.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta

from newsimpact.market.models import Bar
from newsimpact.market.ports import MarketData
from newsimpact.shared.sqlite import Database


class CachedMarketData:
    def __init__(
        self,
        inner: MarketData,
        db: Database,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._inner = inner
        self._c = db.collection(f"bars:{inner.version}")
        self._now = now
        self.version = inner.version
        self._paused_until: datetime | None = None  # the vendor's allowance is used up

    def daily_bars(self, ticker: str, start: date, end: date) -> Sequence[Bar]:
        doc = self._c.get(ticker)
        lo, hi = start, end
        if doc:
            cached = json.loads(doc)
            c_lo, c_hi = date.fromisoformat(cached["start"]), date.fromisoformat(cached["end"])
            # Served from cache when it covers every day that can have a close by now (up to
            # yesterday): a range reaching into the future is asked again once per new day.
            needed_end = min(end, (self._now() - timedelta(days=1)).date())
            if c_lo <= start and needed_end <= c_hi:
                bars = [Bar.model_validate(b) for b in cached["bars"]]
                return [b for b in bars if start <= b.day <= end]
            lo, hi = min(start, c_lo), max(end, c_hi)
        if self._paused_until and self._now() < self._paused_until:
            return self._stale(doc, ticker, start, end)
        try:
            bars = list(self._inner.daily_bars(ticker, lo, hi))
        except ValueError as exc:
            if not getattr(exc, "limit_reached", False):
                raise
            tomorrow = (self._now() + timedelta(days=1)).date()
            self._paused_until = datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=UTC)
            return self._stale(doc, ticker, start, end)
        # The range is known only up to the day before the fetch (today's close may not be
        # out yet): storing the requested end would serve a future range from cache forever.
        known = min(hi, (self._now() - timedelta(days=1)).date())
        self._c.put(ticker, json.dumps({
            "start": lo.isoformat(), "end": known.isoformat(),
            "fetched_at": self._now().isoformat(),
            "bars": [b.model_dump(mode="json") for b in bars],
        }))  # fmt: skip
        return [b for b in bars if start <= b.day <= end]

    @staticmethod
    def _stale(doc: str | None, ticker: str, start: date, end: date) -> Sequence[Bar]:
        """Stored bars while the vendor cannot be asked; none stored: unavailable."""
        if not doc:
            raise ValueError(f"{ticker}: price vendor paused (call allowance used up)")
        bars = [Bar.model_validate(b) for b in json.loads(doc)["bars"]]
        return [b for b in bars if start <= b.day <= end]
