import { useCallback, useState, useEffect } from "react";
import { Plus, Search, Trash2 } from "lucide-react";
import { useApi, ErrorNote, problem, Empty, Modal, stamp } from "../../src/components/UI";
type Doc = {
  id: string;
  title: string;
  raw_text: string;
  chunks: number;
  updated: string;
  status: string;
};
type SearchResult = {
  decision: string;
  total_latency_seconds: number;
  threshold: number;
  passages: {
    document_id: string;
    chunk_id: string;
    content: string;
    semantic_score: number | null;
    bm25_score: number | null;
    rrf_score: number;
  }[];
};
function Tester({ base, docs }: { base: string; docs: Doc[] }) {
  const api = useApi(),
    [query, type] = useState(""),
    [busy, lock] = useState(false),
    [error, fail] = useState(""),
    [result, set] = useState<SearchResult>();
  return (
    <>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          lock(true);
          fail("");
          set(undefined);
          try {
            set(await api<SearchResult>(base + "/search", "POST", { query }));
          } catch (e) {
            fail(problem(e));
          } finally {
            lock(false);
          }
        }}
      >
        <label>
          Customer question
          <textarea
            required
            maxLength={500}
            dir="auto"
            rows={3}
            placeholder="How long do returns take?"
            value={query}
            onChange={(e) => type(e.target.value)}
          />
        </label>
        <button disabled={busy || !query.trim()} className="primary">
          <Search />
          {busy ? "Searching…" : "Test search"}
        </button>
      </form>
      <ErrorNote text={error} />
      {result && (
        <>
          <h3>
            {result.decision.replaceAll("_", " ")} · {Math.round(result.total_latency_seconds * 1000)} ms
          </h3>
          {!result.passages.length && (
            <p>
              No passages passed the relevance filter. Check the question or publish a more specific
              policy.
            </p>
          )}
          {result.passages.map((p) => (
            <section className="section" key={p.chunk_id}>
              <strong>{docs.find((d) => d.id === p.document_id)?.title || "Policy"}</strong>
              <p dir="auto">{p.content}</p>
              <small>
                Semantic similarity {p.semantic_score?.toFixed(3) ?? "Unavailable"} · Threshold{" "}
                {result.threshold}
              </small>
              <details>
                <summary>Retrieval diagnostics</summary>BM25 {p.bm25_score ?? "—"} · RRF {p.rrf_score}
                <br />
                <code>{p.chunk_id}</code>
              </details>
            </section>
          ))}
        </>
      )}
    </>
  );
}
const empty = { id: "", title: "", raw_text: "", chunks: 0, updated: "", status: "Draft" };
export default function Documents({
  company,
  notify,
}: {
  company: string;
  notify: (msg: string) => void;
}) {
  const api = useApi(),
    base = "/companies/" + company + "/knowledge";
  const [docs, list] = useState<Doc[]>([]),
    [draft, edit] = useState<Doc>(),
    [busy, lock] = useState(false);
  const [error, fail] = useState(""),
    [query, type] = useState(""),
    [test, open] = useState(false),
    [remove, ask] = useState(false);
  const load = useCallback(
    (signal?: AbortSignal) =>
      api<{ documents: Doc[] }>(base, "GET", undefined, signal).then((data) => {
        if (!signal?.aborted) list(data.documents);
      }),
    [api, base],
  );
  useEffect(() => {
    const c = new AbortController();
    load(c.signal).catch((e) => {
      if (!c.signal.aborted) fail(problem(e));
    });
    return () => c.abort();
  }, [load]);
  async function publish(deleting = false) {
    if (!draft) return;
    lock(true);
    fail("");
    ask(false);
    let saved = false;
    try {
      if (deleting) {
        await api(base + "/" + draft.id, "DELETE");
        edit(undefined);
        notify("Policy deleted");
      } else {
        let item = draft;
        const old = docs.find((d) => d.id === draft.id);
        if (!old || old.raw_text !== draft.raw_text || old.title !== draft.title) {
          const doc = await api<Doc>(
            base + (draft.id ? "/" + draft.id : ""),
            draft.id ? "PUT" : "POST",
            { title: draft.title, raw_text: draft.raw_text },
          );
          item = { ...draft, ...doc, status: "Draft" };
          edit(item);
          saved = true;
        }
        const result = await api<{ chunks_count: number }>(base + "/" + item.id + "/process", "POST");
        edit({ ...item, chunks: result.chunks_count, status: "Indexed" });
        notify("Policy indexed for support");
      }
    } catch (e) {
      fail((saved ? "Saved. Indexing failed. " : "") + problem(e));
    } finally {
      try {
        await load();
      } catch (e) {
        fail(problem(e));
      }
      lock(false);
    }
  }
  const matches = docs.filter((d) => d.title.toLowerCase().includes(query.toLowerCase()));
  return (
    <>
      <div className="pageHeading">
        <h1>Knowledge</h1>
        <div className="row wrap">
          <button className="outline" onClick={() => open(true)}>
            <Search />
            Test knowledge
          </button>
          <button
            className="primary"
            disabled={busy}
            onClick={() => {
              edit(empty);
              fail("");
            }}
          >
            <Plus />
            New policy
          </button>
        </div>
      </div>
      <div className="library">
        <aside>
          <input
            type="search"
            aria-label="Find policy"
            value={query}
            placeholder="Search policies"
            onChange={(e) => type(e.target.value)}
          />
          {matches.map((d) => (
            <button
              key={d.id}
              disabled={busy}
              className="listItem"
              aria-pressed={draft?.id === d.id}
              onClick={() => {
                edit(d);
                fail("");
              }}
            >
              <span>
                <strong dir="auto">{d.title}</strong>
                <small>
                  {d.status} · {d.chunks} chunks · {stamp(d.updated)}
                </small>
                <small dir="auto" className="preview">
                  {d.raw_text.slice(0, 130)}
                </small>
              </span>
            </button>
          ))}
          {!matches.length && (
            <p>{query ? "No matching policies" : "Your company policies will appear here."}</p>
          )}
        </aside>
        <section>
          <ErrorNote text={error} />
          {draft ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void publish();
              }}
            >
              <div className="spread">
                <h2>{draft.id ? "Edit policy" : "New policy"}</h2>
                {draft.id && (
                  <button
                    disabled={busy}
                    className="destructive"
                    type="button"
                    onClick={() => ask(true)}
                  >
                    <Trash2 />
                    Delete
                  </button>
                )}
              </div>
              <label>
                Document title
                <input
                  required
                  dir="auto"
                  maxLength={200}
                  disabled={busy}
                  value={draft.title}
                  onChange={(e) => edit({ ...draft, title: e.target.value })}
                />
              </label>
              <label>
                Policy text
                <textarea
                  required
                  dir="auto"
                  rows={13}
                  maxLength={50000}
                  value={draft.raw_text}
                  disabled={busy}
                  onChange={(e) => edit({ ...draft, raw_text: e.target.value })}
                />
              </label>
              <small>
                Use only customer-facing information. Publishing makes this policy searchable in text and
                voice.
              </small>
              <div className="row">
                <button
                  className="primary"
                  disabled={busy || !draft.title.trim() || !draft.raw_text.trim()}
                >
                  {busy
                    ? "Indexing…"
                    : docs.some(
                          (d) =>
                            d.status === "Indexed" &&
                            d.id === draft.id &&
                            d.raw_text === draft.raw_text &&
                            d.title === draft.title,
                        )
                      ? "Reprocess"
                      : "Save and publish"}
                </button>
                <button type="button" disabled={busy} onClick={() => edit(undefined)}>
                  Close
                </button>
              </div>
              {busy && <progress aria-label="Processing policy" />}
            </form>
          ) : (
            <Empty title={docs.length ? "Select a policy" : "Publish your first policy"}>
              Start with hours, delivery times or returns. Test retrieval before connecting customers.
            </Empty>
          )}
        </section>
      </div>
      {test && (
        <Modal drawer title="Test knowledge" close={() => open(false)}>
          <Tester base={base} docs={docs} />
        </Modal>
      )}
      {remove && (
        <Modal title="Delete this policy?" close={() => ask(false)}>
          <p>“{draft?.title}” and its indexed chunks will be removed permanently.</p>
          <div className="row">
            <button onClick={() => ask(false)}>Cancel</button>
            <button className="danger" onClick={() => publish(true)}>
              Delete policy
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
