"""SQLite AssessmentStore: the latest assessment per event, plus its recent history (how the
evidence matured)."""

from __future__ import annotations

from collections.abc import Sequence

from newsimpact.shared.sqlite import Database
from newsimpact.validation.models import Assessment

# History per event: an event's check changes as its prices mature and sources report
# (about 8 times for a typical event); the last 10 show how it got there. Older ones are
# not read by anything, and keeping all of them grows the file with every round.
HISTORY_KEPT = 10


class SqliteAssessmentStore:
    def __init__(self, db: Database) -> None:
        self._c = db.collection("assessments")
        self._latest = db.collection("assessments_latest")
        if self._latest.count() == 0 and self._c.count() > 0:  # stored by an older release
            for a in self._latest_from_history():
                self._put_latest(a)
                self._trim(a.storyline_id)

    def add(self, assessment: Assessment) -> None:
        self._c.put(_key(assessment), assessment.model_dump_json(), tag=assessment.storyline_id,
                    at=assessment.as_of.isoformat())  # fmt: skip
        self._put_latest(assessment)
        self._trim(assessment.storyline_id)

    def _trim(self, storyline_id: str) -> None:
        for doc in self._c.find(storyline_id, newest_first=True)[HISTORY_KEPT:]:
            self._c.delete(_key(Assessment.model_validate_json(doc)))

    def latest(self, storyline_id: str) -> Assessment | None:
        doc = self._latest.get(storyline_id)
        return Assessment.model_validate_json(doc) if doc else None

    def latest_all(self) -> Sequence[Assessment]:
        """One row per event (not every assessment ever made): read every round."""
        return [Assessment.model_validate_json(d) for d in self._latest.find()]

    def _put_latest(self, a: Assessment) -> None:
        self._latest.put(a.storyline_id, a.model_dump_json(), at=a.as_of.isoformat())

    def _latest_from_history(self) -> list[Assessment]:
        latest: dict[str, Assessment] = {}
        for doc in self._c.find(newest_first=True):
            a = Assessment.model_validate_json(doc)
            latest.setdefault(a.storyline_id, a)
        return list(latest.values())


def _key(a: Assessment) -> str:
    return f"{a.storyline_id}|{a.as_of.isoformat()}"
