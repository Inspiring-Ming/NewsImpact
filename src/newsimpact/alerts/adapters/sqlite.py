"""SQLite AlertState: starred companies, last snapshot, sent and waiting alerts survive
restarts.

Per-person rows are keyed "<user_id>|<ticker or alert key>" and tagged with the
user, so one person's list is one indexed lookup. (The starred list is stored under its
first name, "followed", so existing data keeps working.)
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence

from pydantic import TypeAdapter

from newsimpact.alerts.models import Alert, EventSnapshot
from newsimpact.shared.sqlite import Database

ALERTS = TypeAdapter(list[Alert])


class SqliteAlertState:
    def __init__(self, db: Database) -> None:
        self._starred = db.collection("followed")
        self._snapshot = db.collection("alert_snapshot")
        self._sent = db.collection("alerts_sent")
        self._pending = db.collection("alerts_pending")

    def starred(self, user_id: str) -> set[str]:
        return {json.loads(d)["ticker"] for d in self._starred.find(user_id)}

    def set_starred(self, user_id: str, ticker: str, starred: bool) -> None:
        key = f"{user_id}|{ticker}"
        if starred:
            self._starred.put(key, json.dumps({"user_id": user_id, "ticker": ticker}),
                              tag=user_id)  # fmt: skip
        else:
            self._starred.delete(key)

    def starred_by(self) -> Mapping[str, set[str]]:
        out: dict[str, set[str]] = defaultdict(set)
        for doc in self._starred.find():
            row = json.loads(doc)
            out[row["user_id"]].add(row["ticker"])
        return out

    def snapshot(self) -> Mapping[str, EventSnapshot] | None:
        doc = self._snapshot.get("last")
        if doc is None:
            return None
        return {e["event_id"]: EventSnapshot.model_validate(e) for e in json.loads(doc)}

    def last_starred(self) -> Mapping[str, set[str]] | None:
        doc = self._snapshot.get("starred")
        return None if doc is None else {u: set(t) for u, t in json.loads(doc).items()}

    def save_snapshot(self, events: Sequence[EventSnapshot],
                      starred_by: Mapping[str, set[str]]) -> None:  # fmt: skip
        self._snapshot.put("last", json.dumps([e.model_dump(mode="json") for e in events]))
        self._snapshot.put("starred", json.dumps({u: sorted(t) for u, t in starred_by.items()}))

    def was_sent(self, user_id: str, key: str) -> bool:
        return self._sent.get(f"{user_id}|{key}") is not None

    def mark_sent(self, user_id: str, key: str) -> None:
        self._sent.put(f"{user_id}|{key}", "{}", tag=user_id)

    def pending(self, user_id: str) -> list[Alert]:
        doc = self._pending.get(user_id)
        return ALERTS.validate_json(doc) if doc else []

    def set_pending(self, user_id: str, alerts: Sequence[Alert]) -> None:
        if alerts:
            self._pending.put(user_id, ALERTS.dump_json(list(alerts)).decode(), tag=user_id)
        else:
            self._pending.delete(user_id)
