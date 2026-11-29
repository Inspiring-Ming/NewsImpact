# Glossary: one word per idea

The website and these docs use the **word** in the first column. The API and the engine
(the modules in `src/newsimpact/`) sometimes still use an older or more technical name: the
last two columns say where, so you can find the code for anything you see on a page.

| Word | What it means | In the API | In the engine |
|---|---|---|---|
| **company** | a listed company we can recognise (S&P 500 or ASX 200) | `CompanyCard` | `Company` (`semantics/models.py`) |
| **followed** | a company the system covers now, decided from the news | `companies` (only followed ones) | `following.py` (`Following`) |
| **starred** | a company *you* chose (★): always followed, alerts are sent for it | `/v1/account/starred` | alerts module: `starred(user)` |
| **source** | a news outlet or feed we read | `source` | `Source`, `SourceListing` (`sources/`) |
| **article** | one news item from a source | `Article` | `Article` |
| **sentence** | one sentence naming a company, read for an event | – | `Claim` (`semantics/`) |
| **event** | something that happened to a company and moves share prices (a CEO leaving, results…) | `/v1/events/{id}`, `EventCard` | `Storyline` (`storylines/`); in stored data `storylines` |
| **update** | one report that joined an event | `updates` | `StorylineEvent` with its `reports` |
| **step** | where an event stands in its usual course (rumour → announced; pressure → departure → successor) | `steps` | `stage` (`PlaybookStage`) |
| **event type** | a kind of event, with its steps, window, expectations and research | `event_types`, `TypeStats` | `Playbook` (`playbooks.json`); its id is `theme` |
| **sentence type** | what one sentence reports (e.g. `litigation`); several make up an event type | – | `event_type` on a claim (`taxonomy.json`) |
| **confirmed** | 2+ independent outlets, or the company or a regulator itself, reported it (one outlet quoting the company is still one outlet) | `verified` | `ClaimCheck.is_confirmed` (`validation/`), the only definition |
| **reaction / move** | the stock's move against its index over the measured days | `stock_move`, `move_so_far` | `ChannelObservation` (`market/`) |
| **unusual** | a move larger than on 19 of 20 normal days for that stock | `stock_move_unusual` | `significant` |
| **expected vs actual** | each update's expected reactions and what the market did | `assessment` | `Assessment`, `DecisionCheck` (`validation/`) |
| **case** | a sub-kind of an event type with its own expectation (buyer / target; better / worse than expected) | `cases`, `expectation` | `Expectation` (`playbooks.json` "expectations") |
| **trust score** | how much we trust a source | `reliability` | `ReliabilityScore` (`reliability/`) |
| **follow-up search** | searching other outlets for an event's next step | – | `watches`, `FollowUpRequest` (`sources/`) |
| **round / update** | the hourly run: read news, decide who is followed, check events, publish pages | `/v1/monitor` | `ROUND` (`app/monitor.py`) |
| **snapshot** | what the pages show, computed once per round | – | `Snapshot` (`views/snapshot.py`) |
| **priority** | Act now / Check / Background | `priority` | `views/guidance.py` |
| **brief** | the three-line summary on an event page | `brief` | `views/briefs.py` |

## Where each page lives

One page = one name in three places, and one call to the API:

| Page | Website | API | Shapes the data |
|---|---|---|---|
| Watchlist | `web/src/features/watchlist/` | `GET /v1/watchlist` (`routes/watchlist.py`) | `app/views/watchlist.py` |
| Event | `web/src/features/event/` | `GET /v1/events/{id}` (`routes/event.py`) | `app/views/event.py` |
| How it works | `web/src/features/how-it-works/` | `GET /v1/how-it-works` (`routes/how_it_works.py`) | `app/views/how_it_works.py` |

On every page: who you are and your starred companies (`/v1/account`), the live status
(`/v1/monitor`), Ask NewsImpact (`/v1/assistant`). Raw data for other programs:
`routes/data.py` (not used by the website).

The engine keeps a few older names (storyline, stage, playbook, claim) because they are in
stored data and event messages (`schemas/events/`); renaming them needs a data migration.
