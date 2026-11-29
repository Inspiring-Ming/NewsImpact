// Tab 2 - from a sentence to a confirmed event. A funnel from articles read to confirmed
// events (live counts), then each event type as a line with its possible steps as stations:
// filled when our events reached them, with the count.
import { Term } from "../../shared/Term";
import { Flow, Head, setting, type TabData } from "./HowItWorksPage";

const fmt = (n: number) => n.toLocaleString("en-US");

export function EventsTab({ page }: TabData) {
  const origins = setting(page, "validation", "corroborating_origins") ?? 2;
  const research = new Map(page.event_types.map((p) => [p.theme, p.research[0]]));
  // One window for every row: the pages window (methodology.json "pages"), as the server counts it.
  const days = setting(page, "pages", "window_days") ?? 30;
  const outlets = page.outlets;
  const events = page.recent_events, confirmed = page.recent_confirmed;
  const naming = outlets.reduce((n, c) => n + Math.round(c.articles * c.with_company), 0);
  const used = outlets.reduce((n, c) => n + Math.round(c.articles * c.in_stories), 0);
  const funnel = [
    { label: "articles read", what: "everything our sources published", n: outlets.reduce((n, c) => n + c.articles, 0) },
    { label: "name an index company", what: "a sentence names an S&P 500 or ASX 200 company (names matched exactly)", n: naming },
    { label: "report an event", what: "that sentence reports something that moves share prices: not opinion, a preview or old news", n: used },
    { label: "events", what: "articles about the same company and story are joined into one event (with an update in the window)", n: events },
    { label: "confirmed events", what: `${origins}+ independent outlets, or the company or a regulator filing itself, reported it`, n: confirmed },
  ];
  const top = Math.max(1, funnel[0].n);
  return (
    <section className="hiw">
      <Head kicker="Step 2 · Events" title="From a sentence to a confirmed event"
            dek={`Most news is not an event. What passed each step in the last ${days} days.`} />
      <ol className="funnel">
        {funnel.map((f, i) => (
          <li key={f.label} className={i === funnel.length - 1 ? "last" : ""}>
            <i style={{ width: `${Math.max(2, Math.sqrt(f.n / top) * 100)}%` }} aria-hidden="true" />
            <span className="funnel-n">{fmt(f.n)}</span>
            <span className="funnel-text"><b>{f.label}</b><small>{f.what}</small></span>
          </li>
        ))}
      </ol>
      <Flow steps={[
        { title: "Read", line: "sentence by sentence", tip: "Every sentence that names one of our companies, in every article from our sources." },
        { title: "Recognise", line: "an event type", tip: "Its wording is matched to an event type (word lists, checked by AI). Opinion pieces, previews and share price comparisons are skipped." },
        { title: "Join", line: "same company, same story", tip: "News about the same company and event type within the event's time window joins the same event, as its next step." },
        { title: "Confirm", line: `${origins}+ outlets or official`, tip: `Confirmed when ${origins} or more independent outlets report it (copies count once), or the company itself or a regulator filing publishes it.` },
      ]} />
      <h3 className="hiw-sub">{page.types.length} kinds of event, and how far our events went</h3>
      <div className="line-row line-head" aria-hidden="true">
        <span>Kind of event · research</span><span>Possible steps · how many of our events reached each</span><span>Our events</span>
      </div>
      <div className="lines">
        {page.types.map((t) => {
          const why = research.get(t.theme);
          return (
            <div key={t.theme} className="line-row">
              <div className="line-name">
                <b>{t.title}</b>
                {why && <Term tip={`${why.finding} — ${why.source}`}><small className="cite">{why.source.match(/^.*?\(\d{4}\)/)?.[0] ?? why.source}</small></Term>}
              </div>
              <ol className="line-track">
                {t.steps.map((s) => (
                  <li key={s.title} className={s.reached ? "on" : ""}>
                    <Term tip={`${s.reached} of our events reached "${s.title}"`}><span className="station">{s.reached}</span></Term>
                    <small>{s.title}</small>
                  </li>
                ))}
              </ol>
              <div className="line-meta">
                <span className="line-big">{t.events}<small> events</small></span>
                <small><span className="good">{t.confirmed} confirmed</span></small>
                <Term tip={t.window_why}><small>joins within {t.window_days} d</small></Term>
              </div>
            </div>
          );
        })}
      </div>
      <p className="hiw-legend"><span className="station mini on" /> reached by at least one event <span className="station mini" /> not yet
        <span className="sep" /> point at a research name for its finding</p>
    </section>
  );
}
