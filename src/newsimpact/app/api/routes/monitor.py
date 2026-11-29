"""Is the system running: profile, update schedule, last round, what it reads and spends
(the header's status). Admins: run a round now ("Update now"), load the demo data."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from newsimpact.app.api.auth import admin_user
from newsimpact.app.api.context import ApiContext
from newsimpact.app.demo import run_demo
from newsimpact.app.monitor import RoundResult
from newsimpact.app.wiring import Services
from newsimpact.shared.events import Model


class MonitorStatus(Model):
    profile: str = Field(description="demo (fictional data) or live")
    every_minutes: float
    last_round_at: str | None
    last_new_articles: int | None
    last_assessments_updated: int | None
    articles: int = Field(description="articles stored")
    events_open: int
    events_resolved: int
    market_data: str = Field(description="price source, or 'off'")
    llm: str = Field(description="AI preset and model, or 'off'")
    llm_spent_this_month: float | None
    failed_messages: int = Field(description="messages a module failed on, waiting for a retry")


def _status(svc: Services, last: RoundResult | None) -> MonitorStatus:
    s = svc.settings
    storylines = svc.storyline_store.all()
    resolved = sum(x.status.value == "resolved" for x in storylines)
    market = (
        "synthetic demo prices" if s.profile == "demo" else s.market_data if svc.market else "off"
    )
    return MonitorStatus(
        profile=s.profile, every_minutes=s.monitor_every_minutes,
        last_round_at=last.at.isoformat() if last else None,
        last_new_articles=last.new_total if last else None,
        last_assessments_updated=last.assessments_updated if last else None,
        articles=svc.articles.count(), events_open=len(storylines) - resolved,
        events_resolved=resolved, market_data=market,
        llm=f"{s.llm_preset} ({svc.llm.name})" if svc.llm else "off",
        llm_spent_this_month=svc.llm.spent_this_month() if svc.llm else None,
        failed_messages=len(svc.bus.dead_letters),
    )  # fmt: skip


def router(api: ApiContext) -> APIRouter:
    r = APIRouter()
    svc = api.svc
    admin = [Depends(admin_user(api))]  # running updates and loading data is for admins

    @r.get("/v1/monitor", response_model=MonitorStatus)
    def monitor_status() -> MonitorStatus:
        return _status(svc, api.monitor.last)

    @r.post("/v1/monitor/run", response_model=MonitorStatus, dependencies=admin)
    def run_monitor_round() -> MonitorStatus:
        """Run one full round now (every step in app/monitor.py ROUND)."""
        if svc.settings.profile == "demo" and not api.demo_loaded:
            raise HTTPException(409, "demo profile: load the demo data first")
        result = api.monitor.run_now()
        if result is None:
            raise HTTPException(409, "another process is running a round on this database")
        return _status(svc, result)

    @r.post("/v1/monitor/replay", dependencies=admin)
    def replay_failed() -> dict[str, int]:
        """Deliver every failed message again (after a fix), however often it failed."""
        delivered, failing = svc.bus.replay()
        return {"delivered": delivered, "still_failing": failing}

    @r.post("/v1/demo/load", dependencies=admin)
    def load_demo() -> dict[str, int]:
        if svc.settings.env == "prod" or svc.settings.profile != "demo":
            raise HTTPException(404)
        if api.demo_loaded:
            raise HTTPException(409, "demo data already loaded")
        api.demo_loaded = True
        run = run_demo(svc)
        return {"from_feeds": run.from_feeds, "from_follow_up": run.from_follow_up}

    return r
