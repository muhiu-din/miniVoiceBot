"use client";
import { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { SignInButton, SignUpButton, useAuth, UserButton } from "@clerk/nextjs";
import { ArrowRight, RefreshCw, Building2, Headphones } from "lucide-react";
import { Brand, Theme, ErrorNote, useApi, problem } from "../src/components/UI";
import LogoMark from "../src/components/LogoMark";
import { VoiceVisualizer } from "../src/components/VoiceVisualizer";
import type { Owner, Company } from "./desk/types";

const Workspace = dynamic(() => import("./desk/Workspace"), { loading: Loading });
const Conversation = dynamic(() => import("./Conversation"), { loading: Loading });
type Profile =
  | Owner
  | { role: "setup" }
  | { role: "choose" }
  | {
      role: "customer";
      company: { id: string; name: string } | null;
      options: Company[];
      code: string;
    };
function Loading() {
  return (
    <div className="loading" role="status">
      <LogoMark size={42} />
      Opening support…
    </div>
  );
}
function Welcome({
  signed = false,
  choose = false,
  options = [],
  error = "",
}: {
  signed?: boolean;
  choose?: boolean;
  options?: Company[];
  error?: string;
}) {
  const api = useApi();
  const [companyMode, selectCompany] = useState(false);
  const [name, set] = useState("");
  const [busy, lock] = useState(false);
  const [failure, fail] = useState("");
  async function submit(path: string, body?: object) {
    lock(true);
    fail("");
    try {
      await api(path, body ? "POST" : "PUT", body);
      location.reload();
    } catch (e) {
      fail(problem(e));
      lock(false);
    }
  }
  return (
    <div className="welcome">
      <header className="top">
        <Brand />
        <div className="row">
          <Theme />
          {signed && <UserButton />}
        </div>
      </header>
      <main>
        <div className="intro">
          <LogoMark size={58} />
          <h1>
            {error ? (
              "Unable to connect"
            ) : choose ? (
              companyMode ? (
                "Your first company"
              ) : (
                "Choose an account"
              )
            ) : options.length ? (
              "Choose a company"
            ) : signed ? (
              "Support is offline"
            ) : (
              <>
                How can we <br />
                help <em>today?</em>
              </>
            )}
          </h1>
          {error ? (
            <ErrorNote text={error} />
          ) : choose ? (
            <p>
              {companyMode
                ? "Create a private workspace. You can add more companies later."
                : "Choose how you will use CSRvoiceBot. This choice stays with your sign-in."}
            </p>
          ) : options.length ? (
            <p>
              Select the business you want to contact. Each has its own private conversation
              history.
            </p>
          ) : signed ? (
            <p>
              Your account is ready. Once the business owner connects their support service, this
              page will open your private conversation.
            </p>
          ) : (
            <p>
              Track a delivery, check a policy or report a problem. Type or speak in the same
              conversation.
            </p>
          )}
          {choose && !companyMode ? (
            <div className="accountChoices">
              <button
                className="outline"
                disabled={busy}
                onClick={() => submit("/support/account", { role: "customer" })}
              >
                <Headphones />
                <span>
                  Customer account<small>Talk to support, track orders and open tickets.</small>
                </span>
                <ArrowRight />
              </button>
              <button className="outline" disabled={busy} onClick={() => selectCompany(true)}>
                <Building2 />
                <span>
                  Company account<small>Manage companies, policies, tickets and quality.</small>
                </span>
                <ArrowRight />
              </button>
            </div>
          ) : options.length ? (
            <div className="accountChoices">
              {options.map((c) => (
                <button
                  key={c.id}
                  className="outline"
                  disabled={busy}
                  onClick={() => submit("/support/destination/" + c.id)}
                >
                  <Building2 />
                  <span>
                    {c.name}
                    <small>Support ID {c.id.slice(-8)}</small>
                  </span>
                  <ArrowRight />
                </button>
              ))}
            </div>
          ) : companyMode ? (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                lock(true);
                try {
                  await api("/support/account", "POST", { role: "company", name });
                  location.reload();
                } catch (e) {
                  fail(problem(e));
                  lock(false);
                }
              }}
            >
              <label>
                Company name
                <input
                  required
                  maxLength={120}
                  value={name}
                  onChange={(e) => set(e.target.value)}
                />
              </label>
              <button className="primary" disabled={busy}>
                Create workspace <ArrowRight />
              </button>
              {choose && (
                <button type="button" disabled={busy} onClick={() => selectCompany(false)}>
                  Back
                </button>
              )}
            </form>
          ) : signed ? (
            <button className="outline" onClick={() => location.reload()}>
              <RefreshCw />
              Try again
            </button>
          ) : (
            <div className="row wrap">
              <SignInButton mode="modal">
                <button className="primary">
                  Sign in <ArrowRight />
                </button>
              </SignInButton>
              <SignUpButton mode="modal">
                <button className="outline">Create account</button>
              </SignUpButton>
            </div>
          )}
          <ErrorNote text={failure} />
        </div>
        <div className="soundprint" aria-hidden="true">
          <VoiceVisualizer status="print" />
          <div className="spread mono">
            <span>01 / Voice</span>
            <span>02 / Text</span>
          </div>
        </div>
      </main>
      <footer>
        CSRvoiceBot <span>English · اردو · Roman Urdu</span>
      </footer>
    </div>
  );
}
function Portal() {
  const api = useApi();
  const [profile, set] = useState<Profile>();
  const [failure, fail] = useState("");
  useEffect(() => {
    const c = new AbortController();
    api<Profile>("/support", "GET", undefined, c.signal)
      .then(set)
      .catch((e) => {
        if (!c.signal.aborted) fail(problem(e));
      });
    return () => c.abort();
  }, [api]);
  if (failure) return <Welcome signed error={failure} />;
  if (!profile) return <Loading />;
  if (profile.role === "owner") return <Workspace account={profile} />;
  if (profile.role === "choose" || profile.role === "setup") return <Welcome signed choose />;
  return profile.company ? (
    <Conversation company={profile.company} code={profile.code} options={profile.options} />
  ) : (
    <Welcome signed options={profile.options} />
  );
}
export default function Home() {
  const { isLoaded, isSignedIn, userId } = useAuth();
  return !isLoaded ? <Loading /> : isSignedIn ? <Portal key={userId} /> : <Welcome />;
}
