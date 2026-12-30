import { useState, useEffect } from "react";
import {
  CopyText,
  Empty,
  ErrorNote,
  problem,
  useApi,
  stamp,
  utc,
  clock,
} from "../../src/components/UI";
import { Message } from "../../src/components/Transcript";
import { type Call, type Turn, display } from "./types";

function Investigation({ call, base, company }: { call: Call; base: string; company: string }) {
  const api = useApi(),
    [turns, set] = useState<Turn[]>([]),
    [error, fail] = useState("");
  useEffect(() => {
    const c = new AbortController();
    api<Turn[]>(base + "/calls/" + call.call_id, "GET", undefined, c.signal)
      .then(set)
      .catch((e) => {
        if (!c.signal.aborted) fail(problem(e));
      });
    return () => c.abort();
  }, [base, call.call_id, api, call.turns]);
  return (
    <>
      <section className="thread">
        <h2>
          {display(call)} <CopyText text={display(call)} />
        </h2>
        <p className="small">
          {company} · {call.channel} · {call.turns} {call.turns === 1 ? "turn" : "turns"} ·{" "}
          {call.languages?.replaceAll("_", " ") || "Language unavailable"}
        </p>
        <details>
          <summary>Conversation details</summary>
          <code>{call.call_id}</code>
          <CopyText text={call.call_id} />
          <p>
            First turn {stamp(call.started)}
            <br />
            Last turn {stamp(call.updated)}
            <br />
            Turn span{" "}
            {call.turns > 1
              ? clock((+utc(call.updated) - +utc(call.started)) / 1000)
              : "Unavailable"}{" "}
            · Latest outcome {call.outcome}
          </p>
        </details>
        <ErrorNote text={error} />
        {turns.map((t) => (
          <div key={t.seq} className="turn" id={"turn-" + t.seq} tabIndex={-1}>
            <small>
              Turn {t.seq} · {t.mode || call.channel}
            </small>
            <Message
              customer="Customer"
              line={{ role: "user", text: t.question, at: +utc(t.created) }}
            />
            <Message line={{ role: "assistant", text: t.answer }} />
            {t.flags.map((flag) => (
              <p className="muted" key={flag}>
                {flag}
              </p>
            ))}
            <details>
              <summary>
                {t.route.replaceAll("_", " ")} · {t.ms} ms · {t.score}/100
              </summary>
              <p>
                {t.sources.length
                  ? "Retrieved policy evidence"
                  : t.evidence !== "[]"
                    ? "Source no longer available"
                    : "No policy passages supplied"}
              </p>
              {t.sources.map((s, i) => (
                <blockquote key={i}>
                  <strong>{s.title}</strong>
                  <p dir="auto">{s.content}</p>
                </blockquote>
              ))}
            </details>
          </div>
        ))}
      </section>
      <aside className="evaluation">
        <h2>Quality score</h2>
        <div className="score">
          {call.qa} <small>/ 100</small>
        </div>
        <progress value={call.qa} max="100" aria-label="Workflow score" />
        <p>Rule-based average · {call.latency} ms per reply</p>
        <div className="dimensions">
          <span className="spread">
            Answered or confirmed{" "}
            <b>
              {call.turns - call.fallbacks - call.clarifications}/{call.turns}
            </b>
          </span>
          <progress
            aria-label="Answered or confirmed"
            value={call.turns - call.fallbacks - call.clarifications}
            max={call.turns}
          />
          <span className="spread">
            Within 3 seconds{" "}
            <b>
              {call.turns - call.slow}/{call.turns}
            </b>
          </span>
          <progress
            aria-label="Within three seconds"
            max={call.turns}
            value={call.turns - call.slow}
          />
        </div>
        <div className="section">
          <h3>Turn breakdown</h3>
          {turns.map((t) => (
            <button
              key={t.seq}
              className="check"
              onClick={() => {
                const el = document.getElementById("turn-" + t.seq);
                el?.focus();
                el?.scrollIntoView({ block: "center" });
              }}
            >
              <span className="spread">
                Turn {t.seq}
                <b>{t.score}/100</b>
              </span>
              {t.flags.length ? (
                t.flags.map((flag) => <small key={flag}>{flag}</small>)
              ) : (
                <small>No automated concerns</small>
              )}
              <small>
                {t.outcome} / {t.ms} ms
              </small>
            </button>
          ))}
        </div>
        <h3>Human review required</h3>
        <p>
          Check accuracy, empathy and resolution against the transcript. These are not scored
          automatically.
        </p>
      </aside>
    </>
  );
}
export default function Review({
  calls,
  base,
  company,
  initial,
}: {
  calls: Call[];
  base: string;
  company: string;
  initial: Call | null;
}) {
  const [query, type] = useState(""),
    [id, select] = useState(initial?.call_id || calls[0]?.call_id);
  const filtered = calls.filter((c) =>
    [display(c), c.call_id, c.channel, c.outcome]
      .join(" ")
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  const current = filtered.find((c) => c.call_id === id) || filtered[0];
  return (
    <>
      <h1>Conversations</h1>
      <div className="investigation">
        <aside className="history">
          <input
            type="search"
            aria-label="Find a conversation"
            value={query}
            placeholder="Search code or channel"
            onChange={(e) => type(e.target.value)}
          />
          {filtered.map((c) => (
            <button
              key={c.call_id}
              className="listItem"
              aria-pressed={current === c}
              onClick={() => select(c.call_id)}
            >
              <span>
                {display(c)}
                <small>
                  <code>#{c.call_id.slice(0, 6)}</code> / {stamp(c.updated)} · {c.channel}
                </small>
              </span>
              <code>{c.qa}</code>
            </button>
          ))}
        </aside>
        {current ? (
          <Investigation key={current.call_id} call={current} base={base} company={company} />
        ) : (
          <Empty title={query ? "No matching conversations" : "No conversations yet"}>
            Select a conversation here to review replies and evidence.
          </Empty>
        )}
      </div>
    </>
  );
}
