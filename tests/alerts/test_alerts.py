"""Alerts: only starred companies, only real changes, never twice, baseline first."""

from pathlib import Path

import httpx
import pytest

from newsimpact.alerts.adapters.discord import DiscordNotifier
from newsimpact.alerts.adapters.memory import InMemoryAlertState
from newsimpact.alerts.adapters.shared import SharedChannels
from newsimpact.alerts.adapters.sqlite import SqliteAlertState
from newsimpact.alerts.models import Alert, EventSnapshot
from newsimpact.alerts.service import AlertsService
from newsimpact.shared.sqlite import Database


def _event(**kw: object) -> EventSnapshot:
    base = dict(event_id="e1", ticker="NVDA", company="Nvidia", event_type="Leadership change",
                confirmed=False, updates=1, latest_update="Leader under pressure",
                headline="Nvidia board reviews CEO", article_url="https://x.test/a",
                stock_move=None, unusual=False, index_name="S&P 500")  # fmt: skip
    return EventSnapshot.model_validate({**base, **kw})


class Collect:
    def __init__(self) -> None:
        self.sent: list[Alert] = []

    def send(self, alert: Alert, event_link: str) -> None:
        self.sent.append(alert)


def test_baseline_then_changes_for_followed_companies_only() -> None:
    out = Collect()
    svc = AlertsService(InMemoryAlertState(), SharedChannels([out]), "http://site.test")
    svc.star("ana", "NVDA")
    assert svc.check([_event(), _event(event_id="e2", ticker="AAPL")]) == []  # baseline
    changed = _event(confirmed=True, updates=2, stock_move=-0.185, unusual=True)
    kinds = [a.kind for a in svc.check([changed, _event(event_id="e2", ticker="AAPL", updates=3)])]
    assert kinds == ["confirmed", "unusual_move", "new_update"]  # AAPL is not followed
    assert svc.check([changed]) == []  # nothing new: nothing sent again
    assert [a.kind for a in svc.check([changed, _event(event_id="e3")])] == ["new_event"]


def test_discord_posts_an_embed_and_never_leaks_the_webhook() -> None:
    posted: list[httpx.Request] = []
    ok = httpx.Client(
        transport=httpx.MockTransport(lambda r: posted.append(r) or httpx.Response(204))
    )
    alert = Alert(key="k", kind="new_event", ticker="NVDA", title="T", text="x",
                  article_url="https://x.test/a", event_id="e1")  # fmt: skip
    DiscordNotifier(ok, "https://discord.test/api/webhooks/secret").send(alert, "http://site.test")
    assert b'"embeds"' in posted[0].content
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    with pytest.raises(RuntimeError) as exc:
        DiscordNotifier(bad, "https://discord.test/api/webhooks/secret").send(alert, "")
    assert "secret" not in str(exc.value)


def test_each_user_gets_only_their_companies_and_each_alert_once() -> None:
    out = Collect()
    svc = AlertsService(InMemoryAlertState(), SharedChannels([out]), "http://site.test")
    svc.star("ana", "NVDA")
    svc.star("ben", "NVDA")
    svc.star("ben", "AAPL")
    svc.check([_event(), _event(event_id="e2", ticker="AAPL")])  # baseline
    svc.check([_event(updates=2), _event(event_id="e2", ticker="AAPL", updates=2)])
    assert sorted(a.ticker for a in out.sent) == ["AAPL", "NVDA", "NVDA"]  # ana 1, ben 2
    assert svc.starred("ana") == {"NVDA"}


class Flaky:
    def __init__(self) -> None:
        self.down = True

    def send(self, alert: Alert, event_link: str) -> None:
        if self.down:
            raise RuntimeError("channel down")


def test_a_failed_alert_waits_and_is_sent_when_the_channel_is_back() -> None:
    state, channel = InMemoryAlertState(), Flaky()
    svc = AlertsService(state, SharedChannels([channel]), "http://site.test")
    svc.star("ana", "NVDA")
    svc.check([_event()])  # baseline
    assert svc.check([_event(updates=2)]) == []  # not delivered: not marked as sent
    assert not state.was_sent("ana", "e1|update2")
    channel.down = False
    assert [a.key for a in svc.check([_event(updates=2)])] == ["e1|update2"]  # from the queue
    assert svc.check([_event(updates=2)]) == [] and state.pending("ana") == []


def test_starring_a_company_does_not_send_its_old_events() -> None:
    out = Collect()
    svc = AlertsService(InMemoryAlertState(), SharedChannels([out]), "http://site.test")
    svc.star("ana", "NVDA")
    svc.check([_event()])  # baseline; AAPL was not followed, so not in the snapshot
    svc.star("ana", "AAPL")
    old = _event(event_id="e2", ticker="AAPL")
    assert svc.check([_event(), old]) == []  # AAPL's events are its baseline
    assert [a.kind for a in svc.check([_event(), old.model_copy(update={"updates": 2})])] == [
        "new_update"
    ]


def test_a_test_message_needs_a_channel() -> None:
    with pytest.raises(RuntimeError):
        AlertsService(InMemoryAlertState(), SharedChannels([]), "http://site.test").test("ana")


def test_sqlite_state_keeps_each_users_list_and_sent_alerts(tmp_path: Path) -> None:
    state = SqliteAlertState(Database(tmp_path / "a.db"))
    state.set_starred("ana", "NVDA", True)
    state.set_starred("ben", "AAPL", True)
    state.set_starred("ben", "AAPL", False)
    assert state.starred("ana") == {"NVDA"} and state.starred_by() == {"ana": {"NVDA"}}
    state.save_snapshot([_event()], state.starred_by())
    assert set(state.snapshot() or {}) == {"e1"} and state.last_starred() == {"ana": {"NVDA"}}
    alert = Alert(key="k2", kind="new_event", ticker="NVDA", title="T", text="x",
                  article_url="", event_id="e1")  # fmt: skip
    state.set_pending("ana", [alert])
    assert state.pending("ana") == [alert]
    state.set_pending("ana", [])
    assert state.pending("ana") == []
    state.mark_sent("ana", "k")
    assert state.was_sent("ana", "k") and not state.was_sent("ben", "k")
