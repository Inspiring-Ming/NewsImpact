"""The round's follow step: who the news names decides who is followed, kept between rounds."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from newsimpact.app.config import Settings
from newsimpact.app.demo import run_demo
from newsimpact.app.following import FollowingPolicy, followed_companies, refresh
from newsimpact.app.wiring import build_services

NOW = datetime(2026, 11, 16, 12, tzinfo=UTC)
POLICY = FollowingPolicy(min_articles=2, window_days=7, keep_days=30, max_followed=10,
                         discover_per_round=1)  # fmt: skip


def test_the_follow_step_decides_from_the_stored_news_and_keeps_its_decision(
    tmp_path: Path,
) -> None:
    settings = Settings(env="test", profile="demo", store="sqlite", db_path=tmp_path / "ni.db")
    demo = build_services(settings)
    assert followed_companies(demo) == list(demo.companies)  # no universe: all followed
    run_demo(demo)
    svc = replace(demo, following_policy=POLICY)  # as with a universe (live profile)
    newest = max(a.published_at for a in svc.articles.recent(100))
    first = refresh(svc, newest + timedelta(days=1))
    assert first is not None and first.followed  # named in 2+ demo articles that week
    assert {c.ticker for c in followed_companies(svc)} == set(first.followed)
    assert svc.following.get() == first.model_copy(update={"discover_from": first.discover_from})
    later = refresh(svc, newest + timedelta(days=60))  # no news for two months: dropped
    assert later is not None and later.followed == ()
    assert later.discover_from == first.discover_from + POLICY.discover_per_round


def test_companies_are_followed_when_the_news_names_them() -> None:
    from newsimpact.app.following import FollowingPolicy, decide, feed_tickers

    policy = FollowingPolicy(min_articles=3, window_days=7, keep_days=30, max_followed=2,
                             discover_per_round=2)  # fmt: skip
    days = lambda *ago: [NOW - timedelta(days=d) for d in ago]  # noqa: E731
    seen = {"AAA": days(1, 2, 3, 4), "BBB": days(1, 2, 3), "CCC": days(1, 2), "DDD": days(20)}
    first = decide(policy, seen, pinned=(), previous=None, now=NOW)
    assert first.followed == ("AAA", "BBB")  # 3+ articles in 7 days, most named first
    assert first.mentions["CCC"] == 2 and "DDD" not in first.mentions  # outside the window
    # A user's company is always followed, ahead of the cap.
    assert decide(policy, seen, pinned=("ZZZ",), previous=None, now=NOW).followed == ("ZZZ", "AAA")
    # Quiet for less than keep_days: kept; longer: dropped.
    quiet = {"AAA": days(10), "BBB": days(40)}
    assert decide(policy, quiet, (), first, NOW).followed == ("AAA",)
    # Feeds: followed ones, then a discovery slice of the others that moves on each round.
    universe = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    assert feed_tickers(first, universe, 2) == ["AAA", "BBB", "CCC", "DDD"]
    moved = first.model_copy(update={"discover_from": 2})
    assert feed_tickers(moved, universe, 2) == ["AAA", "BBB", "EEE", "CCC"]
    # A company with a recent event stays followed even with few articles.
    assert "EEE" in decide(policy, {}, (), None, NOW, with_events=("EEE",)).followed
    # A followed company with no article in this round's reading at all is dropped too.
    gone = decide(policy, {}, (), first, NOW + timedelta(days=60))
    assert gone.followed == () and gone.last_seen["AAA"] == first.last_seen["AAA"]
