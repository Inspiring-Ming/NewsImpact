"""The SQLite assessment store: the latest per event, a short history, old files upgraded."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from newsimpact.shared.sqlite import Database
from newsimpact.validation.adapters.sqlite import HISTORY_KEPT, SqliteAssessmentStore
from newsimpact.validation.models import Assessment, Provenance

T = datetime(2026, 11, 2, tzinfo=UTC)


def _assessment(storyline_id: str, hours: int = 0) -> Assessment:
    return Assessment(storyline_id=storyline_id, ticker="X", theme="leadership_crisis",
                      status="developing", stages=(), market_support=None, confidence="low",
                      conclusion="", suggestions=(), as_of=T + timedelta(hours=hours),
                      model_version="t",
                      provenance=Provenance(components={}, reference_data={}))  # fmt: skip


def test_the_latest_per_event_is_kept_with_a_short_history(tmp_path: Path) -> None:
    db = Database(tmp_path / "a.db")
    store = SqliteAssessmentStore(db)
    for hour in range(HISTORY_KEPT + 3):
        store.add(_assessment("s1", hour))
    store.add(_assessment("s2"))
    latest = store.latest("s1")
    assert latest and latest.as_of == T + timedelta(hours=HISTORY_KEPT + 2)
    assert {a.storyline_id for a in store.latest_all()} == {"s1", "s2"}
    assert db.collection("assessments").count() == HISTORY_KEPT + 1  # s1's last 10, and s2


def test_a_file_from_an_older_release_gets_its_latest_table(tmp_path: Path) -> None:
    db = Database(tmp_path / "a.db")
    old = _assessment("s1")
    db.collection("assessments").put(f"s1|{old.as_of.isoformat()}", old.model_dump_json(),
                                     tag="s1", at=old.as_of.isoformat())  # fmt: skip
    assert SqliteAssessmentStore(db).latest("s1") == old
