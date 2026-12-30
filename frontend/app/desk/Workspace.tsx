"use client";
import { UserButton } from "@clerk/nextjs";
import { useEffect, useRef, useState, useCallback } from "react";
import dynamic from "next/dynamic";
import {
  Plus,
  LayoutDashboard,
  MessagesSquare,
  ChartNoAxesCombined,
  Ticket,
  Package,
  BookOpen,
  Settings2,
  PanelLeft,
  Search,
  RefreshCw,
  Menu,
  ArrowRight,
  Check,
} from "lucide-react";
import { Brand, Theme, Modal, ErrorNote, useApi, problem } from "../../src/components/UI";
import type { Owner, Desk, Call } from "./types";
import { unresolved } from "./types";
import Analytics from "./Analytics";
const Review = dynamic(() => import("./Review"));
const Records = dynamic(() => import("./Records"));
const Documents = dynamic(() => import("./Documents"));
const pages = [
  ["Overview", LayoutDashboard],
  ["Conversations", MessagesSquare],
  ["Quality assurance", ChartNoAxesCombined],
  ["Tickets", Ticket],
  ["Orders", Package],
  ["Knowledge", BookOpen],
  ["Company settings", Settings2],
] as const;
type Page = (typeof pages)[number][0];
export default function Workspace({ account }: { account: Owner }) {
  const api = useApi();
  const [companies, setCompanies] = useState(account.companies);
  const [adding, add] = useState(false);
  const [newName, setName] = useState("");
  const [addError, setAddError] = useState("");
  const [active, publish] = useState(account.active),
    [company, choose] = useState(account.active || account.companies[0].id);
  const [page, select] = useState<Page>("Overview"),
    [selected, review] = useState<Call | null>(null);
  const [data, load] = useState<Desk>(),
    [busy, lock] = useState(false),
    [error, fail] = useState("");
  const [compact, collapse] = useState(false),
    [menu, open] = useState(false),
    [palette, search] = useState(false),
    [filter, type] = useState("");
  const [confirm, ask] = useState(false),
    [notice, notify] = useState("");
  const name = companies.find((c) => c.id === company)!.name;
  const live = companies.find((c) => c.id === active);
  const path = "/companies/" + company + "/desk";
  const controller = useRef<AbortController | null>(null);
  const refresh = useCallback(() => {
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    return api<Desk>(path, "GET", undefined, abort.signal)
      .then((next) => {
        if (!abort.signal.aborted) {
          load(next);
          fail("");
        }
      })
      .catch((e) => {
        if (!abort.signal.aborted) fail(problem(e));
      });
  }, [api, path]);
  useEffect(() => {
    void refresh();
    return () => controller.current?.abort();
  }, [refresh]);
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === "k" &&
        !document.querySelector("dialog[open]")
      ) {
        e.preventDefault();
        search(true);
        type("");
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const id = setTimeout(() => notify(""), 3600);
    return () => clearTimeout(id);
  }, [notice]);
  function go(label: Page, call: Call | null = null) {
    notify("");
    select(label);
    review(call);
    open(false);
    search(false);
    type("");
    if (label !== page) void refresh();
  }
  function inspect(c: Call) {
    go("Conversations", c);
  }
  async function activate() {
    lock(true);
    fail("");
    try {
      const res = await api<{ active: string | null }>(
        path + "/activate",
        active === company ? "DELETE" : "PUT",
      );
      publish(res.active);
      notify(res.active ? "Customer access enabled" : "Support is offline");
    } catch (e) {
      fail(problem(e));
    } finally {
      lock(false);
      ask(false);
    }
  }
  const sidebar = (
    <>
      <div className="sideHead">
        <Brand />
      </div>
      <label className="companyPick" title={name}>
        <span>{name[0]}</span>
        <select
          aria-label="Manage company"
          disabled={busy || companies.length === 1}
          value={company}
          onChange={(e) => {
            controller.current?.abort();
            load(undefined);
            choose(e.target.value);
            select("Overview");
            review(null);
            open(false);
            fail("");
            notify("");
          }}
        >
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      <nav aria-label="Owner tools">
        {pages.map(([label, Icon]) => (
          <button
            key={label}
            title={label}
            aria-label={label}
            aria-current={label === page ? "page" : undefined}
            onClick={() => go(label)}
          >
            <Icon />
            <span>{label}</span>
            {label === "Tickets" && data && data.records.some(unresolved) && (
              <small>{data.records.filter(unresolved).length}</small>
            )}
          </button>
        ))}
      </nav>
      <div className="sideFoot">
        <UserButton />
        <span>Owner account</span>
        <Theme />
      </div>
    </>
  );
  return (
    <div className={"owner" + (compact ? " compact" : "")}>
      <aside className="side">{sidebar}</aside>
      {menu && (
        <Modal drawer title="Navigation" close={() => open(false)}>
          <div className="side mobileNav">{sidebar}</div>
        </Modal>
      )}
      <div className="mainArea">
        <header className="top">
          <div className="row">
            <button
              className="icon desktopOnly"
              title="Toggle sidebar"
              aria-label="Toggle sidebar"
              onClick={() => collapse(!compact)}
            >
              <PanelLeft />
            </button>
            <button
              className="icon mobileOnly"
              aria-label="Open navigation"
              onClick={() => open(true)}
            >
              <Menu />
            </button>
            <span className="muted wide ellipsis">{name}</span>
            <span className="muted wide">/</span>
            <strong>{page}</strong>
          </div>
          <div className="row">
            <button
              className="outline"
              aria-label="Add company"
              title="Add company"
              disabled={busy}
              onClick={() => {
                setName("");
                setAddError("");
                add(true);
              }}
            >
              <Plus />
              <span className="wide">Add company</span>
            </button>
            <button aria-label="Search workspace" onClick={() => search(true)}>
              <Search />
              <span className="wide">Search</span>
              <kbd>Ctrl K</kbd>
            </button>
            <button
              aria-label="Refresh data"
              className="icon"
              disabled={busy}
              onClick={() => {
                lock(true);
                refresh().finally(() => lock(false));
              }}
            >
              <RefreshCw className={busy ? "spin" : ""} />
            </button>
          </div>
        </header>
        <main key={company + page} className="work">
          <ErrorNote text={error} />
          {!data && !error && (
            <div role="status" className="skeleton">
              Loading workspace…
            </div>
          )}
          {data && page === "Overview" && active !== company && (
            <div className="setup">
              <div>
                <strong>Open support for {name}</strong>
                <p>
                  {live
                    ? "Customers currently reach " + live.name + "."
                    : "Add your public policies, then connect customers."}
                </p>
              </div>
              <div className="row wrap">
                <button className="outline" onClick={() => go("Knowledge")}>
                  Add policy
                </button>
                <button className="primary" onClick={() => ask(true)}>
                  Connect customers <ArrowRight />
                </button>
              </div>
            </div>
          )}
          {data && (
            <>
              {(page === "Overview" || page === "Quality assurance") && (
                <Analytics
                  data={data}
                  quality={page === "Quality assurance"}
                  inspect={inspect}
                  tickets={() => go("Tickets")}
                  browse={() => go("Conversations")}
                />
              )}
              {page === "Conversations" && (
                <Review
                  key={selected?.call_id}
                  base={path}
                  calls={data.calls}
                  initial={selected}
                  company={name}
                />
              )}
              {(page === "Orders" || page === "Tickets") && (
                <Records
                  tickets={page === "Tickets"}
                  data={data}
                  base={path}
                  refresh={refresh}
                  inspect={inspect}
                  notify={notify}
                />
              )}
              {page === "Knowledge" && <Documents company={company} notify={notify} />}
              {page === "Company settings" && (
                <div className="settings">
                  <h1>Company settings</h1>
                  <div className="section">
                    <h2>{name}</h2>
                    <p>
                      Owner access · {data.records.length} records · {data.calls.length}{" "}
                      conversations
                    </p>
                  </div>
                  <div className="section">
                    <h2>Customer access</h2>
                    <p>
                      {live
                        ? "Customers currently reach " + live.name + "."
                        : "Support is offline. Customers see a waiting page."}
                    </p>
                    <p>
                      Connect one company per owner account. Switching leaves all conversations and
                      customer codes with their original company.
                    </p>
                    <button
                      className={company === active ? "outline" : "primary"}
                      onClick={() => ask(true)}
                    >
                      {company === active ? "Take support offline" : "Connect " + name}
                    </button>
                  </div>
                  <div className="section">
                    <h2>Customer identification</h2>
                    <p>
                      Customers sign in at the same address. Use their company-specific code when
                      assigning orders. Tickets created in chat are linked automatically.
                    </p>
                    <button className="outline" onClick={() => go("Knowledge")}>
                      Manage knowledge <ArrowRight />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </main>
      </div>
      {adding && (
        <Modal
          title="Add company"
          close={() => {
            if (!busy) add(false);
          }}
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              lock(true);
              try {
                const created = await api<Owner["companies"][number]>("/companies/add", "POST", {
                  name: newName.trim(),
                });
                controller.current?.abort();
                load(undefined);
                setCompanies((current) => [...current, created]);
                choose(created.id);
                go("Overview");
                add(false);
                notify("Company created. Add knowledge before connecting customers.");
              } catch (e) {
                setAddError(problem(e));
              } finally {
                lock(false);
              }
            }}
          >
            <p>
              Each company has its own knowledge, orders, tickets and analytics. Your live support
              stays unchanged.
            </p>
            <label>
              Company name
              <input
                required
                maxLength={120}
                value={newName}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            <ErrorNote text={addError} />
            <button className="primary" disabled={busy || !newName.trim()}>
              Create company
            </button>
          </form>
        </Modal>
      )}
      {confirm && (
        <Modal
          title={active === company ? "Take support offline?" : "Connect " + name + "?"}
          close={() => {
            if (!busy) ask(false);
          }}
        >
          <p>
            {active === company
              ? "Customers will lose access until you reconnect a company."
              : live
                ? "This replaces " + live.name + " for your customers. They will need to refresh."
                : "Signed-in customers will be able to ask about this company’s published policies."}
          </p>
          <div className="row">
            <button
              disabled={busy}
              className={active === company ? "danger" : "primary"}
              onClick={activate}
            >
              {active === company ? "Take offline" : "Connect customers"}
            </button>
            <button disabled={busy} onClick={() => ask(false)}>
              Cancel
            </button>
          </div>
        </Modal>
      )}
      {palette && (
        <Modal
          title="Search workspace"
          close={() => {
            search(false);
            type("");
          }}
        >
          <input
            autoFocus
            aria-label="Search"
            placeholder="Go to a page or find a customer code…"
            value={filter}
            onChange={(e) => type(e.target.value)}
          />
          <div className="commands">
            {pages
              .filter(([label]) => label.toLowerCase().includes(filter.toLowerCase()))
              .map(([label, Icon]) => (
                <button key={label} onClick={() => go(label)}>
                  <Icon />
                  {label}
                </button>
              ))}
            {filter &&
              data?.calls
                .filter((c) =>
                  (c.call_id + " " + c.customer).toLowerCase().includes(filter.toLowerCase()),
                )
                .slice(0, 6)
                .map((c) => (
                  <button key={c.call_id} onClick={() => inspect(c)}>
                    <MessagesSquare />
                    {c.customer || "Owner"} · {c.updated}
                  </button>
                ))}
          </div>
        </Modal>
      )}
      {notice && (
        <div role="status" className="toast">
          <Check />
          {notice}
        </div>
      )}
    </div>
  );
}
