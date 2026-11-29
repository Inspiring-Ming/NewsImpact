"""In-memory AlertState (tests, demo)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence

from newsimpact.alerts.models import Alert, EventSnapshot


class InMemoryAlertState:
    def __init__(self) -> None:
        self._starred: dict[str, set[str]] = defaultdict(set)
        self._snapshot: dict[str, EventSnapshot] | None = None
        self._last_starred: dict[str, set[str]] | None = None
        self._sent: set[tuple[str, str]] = set()
        self._pending: dict[str, list[Alert]] = {}

    def starred(self, user_id: str) -> set[str]:
        return set(self._starred.get(user_id, set()))

    def set_starred(self, user_id: str, ticker: str, starred: bool) -> None:
        (self._starred[user_id].add if starred else self._starred[user_id].discard)(ticker)

    def starred_by(self) -> Mapping[str, set[str]]:
        return {u: set(t) for u, t in self._starred.items() if t}

    def snapshot(self) -> Mapping[str, EventSnapshot] | None:
        return self._snapshot

    def last_starred(self) -> Mapping[str, set[str]] | None:
        return self._last_starred

    def save_snapshot(self, events: Sequence[EventSnapshot],
                      starred_by: Mapping[str, set[str]]) -> None:  # fmt: skip
        self._snapshot = {e.event_id: e for e in events}
        self._last_starred = {u: set(t) for u, t in starred_by.items()}

    def was_sent(self, user_id: str, key: str) -> bool:
        return (user_id, key) in self._sent

    def mark_sent(self, user_id: str, key: str) -> None:
        self._sent.add((user_id, key))

    def pending(self, user_id: str) -> list[Alert]:
        return list(self._pending.get(user_id, []))

    def set_pending(self, user_id: str, alerts: Sequence[Alert]) -> None:
        self._pending[user_id] = list(alerts)
