"""What the website and API show, composed from the modules.

One file per page (named like the page's web/src/features folder and API route file):
watchlist.py     the Watchlist page: news of the last 24 hours (+ the companies' cards)
event.py         the Event page: one event's card, updates, reaction check, price path
how_it_works.py  the How it works page: settings, sources' trust, event types, accuracy

Building blocks the pages share:
companies.py  the company and event cards (what an event shows everywhere)
guidance.py   priority and "what to check now" (rules, no AI)
briefs.py     three-line event briefs (AI from our facts, with a rules fallback)
snapshot.py   the cards and statistics, computed once per round over the pages window
news_data.py  the assistant's data (NewsData port) from the snapshot and the articles
"""
