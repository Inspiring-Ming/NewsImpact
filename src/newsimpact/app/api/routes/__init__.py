"""One file per page of the website, plus the person, the monitor, the assistant, and raw
data for integrations. Each exposes `router(api) -> APIRouter`.

  watchlist.py     GET /v1/watchlist              the Watchlist page, in one answer
  event.py         GET /v1/events/{id}            the Event page, in one answer
  how_it_works.py  GET /v1/how-it-works           the How it works page, in one answer
  account.py       /v1/account, /v1/account/starred   who you are, the companies you star
  monitor.py       /v1/monitor (+ run, demo/load) is it running; update now (admins)
  assistant.py     /v1/assistant (+ ask)          Ask NewsImpact
  data.py          raw data for API users and tools (the website does not use it)
"""
