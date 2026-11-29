"""Guidance (views/guidance.py): priority rules, check wording (never advice), trading days,
and how a case's record is judged against chance."""

from datetime import UTC, date, datetime, timedelta

from newsimpact.app.views.guidance import checks, close_after, group_record, met, priority
from newsimpact.shared.guardrails import ADVICE
from newsimpact.storylines.models import Expectation

NOW = datetime(2026, 11, 16, 12, tzinfo=UTC)


def test_priority_levels() -> None:
    old, fresh = NOW - timedelta(days=3), NOW - timedelta(hours=2)
    assert priority(confirmed=True, unusual=True, last_update=old, now=NOW)[0] == "act"
    assert priority(confirmed=True, unusual=False, last_update=fresh, now=NOW)[0] == "act"
    assert priority(confirmed=True, unusual=False, last_update=old, now=NOW)[0] == "check"
    assert priority(confirmed=False, unusual=True, last_update=old, now=NOW)[0] == "check"
    assert priority(confirmed=False, unusual=False, last_update=fresh, now=NOW)[0] == "background"


def test_close_after_skips_weekends() -> None:
    assert close_after(date(2026, 11, 13), 1) == date(2026, 11, 16)  # Fri -> Mon
    assert close_after(date(2026, 11, 14), 1) == date(2026, 11, 17)  # Sat counts from Mon


def test_checks_never_give_advice() -> None:
    items = checks(
        url="https://x.test",
        confirmed=False,
        unusual=True,
        final_on=date(2026, 11, 17),
        sector="Information Technology",
        next_update="New leader named",
        window_days=60,
    )
    assert items[0].url == "https://x.test"
    assert not any(ADVICE.search(c.text) for c in items)


def test_moved_as_expected_is_judged_against_chance() -> None:
    assert met("up", 0.001, False) and not met("down", 0.001, False)
    assert met("uncertain", -0.04, True) and not met("uncertain", -0.04, False)
    assert met("flat", 0.01, False) and not met("flat", 0.08, True)
    buyer = Expectation(when="buyer", label="company is the buyer", expected="flat",
                        finding="Buyers move little.", source="A (2001), J")  # fmt: skip
    few = group_record(buyer, [(0.01, False)] * 5, min_events=20, z_needed=1.96)
    assert few.verdict == "too_few" and few.met == 5 and few.chance == 0.95
    up = buyer.model_copy(update={"expected": "up"})
    rises = group_record(up, [(0.02, False)] * 18 + [(-0.01, False)] * 2, min_events=20,
                         z_needed=1.96)  # fmt: skip
    coin = group_record(up, [(0.02, False), (-0.02, False)] * 10, min_events=20, z_needed=1.96)
    assert rises.verdict == "supports" and coin.verdict == "no_pattern"
    falls = group_record(up, [(-0.02, False)] * 20, min_events=20, z_needed=1.96)
    assert falls.verdict == "against" and falls.average == -0.02
