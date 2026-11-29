"""Event bus: how modules talk without importing each other.

`EventBus` is the interface; `InMemoryEventBus` runs everything in one
process. Cloud versions (SNS/SQS, EventBridge) implement the same interface
and are selected by NI_EVENT_BUS (app/wiring/plugins.py EVENT_BUSES).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Protocol

from newsimpact.shared.events import EventEnvelope

log = logging.getLogger(__name__)

EventHandler = Callable[[EventEnvelope], None]


class EventBus(Protocol):
    def publish(self, event: EventEnvelope) -> None: ...
    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...


class InMemoryEventBus:
    """Synchronous pub/sub. A failing handler never breaks other handlers;
    the event goes to `dead_letters`, mirroring an SQS dead-letter queue.

    `published` and `dead_letters` keep only the latest `keep` events (for tests and
    inspection): the server publishes thousands of events a day, each carrying articles
    and claims, so keeping all of them would grow memory without limit."""

    def __init__(self, keep: int = 1000) -> None:
        self._subs: dict[str, list[EventHandler]] = defaultdict(list)
        self._keep = keep
        self.published: list[EventEnvelope] = []
        self.dead_letters: list[tuple[EventEnvelope, str]] = []

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._subs[event_type].append(handler)

    def publish(self, event: EventEnvelope) -> None:
        self.published.append(event)
        if len(self.published) > 2 * self._keep:  # trimmed in chunks, not on every event
            del self.published[: -self._keep]
        for handler in self._subs.get(event.type, []):
            try:
                handler(event)
            except Exception as exc:
                log.exception(
                    "handler failed", extra={"event_type": event.type, "event_id": event.id}
                )
                self.dead_letters.append((event, repr(exc)))
                del self.dead_letters[: -self._keep]
