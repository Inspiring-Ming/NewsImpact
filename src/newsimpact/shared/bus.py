"""Event bus: how modules talk without importing each other.

`EventBus` is the interface; `InMemoryEventBus` runs everything in one
process. Cloud versions (SNS/SQS, EventBridge) implement the same interface
and are selected by NI_EVENT_BUS (app/wiring/plugins.py EVENT_BUSES).

A message a handler failed on is a dead letter: kept (in SQLite on the server, so a
restart does not lose it) and delivered again to that handler only by `replay`.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Protocol

from newsimpact.shared.events import EventEnvelope, Model

log = logging.getLogger(__name__)

EventHandler = Callable[[EventEnvelope], None]


class DeadLetter(Model):
    event: EventEnvelope
    handler: str  # the handler's qualified name, e.g. "StorylinesService.on_claims_scored"
    error: str
    attempts: int = 1

    @property
    def key(self) -> str:
        return f"{self.event.id}|{self.handler}"


class DeadLetterStore(Protocol):
    def put(self, letter: DeadLetter) -> None: ...
    def all(self) -> list[DeadLetter]: ...
    def remove(self, letter: DeadLetter) -> None: ...


class EventBus(Protocol):
    def publish(self, event: EventEnvelope) -> None: ...
    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...
    @property
    def dead_letters(self) -> list[DeadLetter]: ...
    def replay(self, max_attempts: int | None = None) -> tuple[int, int]:
        """Deliver dead letters again; (delivered, still failing)."""
        ...


class InMemoryDeadLetters:
    """Dead letters in memory, the latest `keep` (tests, demo)."""

    def __init__(self, keep: int = 1000) -> None:
        self._keep = keep
        self._letters: dict[str, DeadLetter] = {}

    def put(self, letter: DeadLetter) -> None:
        self._letters.pop(letter.key, None)
        self._letters[letter.key] = letter
        while len(self._letters) > self._keep:
            del self._letters[next(iter(self._letters))]

    def all(self) -> list[DeadLetter]:
        return list(self._letters.values())

    def remove(self, letter: DeadLetter) -> None:
        self._letters.pop(letter.key, None)


def _name(handler: EventHandler) -> str:
    return getattr(handler, "__qualname__", repr(handler))


class InMemoryEventBus:
    """Synchronous pub/sub. A failing handler never breaks other handlers; the message
    becomes a dead letter, mirroring an SQS dead-letter queue.

    `published` keeps only the latest `keep` events (for tests and inspection): the server
    publishes thousands a day, each carrying articles and claims, so keeping all of them
    would grow memory without limit."""

    def __init__(self, keep: int = 1000, dead_letters: DeadLetterStore | None = None) -> None:
        self._subs: dict[str, list[EventHandler]] = defaultdict(list)
        self._keep = keep
        self._letters = dead_letters or InMemoryDeadLetters(keep)
        self.published: list[EventEnvelope] = []

    @property
    def dead_letters(self) -> list[DeadLetter]:
        return self._letters.all()

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._subs[event_type].append(handler)

    def publish(self, event: EventEnvelope) -> None:
        self.published.append(event)
        if len(self.published) > 2 * self._keep:  # trimmed in chunks, not on every event
            del self.published[: -self._keep]
        for handler in self._subs.get(event.type, []):
            self._deliver(event, handler)

    def replay(self, max_attempts: int | None = None) -> tuple[int, int]:
        """Each dead letter goes again to the handler that failed on it (not to the others,
        which already have it). `max_attempts` skips letters that failed that often."""
        delivered = failing = 0
        for letter in self._letters.all():
            if max_attempts is not None and letter.attempts >= max_attempts:
                failing += 1
                continue
            handler = next((h for h in self._subs.get(letter.event.type, [])
                            if _name(h) == letter.handler), None)  # fmt: skip
            self._letters.remove(letter)
            if handler is None:
                log.warning("dead letter dropped: its handler is gone",
                            extra={"handler": letter.handler})  # fmt: skip
                continue
            if self._deliver(letter.event, handler, letter.attempts):
                delivered += 1
            else:
                failing += 1
        return delivered, failing

    def _deliver(self, event: EventEnvelope, handler: EventHandler, attempts: int = 0) -> bool:
        try:
            handler(event)
            return True
        except Exception as exc:
            log.exception("handler failed", extra={"event_type": event.type,
                                                   "event_id": event.id})  # fmt: skip
            self._letters.put(DeadLetter(event=event, handler=_name(handler), error=repr(exc),
                                         attempts=attempts + 1))  # fmt: skip
            return False
