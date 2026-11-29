from pathlib import Path

from newsimpact.shared.bus import InMemoryEventBus
from newsimpact.shared.events import EventEnvelope
from newsimpact.shared.sqlite import Database, SqliteDeadLetters


def test_failing_handler_is_isolated_and_dead_lettered() -> None:
    bus = InMemoryEventBus()
    received: list[str] = []

    def boom(_: EventEnvelope) -> None:
        raise RuntimeError("boom")

    bus.subscribe("t", boom)
    bus.subscribe("t", lambda e: received.append(e.id))
    bus.publish(EventEnvelope(source="/x", type="t", data={}))

    assert len(received) == 1
    assert len(bus.dead_letters) == 1


def test_the_bus_keeps_only_recent_events_in_memory() -> None:
    bus = InMemoryEventBus(keep=10)
    for i in range(55):
        bus.publish(EventEnvelope(id=str(i), source="/t", type="t", data={}))
    assert 10 <= len(bus.published) <= 20 and bus.published[-1].id == "54"


class Flaky:
    def __init__(self) -> None:
        self.down = True
        self.got: list[str] = []

    def handle(self, e: EventEnvelope) -> None:
        if self.down:
            raise RuntimeError("timeout")
        self.got.append(e.id)


def test_a_failed_message_survives_a_restart_and_is_replayed_to_its_handler_only(
    tmp_path: Path,
) -> None:
    db = Database(tmp_path / "bus.db")
    flaky, other = Flaky(), Flaky()
    other.down = False
    bus = InMemoryEventBus(dead_letters=SqliteDeadLetters(db))
    bus.subscribe("t", flaky.handle)
    bus.subscribe("t", other.handle)
    bus.publish(EventEnvelope(id="m1", source="/t", type="t", data={}))
    assert bus.replay() == (0, 1) and bus.dead_letters[0].attempts == 2

    restarted = InMemoryEventBus(dead_letters=SqliteDeadLetters(db))  # same file
    restarted.subscribe("t", flaky.handle)
    restarted.subscribe("t", other.handle)
    assert restarted.replay(max_attempts=2) == (0, 1)  # failed twice: waits for an admin
    flaky.down = False
    assert restarted.replay() == (1, 0)
    assert flaky.got == ["m1"] and other.got == ["m1"]  # the other handler got it once
    assert restarted.dead_letters == []
