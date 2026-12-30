import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { Empty, utc, stamp, clock } from "../../src/components/UI";
import { type Desk, type Call, display, qa, sum, unresolved } from "./types";

function Chart({ calls, days, quality }: { calls: Call[]; days: number; quality: boolean }) {
  const now = new Date();
  now.setUTCHours(0, 0, 0, 0);
  const bins = Array.from({ length: days }, (_, i) => {
    const start = now.getTime() - (days - 1 - i) * 86400000;
    const items = calls.filter(
      (c) => utc(c.started).getTime() >= start && utc(c.started).getTime() < start + 86400000,
    );
    const label = new Date(start).toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
      timeZone: "UTC",
    });
    return { label, value: quality ? qa(items) : items.length };
  });
  const max = quality ? 100 : Math.ceil(Math.max(2, ...bins.map((b) => b.value || 0)) / 2) * 2;
  return (
    <figure>
      <figcaption>
        {quality ? "Daily QA score" : "Conversation volume"} <small>By start date · UTC</small>
      </figcaption>
      {calls.length ? (
        <div
          className="chart"
          role="group"
          aria-label={quality ? "Mean QA by date" : "Conversations started by date"}
        >
          <div className="scale mono">
            <span>{max}</span>
            <span>{max / 2}</span>
            <span>0</span>
          </div>
          {bins.map(({ label, value }, i) => (
            <div
              key={label}
              tabIndex={0}
              className="bin"
              aria-label={label + ": " + (value ?? "No data")}
            >
              <div className="bar" style={{ height: ((value || 0) / max) * 100 + "%" }} />
              <span className="tip">
                {label} · {value ?? "No data"}
              </span>
              {(i === 0 || i === days - 1 || i === Math.floor(days / 2)) && <small>{label}</small>}
            </div>
          ))}
        </div>
      ) : (
        <Empty title="No activity in this period">
          Daily totals appear here after the first customer message.
        </Empty>
      )}
    </figure>
  );
}
export default function Analytics({
  data,
  quality,
  inspect,
  browse,
  tickets,
}: {
  data: Desk;
  quality: boolean;
  inspect: (c: Call) => void;
  browse: () => void;
  tickets: () => void;
}) {
  const [days, range] = useState(7);
  const today = new Date();
  today.setUTCHours(0, 0, 0, 0);
  const calls = data.calls.filter(
    (c) => !!c.customer && utc(c.started).getTime() >= today.getTime() - (days - 1) * 86400000,
  );
  const turns = sum(calls, (c) => c.turns),
    score = qa(calls);
  const open = data.records.filter(unresolved),
    gaps = sum(calls, (c) => c.fallbacks),
    slow = sum(calls, (c) => c.slow);
  const needs = calls.filter((c) => c.flagged > 0).sort((a, b) => a.qa - b.qa);
  const list = quality ? needs : calls;
  return (
    <>
      <div className="pageHeading">
        <h1>{quality ? "Quality assurance" : "Overview"}</h1>
        <select
          value={days}
          aria-label="Reporting period"
          onChange={(e) => range(Number(e.target.value))}
        >
          <option value="7">Last 7 days</option>
          <option value="14">Last 14 days</option>
          <option value="30">Last 30 days</option>
        </select>
      </div>
      <p className="small">
        Customer conversations started in this period · Owner sessions excluded
      </p>
      <div className="metrics">
        {(quality
          ? [
              ["Overall QA", score ?? "—", "/ 100"],
              ["Scored turns", turns],
              ["Fallbacks", gaps],
              ["Over 3 seconds", slow],
            ]
          : [
              ["Conversations", calls.length],
              ["Average QA", score ?? "—", "/ 100"],
              [
                "Agent latency",
                turns ? Math.round(sum(calls, (c) => c.total_ms) / turns) : "—",
                "ms",
              ],
              ["Open tickets now", open.length],
            ]
        ).map(([label, value, unit]) => (
          <div key={label}>
            <span>{label}</span>
            <strong>
              {value} <small>{unit}</small>
            </strong>
          </div>
        ))}
      </div>
      <div className="analytics">
        <Chart quality={quality} days={days} calls={calls} />
        <section>
          <h2>{quality ? "How scores work" : "Needs attention"}</h2>
          {quality ? (
            <>
              <p>
                Each turn starts at 100. Unclear confirmation scores 75, missing answers 40 and
                workflow errors 30. Replies over three seconds lose 10 points.
              </p>
              <p>
                Review missed references, repeated prompts, lost payment context and missing
                evidence.
              </p>
            </>
          ) : (
            <>
              <button className="listItem" onClick={tickets}>
                <span>Unresolved tickets</span>
                <b>{open.length}</b>
              </button>
              {needs.slice(0, 3).map((c) => (
                <button key={c.call_id} className="listItem" onClick={() => inspect(c)}>
                  <span>
                    {display(c)}
                    <small>
                      {c.flagged} flagged {c.flagged === 1 ? "turn" : "turns"}
                    </small>
                  </span>
                  <ArrowRight />
                </button>
              ))}
              {!needs.length && <p>No flagged interactions in this period.</p>}
            </>
          )}
        </section>
      </div>
      <div className="spread sectionHead">
        <h2>{quality ? "Review queue" : "Recent conversations"}</h2>
        <button onClick={browse}>
          View all <ArrowRight />
        </button>
      </div>
      {list.length ? (
        <div className="table">
          <table>
            <thead>
              <tr>
                {["Customer", "Started", "Turn span", "Channel", "Latest outcome", "QA", ""].map(
                  (t) => (
                    <th key={t}>{t}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {list.slice(0, 8).map((c) => (
                <tr key={c.call_id} onClick={() => inspect(c)}>
                  <td>
                    <code>{display(c)}</code>
                  </td>
                  <td>{stamp(c.started)}</td>
                  <td>
                    {c.turns > 1
                      ? clock(Math.round((+utc(c.updated) - +utc(c.started)) / 1000))
                      : "—"}
                  </td>
                  <td>{c.channel}</td>
                  <td>{c.outcome}</td>
                  <td>
                    {c.qa}/100{quality && <small> ({c.flagged} flagged)</small>}
                  </td>
                  <td>
                    <button onClick={() => inspect(c)}>
                      Review <ArrowRight />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty title={quality ? "No flagged conversations" : "No customer conversations"}>
          {quality
            ? "Calls with QA flags will appear here."
            : "Check the date range and customer access in Company settings."}
        </Empty>
      )}
    </>
  );
}
