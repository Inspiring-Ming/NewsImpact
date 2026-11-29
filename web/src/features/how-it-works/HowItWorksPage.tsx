// How it works (GET /v1/how-it-works, app/views/how_it_works.py): three tabs, one file each,
// all from one call. To explain a new part, add a tab file and one entry to TABS.
import { useState, type ReactNode } from "react";
import { api, type S } from "../../api/client";
import { Term } from "../../shared/Term";
import { State, Tabs } from "../../shared/ui";
import { useApi } from "../../shared/useApi";
import { AllSettings } from "./AllSettings";
import { EventsTab } from "./EventsTab";
import { ReactionsTab } from "./ReactionsTab";
import { SourcesTab } from "./SourcesTab";

/** What every tab gets: the whole page's data, from one call (GET /v1/how-it-works). */
export type TabData = { page: S["HowItWorksPage"] };

const TABS: { id: string; label: string; render: (d: TabData) => ReactNode }[] = [
  { id: "sources", label: "1. News sources", render: (d) => <SourcesTab {...d} /> },
  { id: "events", label: "2. Events we detect", render: (d) => <EventsTab {...d} /> },
  { id: "market", label: "3. Does it move the stock?", render: (d) => <ReactionsTab {...d} /> },
];

export function HowItWorksPage() {
  const page = useApi(api.howItWorks);
  const [tab, setTab] = useState(TABS[0].id);
  return (
    <>
      <section className="hero compact">
        <h1>How it works</h1>
        <p className="lead">From news to measured stock moves, in three steps. Live numbers; point at any underlined word for the detail.</p>
      </section>
      <Tabs tabs={TABS} active={tab} onChange={setTab} />
      <State error={page.error} loading={page.loading}>
        {page.data && (
          <>
            {TABS.find((t) => t.id === tab)!.render({ page: page.data })}
            <AllSettings page={page.data} />
          </>
        )}
      </State>
    </>
  );
}

/** The opening of a tab: a kicker, a headline, one line of explanation. */
export function Head({ kicker, title, dek }: { kicker: string; title: string; dek: ReactNode }) {
  return (
    <header className="hiw-head">
      <span className="hiw-kicker">{kicker}</span>
      <h2>{title}</h2>
      <p>{dek}</p>
    </header>
  );
}

/** Numbered steps on one line; the full explanation on hover. */
export function Flow({ steps }: { steps: { title: string; line: string; tip: string }[] }) {
  return (
    <ol className="stepper">
      {steps.map((s, i) => (
        <li key={s.title}>
          <span className="stepper-num">{String(i + 1).padStart(2, "0")}</span>
          <Term tip={s.tip}><b>{s.title}</b></Term>
          <span className="stepper-line">{s.line}</span>
        </li>
      ))}
    </ol>
  );
}

/** A setting from methodology.json by section and key, e.g. setting(page, "validation", "confirmation_days"). */
export function setting(page: S["HowItWorksPage"], section: string, key: string): number | undefined {
  const sec = (page.settings as Record<string, Record<string, unknown>>)[section];
  return typeof sec?.[key] === "number" ? (sec[key] as number) : undefined;
}
