"""What the alerts module needs: where to send alerts, and somewhere to remember."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from newsimpact.alerts.models import Alert, EventSnapshot


class Notifier(Protocol):
    def send(self, alert: Alert, event_link: str) -> None: ...


class Channels(Protocol):
    """Where each person's alerts go (their Discord, their email...)."""

    def for_user(self, user_id: str) -> Sequence[Notifier]: ...


class AlertState(Protocol):
    """Per person: starred companies, alerts sent and alerts waiting to be sent.
    Shared: the last round's events and who had starred what then."""

    def starred(self, user_id: str) -> set[str]: ...
    def set_starred(self, user_id: str, ticker: str, starred: bool) -> None: ...
    def starred_by(self) -> Mapping[str, set[str]]:
        """user_id -> starred tickers, for everyone who starred something."""
        ...

    def snapshot(self) -> Mapping[str, EventSnapshot] | None: ...
    def last_starred(self) -> Mapping[str, set[str]] | None:
        """starred_by() as it was at the last snapshot (None: not recorded yet)."""
        ...

    def save_snapshot(self, events: Sequence[EventSnapshot],
                      starred_by: Mapping[str, set[str]]) -> None: ...  # fmt: skip
    def was_sent(self, user_id: str, key: str) -> bool: ...
    def mark_sent(self, user_id: str, key: str) -> None: ...
    def pending(self, user_id: str) -> list[Alert]: ...
    def set_pending(self, user_id: str, alerts: Sequence[Alert]) -> None: ...
