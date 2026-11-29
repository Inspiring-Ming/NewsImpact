"""The person using the site: who they are, and the companies they star (alerts are sent
for starred companies, and starred companies are always followed)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from newsimpact.app.api.auth import current_user, member_user
from newsimpact.app.api.context import ApiContext
from newsimpact.identity.models import User
from newsimpact.shared.events import Model


class Account(Model):
    user_id: str
    admin: bool = False  # may run updates and load data
    guest: bool = False  # an anonymous visitor of a public demo: keeps stars in the browser
    alerts: str = "off"  # "on" when the person has an alert channel (it stays secret)


def router(api: ApiContext) -> APIRouter:
    r = APIRouter()
    svc = api.svc
    # Resolved when each route is defined (no postponed annotations in this file), because
    # the dependency is built per app from `api`.
    signed_in = Depends(current_user(api))
    # Starring makes a company followed for everyone, and alerts go to a real channel: not
    # for anonymous demo visitors (they keep their stars in the browser, ADR 0037).
    member = Depends(member_user(api))

    @r.get("/v1/account", response_model=Account)
    def account(user: Annotated[User, signed_in]) -> Account:
        """Who is asking, and what they may do (the website hides what they may not)."""
        return Account(user_id=user.user_id, admin=user.is_admin, guest=user.is_guest,
                       alerts=svc.alerts.channel(user.user_id))  # fmt: skip

    @r.get("/v1/account/starred", response_model=list[str])
    def starred(user: Annotated[User, signed_in]) -> list[str]:
        return sorted(svc.alerts.followed(user.user_id))

    @r.put("/v1/account/starred/{ticker}", response_model=list[str])
    def star(ticker: str, user: Annotated[User, member]) -> list[str]:
        if ticker not in {c.ticker for c in svc.companies}:
            raise HTTPException(404, "unknown company")
        svc.alerts.follow(user.user_id, ticker, True)
        return sorted(svc.alerts.followed(user.user_id))

    @r.delete("/v1/account/starred/{ticker}", response_model=list[str])
    def unstar(ticker: str, user: Annotated[User, member]) -> list[str]:
        svc.alerts.follow(user.user_id, ticker, False)
        return sorted(svc.alerts.followed(user.user_id))

    @r.post("/v1/account/alerts/test")
    def alerts_test(user: Annotated[User, member]) -> dict[str, str]:
        """Send one test message to every alert channel of this person."""
        try:
            svc.alerts.test(user.user_id)
        except RuntimeError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"sent": "ok"}

    return r
