"""The How it works page: its settings with reasons, each source's trust and coverage, each
event type's steps and record, and reading accuracy (the evaluation)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from pydantic import Field

from newsimpact.app.views.companies import CompanyCard, type_records
from newsimpact.app.views.guidance import CHANCE, GroupRecord
from newsimpact.llm.models import LlmPreset
from newsimpact.reliability.logic import PRIOR_MEANS, PRIOR_STRENGTH, PRIOR_WHY
from newsimpact.reliability.models import ReliabilityScore
from newsimpact.semantics.logic import FieldScore, score_field
from newsimpact.semantics.models import Claim, EntityMention
from newsimpact.shared.events import Model
from newsimpact.sources.logic import coverage
from newsimpact.sources.models import Article, OutletCoverage, Source
from newsimpact.storylines.models import Playbook

if TYPE_CHECKING:  # type hints only: the wiring imports app/stores.py, which imports the views
    from newsimpact.app.views.snapshot import Snapshot
    from newsimpact.app.wiring import Services


class StepCount(Model):
    title: str
    reached: int = Field(description="events of this type that reached this step")


class TypeStats(Model):
    """One event type on the How it works page: how we follow it, how often its steps really
    happened, and how its events moved the stock against the research, case by case."""

    theme: str
    title: str
    events: int
    confirmed: int = Field(description="events confirmed (2+ independent sources or official)")
    window_days: int = Field(description="how long new reports still join an event")
    window_why: str
    steps: tuple[StepCount, ...] = Field(description="possible steps, in order (from research)")
    cases: tuple[GroupRecord, ...] = Field(description="share price expectation per case")
    no_expectation: int = Field(description="events with no expectation (e.g. role unclear)")


def event_types(svc: Services, cards: Sequence[CompanyCard]) -> list[TypeStats]:
    shown = {c.ticker for c in cards}  # the same companies as the events counted below
    storylines = [s for s in svc.storyline_store.all() if s.ticker in shown]
    records = type_records(svc, cards)
    events = [e for c in cards for e in c.events]
    out = []
    for p in svc.playbooks.playbooks():
        title = p.title or p.theme
        mine = [s for s in storylines if s.theme == p.theme]
        reached = Counter(e.stage for s in mine for e in {x.stage: x for x in s.events}.values())
        cases = [r for (t, _), r in records.items() if t == title]
        seen = {r.label for r in cases}
        for x in p.expectations:  # cases research describes but no event has shown yet
            if x.label not in seen:
                cases.append(GroupRecord(label=x.label, expected=x.expected, finding=x.finding,
                                         source=x.source, n=0, average=None, met=0, unusual=0,
                                         chance=CHANCE[x.expected], verdict="too_few"))  # fmt: skip
        order = [x.label for x in p.expectations]
        cases.sort(key=lambda r: (order.index(r.label) if r.label in order else -1, -r.n))
        typed = [e for e in events if e.event_type == title]
        out.append(
            TypeStats(
                theme=p.theme,
                title=title,
                events=len(typed),
                confirmed=sum(e.verified for e in typed),
                window_days=p.link_window_days,
                window_why=p.window_why,
                steps=tuple(
                    StepCount(title=st.title or st.name, reached=reached.get(i, 0))
                    for i, st in enumerate(p.stages)
                ),
                cases=tuple(cases),
                no_expectation=sum(e.expectation is None for e in typed),
            )
        )
    return out


class EvaluationMiss(Model):
    text: str
    expected: str
    predicted: str


class Evaluation(Model):
    chain: str
    examples: int
    fields: tuple[FieldScore, ...]
    event_type_misses: tuple[EvaluationMiss, ...]


def outlet_coverage(
    svc: Services, articles: Sequence[Article], with_company: set[str]
) -> list[OutletCoverage]:
    """Per outlet: volume, relevance, part in storylines, speed. Free: no analysis or LLM calls.
    `with_company`: ids of the articles that name a company we recognise (S&P 500, ASX 200)."""
    storylines = svc.storyline_store.all()
    in_stories = {r.article_id for s in storylines for e in s.events for r in e.reports}
    stage_reports = [[(r.source_id, r.published_at) for r in e.reports]
                     for s in storylines for e in s.events]  # fmt: skip
    return coverage(articles, with_company, in_stories, stage_reports)


def evaluation(svc: Services) -> Evaluation:
    """Run the configured analysis chain on the labelled set; score every field."""
    path = svc.settings.data_dir / "eval" / "semantics_gold.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    predicted: list[Claim] = []
    for i, row in enumerate(rows):
        claim = Claim(
            claim_id=f"gold-{i}",
            article_id="gold",
            text=row["text"],
            entities=(EntityMention(name=row["company"], entity_type="company"),),
        )
        predicted.append(svc.semantics.analyse(claim))  # fmt: skip
    pairs: dict[str, tuple[list[str], list[str]]] = {
        "event_type": ([r["event_type"] for r in rows], [c.event_type for c in predicted]),
        "attribution_kind": ([r["attribution_kind"] for r in rows],
                             [c.attribution.kind for c in predicted]),
        "is_speculative": ([str(r["is_speculative"]) for r in rows],
                           [str(c.is_speculative) for c in predicted]),
        "is_background": ([str(r["is_background"]) for r in rows],
                          [str(c.signals.get("background", 0) > 0) for c in predicted]),
    }  # fmt: skip
    misses = tuple(
        EvaluationMiss(text=r["text"], expected=r["event_type"], predicted=c.event_type)
        for r, c in zip(rows, predicted, strict=True)
        if r["event_type"] != c.event_type
    )
    return Evaluation(chain=svc.semantics.model_version, examples=len(rows),
                      fields=tuple(score_field(k, g, p) for k, (g, p) in pairs.items()),
                      event_type_misses=misses)  # fmt: skip


# ------------------------------------------------------------ watchlist
# Plain answers are written here once, so the website and any client read the same words.
# Vocabulary: an "event" (e.g. a leadership change) is made of dated "updates".


# ------------------------------------------------------------ the page
class SourcePrior(Model):
    start: float = Field(description="chance a report of this kind holds up, before any record")
    why: str


class SourceTrust(Model):
    source: Source
    reliability: ReliabilityScore
    enabled: bool


class HowItWorksPage(Model):
    """Everything the How it works page shows, in one answer."""

    settings: dict[str, Any] = Field(description="methodology.json: every setting with its reason")
    event_types: tuple[Playbook, ...] = Field(
        description="playbooks.json: steps, windows, research"
    )
    source_priors: dict[str, SourcePrior]
    prior_strength: float = Field(description="the starting estimate counts as this many reports")
    llm_presets: dict[str, LlmPreset]
    llm_preset_in_use: str
    sources: tuple[SourceTrust, ...] = Field(description="tab 1: each source's trust score")
    outlets: tuple[OutletCoverage, ...] = Field(description="each source's volume and use")
    types: tuple[TypeStats, ...] = Field(description="tabs 2 and 3: each event type's record")
    recent_events: int = Field(description="events with an update in the pages window")
    recent_confirmed: int


def how_it_works(svc: Services, snap: Snapshot) -> HowItWorksPage:
    raw = json.loads((svc.settings.reference_dir / "methodology.json").read_text())
    enabled = {s.source_id: s.enabled for s in svc.sources.listed()}
    since = datetime.now(UTC) - timedelta(days=int(raw["pages"]["window_days"]))
    recent = [e for c in snap.companies for e in c.events if e.last_update_at >= since]
    return HowItWorksPage(
        settings=raw, event_types=tuple(svc.playbooks.playbooks()),
        source_priors={t.value: SourcePrior(start=m, why=PRIOR_WHY[t])
                       for t, m in PRIOR_MEANS.items()},
        prior_strength=PRIOR_STRENGTH, llm_presets=svc.llm_presets,
        llm_preset_in_use=svc.settings.llm_preset,
        sources=tuple(SourceTrust(source=s, reliability=svc.reliability.score_source(s.source_id),
                                  enabled=enabled.get(s.source_id, True))
                      for s in svc.reliability.sources()),
        outlets=snap.outlets, types=snap.types,
        recent_events=len(recent), recent_confirmed=sum(e.verified for e in recent),
    )  # fmt: skip
