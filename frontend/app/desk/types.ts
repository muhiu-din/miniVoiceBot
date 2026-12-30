export type Company = { id: string; name: string };
export type Owner = { role: "owner"; companies: Company[]; active: string | null };
export type Call = {
  call_id: string;
  customer: string | null;
  started: string;
  updated: string;
  channel: string;
  turns: number;
  points: number;
  qa: number;
  latency: number;
  total_ms: number;
  fallbacks: number;
  flagged: number;
  slow: number;
  clarifications: number;
  languages: string | null;
  outcome: string;
};
export type Entry = {
  customer: string | null;
  ref: string;
  status: string;
  detail: string;
  origin?: string | null;
  created?: string | null;
};
export type Desk = { records: Entry[]; calls: Call[] };
export type Turn = {
  seq: number;
  created: string;
  question: string;
  answer: string;
  flags: string[];
  score: number;
  outcome: string;
  route: string;
  ms: number;
  mode: string | null;
  language: string | null;
  sources: { title: string; content: string }[];
  evidence: string;
};
export const unresolved = (r: Entry) =>
  r.ref.startsWith("TKT-") && !/^(closed|resolved|cancelled|canceled)$/i.test(r.status);
export const display = (c: Call) => c.customer || "Owner session";
export const sum = (rows: Call[], fn: (row: Call) => number) => rows.reduce((n, c) => n + fn(c), 0);
export const qa = (rows: Call[]) =>
  rows.length ? Math.round(sum(rows, (c) => c.points) / sum(rows, (c) => c.turns)) : null;
