import { useState } from "react";
import { ArrowUpDown, Plus } from "lucide-react";
import { type Desk, type Entry, type Call } from "./types";
import { Modal, CopyText, useApi, ErrorNote, problem, stamp, Empty } from "../../src/components/UI";
type Props = {
  tickets: boolean;
  data: Desk;
  base: string;
  refresh: () => Promise<void>;
  inspect: (c: Call) => void;
  notify: (s: string) => void;
};
export default function Records({ tickets, data, base, refresh, inspect, notify }: Props) {
  const api = useApi();
  const [entry, edit] = useState<Entry>(),
    [adding, add] = useState(false),
    [busy, lock] = useState(false),
    [error, fail] = useState("");
  const [query, type] = useState(""),
    [status, filter] = useState(""),
    [desc, sort] = useState(false),
    [page, show] = useState(0);
  const items = data.records.filter((r) => r.ref.startsWith("TKT-") === tickets);
  const rows = items
    .filter(
      (r) =>
        (!status || status === r.status) &&
        [r.ref, r.detail, r.customer, r.status].join(" ").toLowerCase().includes(query.toLowerCase()),
    )
    .sort((a, b) => (desc ? -1 : 1) * a.ref.localeCompare(b.ref, undefined, { numeric: true }));
  const origin = data.calls.find((c) => c.call_id === entry?.origin);
  const label = tickets ? "ticket" : "order";
  async function save() {
    if (!entry) return;
    if (adding && items.some((r) => r.ref === entry.ref)) {
      fail("That reference already exists. Open it from the list.");
      return;
    }
    lock(true);
    fail("");
    try {
      const { ref, customer, status, detail } = entry;
      await api(base + "/records", "PUT", { ref, customer, status, detail });
      await refresh();
      edit(undefined);
      show(0);
      filter("");
      type("");
      notify(ref + " saved");
    } catch (e) {
      fail(problem(e));
    } finally {
      lock(false);
    }
  }
  return (
    <>
      <div className="pageHeading">
        <h1>{tickets ? "Tickets" : "Orders"}</h1>
        <button
          className="primary"
          onClick={() => {
            add(true);
            fail("");
            edit({
              ref: tickets ? "TKT-" : "",
              customer: null,
              status: tickets ? "Open" : "Processing",
              detail: "",
            });
          }}
        >
          <Plus />
          New {label}
        </button>
      </div>
      <div className="tools">
        <input
          type="search"
          aria-label="Search records"
          placeholder="Search reference, customer or details"
          value={query}
          onChange={(e) => {
            type(e.target.value);
            show(0);
          }}
        />
        <button className="outline mobileOnly" onClick={() => sort(!desc)}>
          <ArrowUpDown />
          Reference
        </button>
        <select
          aria-label="Filter status"
          value={status}
          onChange={(e) => {
            filter(e.target.value);
            show(0);
          }}
        >
          <option value="">All statuses</option>
          {[...new Set(items.map((r) => r.status))].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      {rows.length ? (
        <div className="table records">
          <table>
            <thead>
              <tr>
                <th>
                  <button onClick={() => sort(!desc)}>
                    Reference
                    <ArrowUpDown />
                  </button>
                </th>
                <th>Customer</th>
                <th>Status</th>
                <th>{tickets ? "Issue" : "Delivery details"}</th>
                <th>Created</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.slice(page * 12, page * 12 + 12).map((r) => (
                <tr key={r.ref}>
                  <td>
                    <code>{r.ref}</code>
                    <CopyText text={r.ref} />
                  </td>
                  <td>{r.customer || "Unassigned"}</td>
                  <td>
                    <span className="status">{r.status}</span>
                  </td>
                  <td className="clip" dir="auto">
                    {r.detail || "—"}
                  </td>
                  <td>{r.created ? stamp(r.created) : "—"}</td>
                  <td>
                    <button
                      onClick={() => {
                        add(false);
                        fail("");
                        edit(r);
                      }}
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length > 12 && (
            <div className="spread">
              <button disabled={!page} onClick={() => show(page - 1)}>
                Previous
              </button>
              {page + 1} / {Math.ceil(rows.length / 12)}
              <button disabled={(page + 1) * 12 >= rows.length} onClick={() => show(page + 1)}>
                Next
              </button>
            </div>
          )}
        </div>
      ) : (
        <Empty title={items.length ? "No matching records" : "No " + label + "s yet"}>
          {items.length
            ? "Change your search or filters."
            : tickets
              ? "Confirmed complaints appear here automatically."
              : "Add an order using the customer code from a conversation."}
        </Empty>
      )}
      {entry && (
        <Modal
          drawer
          title={adding ? "New " + label : entry.ref}
          close={() => {
            if (!busy) edit(undefined);
          }}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void save();
            }}
          >
            <label>
              Reference
              <input
                disabled={!adding}
                required
                value={entry.ref}
                placeholder={tickets ? "TKT-123" : "1002"}
                pattern={tickets ? "TKT-[A-Z0-9]{1,32}" : "[0-9]{1,32}"}
                onChange={(e) => edit({ ...entry, ref: e.target.value.toUpperCase() })}
              />
            </label>
            <label>
              Customer code
              <input
                required
                disabled={!adding && !!items.find((r) => r.ref === entry.ref)?.customer}
                pattern="C-[A-F0-9]{12}"
                value={entry.customer || ""}
                placeholder="C-123456789ABC"
                onChange={(e) => edit({ ...entry, customer: e.target.value.trim().toUpperCase() })}
              />
            </label>
            <small>Only the assigned customer can look this up. Confirm the code before saving.</small>
            <label>
              Status
              <input
                required
                maxLength={80}
                list="states"
                value={entry.status}
                onChange={(e) => edit({ ...entry, status: e.target.value })}
              />
            </label>
            <datalist id="states">
              {(tickets
                ? ["Open", "Under review", "Resolved", "Closed"]
                : ["Processing", "Dispatched", "Delivered", "Cancelled"]
              ).map((s) => (
                <option key={s}>{s}</option>
              ))}
            </datalist>
            <label>
              {tickets ? "Issue and reply" : "Delivery details"} · visible to customer
              <textarea
                dir="auto"
                rows={6}
                maxLength={500}
                value={entry.detail}
                onChange={(e) => edit({ ...entry, detail: e.target.value })}
              />
            </label>
            {origin && (
              <button type="button" onClick={() => inspect(origin)}>
                Open original conversation
              </button>
            )}
            <ErrorNote text={error} />
            <button className="primary" disabled={busy}>
              Save {label}
            </button>
          </form>
        </Modal>
      )}
    </>
  );
}
