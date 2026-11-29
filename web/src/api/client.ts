// Typed access to the /v1 API. Types come from schema.ts, generated from the
// server's OpenAPI document (npm run gen:api) - never hand-written.
import type { components } from "./schema";

export type S = components["schemas"];

async function request<T>(method: "GET" | "POST" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `${res.status} ${res.statusText}`);
  }
  return (await res.json()) as T;
}

// Grouped like the API: one call per page, then the person, the monitor and the assistant.
export const api = {
  // pages (src/features/<page> <-> /v1/<page> <-> app/views/<page>.py)
  watchlist: () => request<S["WatchlistPage"]>("GET", "/v1/watchlist"),
  event: (id: string) => request<S["EventPage"]>("GET", `/v1/events/${encodeURIComponent(id)}`),
  howItWorks: () => request<S["HowItWorksPage"]>("GET", "/v1/how-it-works"),
  // the person: who they are, the companies they star
  account: () => request<S["Account"]>("GET", "/v1/account"),
  starred: () => request<string[]>("GET", "/v1/account/starred"),
  star: (ticker: string) => request<string[]>("PUT", `/v1/account/starred/${encodeURIComponent(ticker)}`),
  unstar: (ticker: string) => request<string[]>("DELETE", `/v1/account/starred/${encodeURIComponent(ticker)}`),
  // the monitor: is it running ("Update now" for admins)
  monitor: () => request<S["MonitorStatus"]>("GET", "/v1/monitor"),
  runRound: () => request<S["MonitorStatus"]>("POST", "/v1/monitor/run"),
  loadDemo: () => request<Record<string, number>>("POST", "/v1/demo/load"),
  // Ask NewsImpact
  assistant: () => request<S["AssistantStatus"]>("GET", "/v1/assistant"),
  ask: (question: string, eventId?: string) =>
    request<S["Answer"]>("POST", "/v1/assistant/ask", { question, event_id: eventId ?? null }),
};
