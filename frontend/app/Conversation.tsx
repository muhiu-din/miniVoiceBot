"use client";
import dynamic from "next/dynamic";
import { UserButton } from "@clerk/nextjs";
import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  History,
  Mic,
  SquarePen,
  Package,
  Ticket,
  Undo2,
  MessageCircleWarning,
  Keyboard,
} from "lucide-react";
import {
  Brand,
  Theme,
  Modal,
  ErrorNote,
  CopyText,
  useApi,
  problem,
  stamp,
  utc,
  Empty,
} from "../src/components/UI";
import { Transcript, type Line } from "../src/components/Transcript";
import type { Company } from "./desk/types";
const Voice = dynamic(() => import("./Voice"), {
  ssr: false,
  loading: () => <div className="loading">Connecting audio…</div>,
});
type Pair = { question: string; answer: string; created: string; pending: string | null };
type Recent = { id: string; question: string; created: string };
const examples = [
  { title: "Track an order", query: "Where is my order?", Icon: Package },
  { title: "Check a ticket", query: "What is my ticket status?", Icon: Ticket },
  { title: "Return policy", query: "What is the return policy?", Icon: Undo2 },
  { title: "Create a ticket", query: "Create a support ticket", Icon: MessageCircleWarning },
];
const historyLines = (rows: Pair[]): Line[] =>
  rows.flatMap((r) => [
    { role: "user", text: r.question, at: utc(r.created).getTime() },
    { role: "assistant", text: r.answer, at: utc(r.created).getTime(), pending: r.pending },
  ]);
export default function Conversation({
  company,
  code,
  options,
}: {
  company: Company;
  code: string;
  options: Company[];
}) {
  const api = useApi(),
    base = "/support/" + company.id + "/conversations";
  const [id, assign] = useState(""),
    [lines, show] = useState<Line[]>([]),
    [query, type] = useState("");
  const [voice, speak] = useState(false),
    [busy, lock] = useState(false),
    [error, fail] = useState("");
  const [editing, edit] = useState(false),
    [recent, list] = useState<Recent[] | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const pending = lines.at(-1)?.pending;
  useEffect(() => {
    const el = input.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(145, el.scrollHeight) + "px";
    }
  }, [query, voice]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    lock(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(problem(e));
    } finally {
      lock(false);
    }
  }
  function send(text: string) {
    if (busy || !text.trim()) return;
    const old = lines;
    const q = editing ? "Correct: " + text.trim() : text.trim();
    void run(async () => {
      const optimistic: Line = { role: "user", text: q, at: Date.now() };
      show([...old, optimistic]);
      type("");
      try {
        const result = await api<Pair & { call_id: string }>("/support/turn", "POST", {
          company: company.id,
          call_id: id || null,
          query: q,
        });
        assign(result.call_id);
        edit(false);
        show([
          ...old,
          optimistic,
          {
            role: "assistant",
            text: result.answer,
            at: utc(result.created).getTime(),
            pending: result.pending,
          },
        ]);
      } catch (e) {
        type(text);
        show(old);
        throw e;
      }
    });
  }
  function openVoice() {
    void run(async () => {
      if (!id) assign((await api<{ call_id: string }>(base, "POST")).call_id);
      speak(true);
    });
  }
  function resume(call: string) {
    list(null);
    speak(false);
    edit(false);
    void run(async () => {
      const rows = await api<Pair[]>(base + "/" + call);
      assign(call);
      show(historyLines(rows));
      type("");
    });
  }
  return (
    <div className="customer">
      <header className="top">
        <div className="row">
          <Brand />
          <span className="separator" />
          {options.length > 1 && !voice ? (
            <select
              aria-label="Contact company"
              disabled={busy}
              style={{ maxWidth: "30vw" }}
              value={company.id}
              onChange={async (e) => {
                lock(true);
                try {
                  await api("/support/destination/" + e.target.value, "PUT");
                  location.reload();
                } catch (err) {
                  fail(problem(err));
                  lock(false);
                }
              }}
            >
              {options.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.id.slice(-8)})
                </option>
              ))}
            </select>
          ) : (
            <strong className="ellipsis">{company.name}</strong>
          )}
        </div>
        <div className="row">
          {!voice && (
            <>
              <button
                title="Conversation history"
                aria-label="Conversation history"
                disabled={busy}
                onClick={() => run(async () => list(await api<Recent[]>(base)))}
              >
                <History />
                <span className="wide">History</span>
              </button>
              <button
                title="New conversation"
                aria-label="New conversation"
                disabled={busy || !id}
                onClick={() => {
                  assign("");
                  show([]);
                  type("");
                  edit(false);
                  fail("");
                }}
              >
                <SquarePen />
                <span className="wide">New</span>
              </button>
            </>
          )}
          <Theme />
          <UserButton />
        </div>
      </header>
      {voice ? (
        <Voice call={id} company={company.id} lines={lines} end={() => resume(id)} />
      ) : (
        <main className="chat">
          <div className="spread">
            <div className="row">
              <strong>Support</strong>
              <span className="small">AI agent</span>
            </div>
            <button disabled={busy || editing} onClick={openVoice}>
              <Mic />
              Switch to voice
            </button>
          </div>
          {lines.length ? (
            <Transcript key={id || "first"} lines={lines} busy={busy} />
          ) : (
            <div className="greeting">
              <p>{company.name} support</p>
              <h1>How can we help?</h1>
              <div className="choices">
                {examples.map(({ Icon, title, query }) => (
                  <button disabled={busy} key={title} onClick={() => send(query)}>
                    <Icon />
                    {title}
                  </button>
                ))}
              </div>
            </div>
          )}
          <ErrorNote text={error} />
          {pending && !busy && !editing ? (
            <section className="confirm">
              <h3>Submit this support ticket?</h3>
              <p dir="auto">{pending}</p>
              <div className="row wrap">
                <button className="primary" onClick={() => send("Yes")}>
                  Submit ticket
                </button>
                <button
                  onClick={() => {
                    edit(true);
                    type(pending);
                    requestAnimationFrame(() => input.current?.focus());
                  }}
                >
                  Edit
                </button>
                <button onClick={() => send("Cancel")}>Cancel</button>
              </div>
            </section>
          ) : (
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send(query);
              }}
            >
              <textarea
                ref={input}
                dir="auto"
                rows={1}
                disabled={busy}
                placeholder={editing ? "Correct your complaint…" : "Write a message…"}
                aria-label="Message"
                maxLength={editing ? 491 : 500}
                value={query}
                onChange={(e) => type(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault();
                    send(query);
                  }
                }}
              />
              <div className="spread">
                {editing ? (
                  <button
                    type="button"
                    onClick={() => {
                      edit(false);
                      type("");
                    }}
                  >
                    Keep original
                  </button>
                ) : (
                  <span className="small">
                    <Keyboard /> Shift + Enter for a new line
                  </span>
                )}
                <button
                  className="primary"
                  aria-label={editing ? "Review correction" : "Send message"}
                  disabled={!query.trim() || busy}
                >
                  {editing ? "Review" : null}
                  <ArrowUp />
                </button>
              </div>
            </form>
          )}
        </main>
      )}
      <footer>
        <span>Transcripts are saved for support and quality review.</span>
        <div className="row">
          Customer code <code>{code}</code>
          <CopyText text={code} />
        </div>
      </footer>
      {recent && (
        <Modal drawer title="Your conversations" close={() => list(null)}>
          {!recent.length ? (
            <Empty title="No conversations yet">Your first message starts a private thread.</Empty>
          ) : (
            recent.map((c) => (
              <button key={c.id} className="listItem" onClick={() => resume(c.id)}>
                <span dir="auto" className="ellipsis">
                  {c.question}
                </span>
                <time>{stamp(c.created)}</time>
              </button>
            ))
          )}
        </Modal>
      )}
    </div>
  );
}
