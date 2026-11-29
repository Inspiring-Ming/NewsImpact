"""Where the app layer keeps its own state: who is followed, the published snapshot, and
the AI briefs. In memory (demo, tests) or SQLite (the server), behind the protocols in
following.py, views/snapshot.py and views/briefs.py - the same split as a module's ports
and adapters, so a Postgres version is one more class here and one line in
wiring/plugins.py STORES."""

from __future__ import annotations

from pydantic import ValidationError

from newsimpact.app.following import Following
from newsimpact.app.views.briefs import Brief
from newsimpact.app.views.snapshot import Snapshot
from newsimpact.shared.sqlite import Database


class InMemoryFollowing:
    def __init__(self) -> None:
        self._f: Following | None = None

    def get(self) -> Following | None:
        return self._f

    def put(self, following: Following) -> None:
        self._f = following


class SqliteFollowing:
    """One row: the latest decision (each round replaces it)."""

    def __init__(self, db: Database) -> None:
        self._c = db.collection("following")

    def get(self) -> Following | None:
        doc = self._c.get("latest")
        try:
            return Following.model_validate_json(doc) if doc else None
        except ValidationError:  # stored by an older release: decided again next round
            return None

    def put(self, following: Following) -> None:
        self._c.put("latest", following.model_dump_json())


class InMemorySnapshots:
    def __init__(self) -> None:
        self._snap: Snapshot | None = None

    def get(self) -> Snapshot | None:
        return self._snap

    def put(self, snapshot: Snapshot) -> None:
        self._snap = snapshot


class SqliteSnapshots:
    """One row: the latest snapshot (older ones are not needed - each round replaces it).
    The parsed snapshot is kept in memory until the row changes (its computed time), so
    page requests do not re-read and re-check ~0.5 MB each time."""

    def __init__(self, db: Database) -> None:
        self._c = db.collection("snapshot")
        self._cached: tuple[str, Snapshot] | None = None

    def get(self) -> Snapshot | None:
        stamp = self._c.at("latest")
        if stamp is None:
            return None
        if self._cached and self._cached[0] == stamp:
            return self._cached[1]
        doc = self._c.get("latest")
        try:
            snap = Snapshot.model_validate_json(doc) if doc else None
        except ValidationError:  # stored by an older release: rebuilt by latest()
            return None
        self._cached = (stamp, snap) if snap else None
        return snap

    def put(self, snapshot: Snapshot) -> None:
        self._c.put("latest", snapshot.model_dump_json(), at=snapshot.computed_at.isoformat())


class InMemoryBriefs:
    def __init__(self) -> None:
        self._d: dict[str, Brief] = {}

    def get(self, event_id: str) -> Brief | None:
        return self._d.get(event_id)

    def put(self, event_id: str, brief: Brief) -> None:
        self._d[event_id] = brief


class SqliteBriefs:
    def __init__(self, db: Database) -> None:
        self._c = db.collection("briefs")

    def get(self, event_id: str) -> Brief | None:
        doc = self._c.get(event_id)
        return Brief.model_validate_json(doc) if doc else None

    def put(self, event_id: str, brief: Brief) -> None:
        self._c.put(event_id, brief.model_dump_json())
