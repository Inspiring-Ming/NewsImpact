"""Compare each round's events with the last and tell each person what changed for the
companies they starred."""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence

from newsimpact.alerts.logic import changes
from newsimpact.alerts.models import Alert, EventSnapshot
from newsimpact.alerts.ports import AlertState, Channels

log = logging.getLogger(__name__)
# Alerts kept for a channel that is down: one day of a busy watchlist. Beyond that the
# oldest are dropped, so a channel back after a long outage is not flooded with stale news.
MAX_WAITING = 50


class AlertsService:
    def __init__(self, state: AlertState, channels: Channels, site_url: str) -> None:
        """No channels for a user = their alerts are worked out and remembered, not sent."""
        self._state = state
        self._channels = channels
        self._site = site_url.rstrip("/")

    def channel(self, user_id: str) -> str:
        return "on" if self._channels.for_user(user_id) else "off"

    def starred(self, user_id: str) -> set[str]:
        return self._state.starred(user_id)

    def star(self, user_id: str, ticker: str, starred: bool = True) -> None:
        self._state.set_starred(user_id, ticker, starred)

    def starred_by(self) -> Mapping[str, set[str]]:
        """user_id -> starred tickers (starred companies are always followed)."""
        return self._state.starred_by()

    def check(self, events: Sequence[EventSnapshot]) -> list[Alert]:
        """Send each person the alerts for what changed since the last round, plus any that
        could not be delivered before."""
        previous, before = self._state.snapshot(), self._state.last_starred()
        starred_by = self._state.starred_by()
        self._state.save_snapshot(events, starred_by)
        if previous is None:  # first round: baseline only
            return []
        sent: list[Alert] = []
        for user_id, tickers in starred_by.items():
            # A company starred since the last round may not have been followed then, so all
            # its current events would look new: they become its baseline, not alerts.
            just_starred = tickers - before.get(user_id, set()) if before is not None else set()
            fresh = changes(previous, events, tickers)
            for alert in fresh:
                if alert.ticker in just_starred:
                    self._state.mark_sent(user_id, alert.key)
            queue = {a.key: a for a in self._state.pending(user_id)}
            queue.update({a.key: a for a in fresh if a.ticker not in just_starred})
            waiting = []
            for alert in queue.values():
                if self._state.was_sent(user_id, alert.key):
                    continue
                if self._deliver(user_id, alert):
                    self._state.mark_sent(user_id, alert.key)
                    sent.append(alert)
                else:
                    waiting.append(alert)
            self._state.set_pending(user_id, waiting[-MAX_WAITING:])
        return sent

    def _deliver(self, user_id: str, alert: Alert) -> bool:
        """True when at least one channel took it, or the person has no channel (then it is
        only remembered). False: every channel failed, so it waits for the next round."""
        notifiers = self._channels.for_user(user_id)
        delivered = 0
        for notifier in notifiers:
            try:
                notifier.send(alert, self.link(alert.event_id))
                delivered += 1
            except Exception:
                log.exception("alert not sent", extra={"kind": alert.kind})
        return delivered > 0 or not notifiers

    def link(self, event_id: str) -> str:
        return f"{self._site}/#/event/{event_id}"

    def test(self, user_id: str) -> None:
        """Send one test message to the user's channels, to check they work."""
        notifiers = self._channels.for_user(user_id)
        if not notifiers:
            raise RuntimeError("no alert channel configured")
        alert = Alert(key="test", kind="new_event", ticker="TEST", event_id="", article_url="",
                      title="NewsImpact alerts are on",
                      text="You will get a message here when something changes for a company "
                           "you starred.")  # fmt: skip
        for notifier in notifiers:
            notifier.send(alert, self._site)
