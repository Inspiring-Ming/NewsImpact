"""Monitoring through the real wiring, with state kept in SQLite across restarts."""

from pathlib import Path

import pytest

from newsimpact.app.config import Settings
from newsimpact.app.monitor import BackgroundMonitor
from newsimpact.app.views import snapshot
from newsimpact.app.wiring import build_services


def test_rounds_repeat_and_state_survives_a_restart(tmp_path: Path) -> None:
    settings = Settings(env="test", profile="demo", store="sqlite", db_path=tmp_path / "ni.db")
    monitor = BackgroundMonitor(build_services(settings), every_minutes=0)
    first, second, third = monitor.run_now(), monitor.run_now(), monitor.run_now()
    assert first and second and third
    assert first.new_total == 10  # 5 feed articles (1 is a copy) + 5 found by follow-up
    assert second.new_total == third.new_total == 0  # nothing new: everything was deduplicated
    # Round 2 re-scores once: sources now have a track record from round 1's assessments.
    # The track record depends only on which reports were confirmed, so round 3 is stable.
    assert first.assessments_updated >= 3 and third.assessments_updated == 0
    assert monitor.last is third

    restarted = build_services(settings)  # e.g. after a crash or redeploy
    assert len(restarted.articles.recent(100)) == 10
    assert {s.theme for s in restarted.storyline_store.all()} >= {"leadership_crisis"}
    assert not restarted.bus.published  # outlets were already registered before


class FakeLlm:
    """A language model that always writes the same safe brief."""

    calls = 0

    def complete_json(self, request: object) -> object:
        from newsimpact.llm.models import LlmResult

        FakeLlm.calls += 1
        return LlmResult(data={"what_happened": "Leadership news about the company.",
                               "market": "Measured against its market index.",
                               "why_it_matters": "Leadership changes tend to raise price swings."},
                         model="fake", cost_usd=0.0, cached=False)  # fmt: skip

    def new_round(self) -> None: ...


def test_briefs_are_written_once_per_change_and_shown() -> None:
    from dataclasses import replace

    from newsimpact.app.demo import run_demo
    from newsimpact.app.monitor import write_briefs

    svc = build_services(Settings(env="test", profile="demo"))
    run_demo(svc)
    svc = replace(svc, llm=FakeLlm())  # type: ignore[arg-type]
    written = write_briefs(svc)
    assert written > 0 and write_briefs(svc) == 0  # unchanged facts: not written again
    assert all(e.brief_by == "ai" for c in snapshot.read_window(svc).cards for e in c.events)


def test_background_monitor_runs_on_its_timer_and_stops() -> None:
    import time

    svc = build_services(Settings(env="test", profile="demo"))
    monitor = BackgroundMonitor(svc, every_minutes=0.001)
    monitor.start()
    for _ in range(50):
        if monitor.last is not None:
            break
        time.sleep(0.1)
    monitor.stop()
    assert monitor.last is not None


def test_a_failing_step_does_not_stop_the_round(monkeypatch: pytest.MonkeyPatch) -> None:
    from newsimpact.app import monitor

    svc = build_services(Settings(env="test", profile="demo"))

    def broken(*_: object) -> None:
        raise RuntimeError("vendor down")

    steps = dict(monitor.ROUND)
    monkeypatch.setattr(monitor, "ROUND", (("collect", steps["collect"]), ("follow", broken),
                                           ("publish", steps["publish"])))  # fmt: skip
    monitor.run_round(svc)
    assert snapshot.latest(svc).companies  # published after the failed step


def test_a_second_process_on_the_same_database_skips_its_round(tmp_path: Path) -> None:
    import fcntl

    settings = Settings(env="test", profile="demo", store="sqlite", db_path=tmp_path / "ni.db")
    monitor = BackgroundMonitor(build_services(settings), every_minutes=0)
    with (tmp_path / "ni.db.round.lock").open("w") as other:  # held by "another process"
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert monitor.run_now() is None
    assert monitor.run_now() is not None  # free again


def test_a_round_builds_the_company_cards_once_and_publishes_the_ai_briefs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from newsimpact.app.demo import run_demo
    from newsimpact.app.monitor import run_round
    from newsimpact.app.views import companies

    svc = build_services(Settings(env="test", profile="demo"))
    run_demo(svc)
    svc = replace(svc, llm=FakeLlm())  # type: ignore[arg-type]
    built = []
    real = companies.companies
    monkeypatch.setattr(snapshot, "companies", lambda *a: built.append(1) or real(*a))
    run_round(svc, skip={"collect", "follow", "follow_up"})
    assert len(built) == 1
    assert all(e.brief_by == "ai" for c in snapshot.latest(svc).companies for e in c.events)
