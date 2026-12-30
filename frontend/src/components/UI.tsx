"use client";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useAuth } from "@clerk/nextjs";
import { Check, Copy, Monitor, Moon, Sun, X } from "lucide-react";
import { request } from "../lib/api";
import LogoMark from "./LogoMark";

export function useApi() {
  const { getToken } = useAuth();
  return useCallback(
    async <T,>(path: string, method = "GET", data?: unknown, signal?: AbortSignal) => {
      const token = await getToken();
      if (!token) throw Error("Sign in to reconnect.");
      return request<T>(path, token, {
        method,
        body: data === undefined ? undefined : JSON.stringify(data),
        signal,
      });
    },
    [getToken],
  );
}
export const problem = (e: unknown) =>
  e instanceof Error ? e.message : "Something went wrong. Please try again.";
export function Brand() {
  return (
    <span className="brand">
      <LogoMark />
      <span>CSRvoiceBot</span>
    </span>
  );
}
export function Theme() {
  const [mode, set] = useState("system");
  useEffect(() => {
    const id = requestAnimationFrame(() => set(document.documentElement.dataset.theme || "system"));
    return () => cancelAnimationFrame(id);
  }, []);
  const Icon = mode === "system" ? Monitor : mode === "light" ? Sun : Moon;
  return (
    <label className="icon theme" title={"Theme: " + mode}>
      <Icon />
      <select
        aria-label="Theme"
        value={mode}
        onChange={(e) => {
          const t = e.target.value;
          set(t);
          document.documentElement.dataset.theme = t;
          try {
            localStorage.setItem("mvb-theme", t);
          } catch {}
        }}
      >
        <option value="system">System theme</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  );
}
export function Modal({
  title,
  close,
  children,
  drawer = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  drawer?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={drawer ? "drawer" : ""}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="modalBody">
        <div className="spread">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function CopyText({ text }: { text: string }) {
  const [state, change] = useState("Copy");
  const timer = useRef<number>(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <button
      className="icon copy"
      aria-label={state}
      title={state}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          change("Copied");
        } catch {
          change("Select text to copy");
        }
        clearTimeout(timer.current);
        timer.current = window.setTimeout(() => change("Copy"), 1800);
      }}
    >
      {state === "Copied" ? <Check /> : <Copy />}
      {state !== "Copy" && (
        <span role="status" className="tip">
          {state}
        </span>
      )}
    </button>
  );
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function ErrorNote({ text }: { text: string }) {
  return text ? (
    <p className="error" role="alert">
      {text}
    </p>
  ) : null;
}
export function utc(s: string) {
  return new Date(s.replace(" ", "T") + "Z");
}
export const stamp = (s: string) =>
  utc(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export const clock = (seconds: number) =>
  [Math.floor(seconds / 60), seconds % 60].map((n) => String(n).padStart(2, "0")).join(":");
