"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowDown } from "lucide-react";
import { CopyText } from "./UI";

export type Line = { role: "user" | "assistant"; text: string; at?: number; pending?: string | null };
export function Message({ line, customer = "You" }: { line: Line; customer?: string }) {
  return (
    <article className={"message " + line.role}>
      <div className="row">
        <strong>{line.role === "user" ? customer : "Support agent"}</strong>
        {line.at && (
          <time dateTime={new Date(line.at).toISOString()}>
            {new Date(line.at).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}
          </time>
        )}
        <CopyText text={line.text} />
      </div>
      <p dir="auto">{line.text}</p>
    </article>
  );
}
export function Transcript({
  lines,
  busy = false,
  talking = false,
}: {
  lines: Line[];
  busy?: boolean;
  talking?: boolean;
}) {
  const scroll = useRef<HTMLDivElement>(null),
    follow = useRef(true);
  const [jump, set] = useState(false);
  useEffect(() => {
    const box = scroll.current;
    if (box && follow.current) box.scrollTop = box.scrollHeight;
  }, [lines, busy]);
  return (
    <div className="logPane">
      <div
        className="log"
        ref={scroll}
        role="log"
        aria-label="Conversation"
        aria-relevant="additions"
        onScroll={(e) => {
          const el = e.currentTarget;
          follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 45;
          set(!follow.current);
        }}
      >
        {lines.map((line, i) => (
          <div className={talking && i === lines.length - 1 ? "currentLine" : ""} key={i}>
            <Message line={line} />
          </div>
        ))}
        {busy && (
          <div className="pending">
            Waiting for support<span> ···</span>
          </div>
        )}
      </div>
      {jump && (
        <button
          className="jump outline"
          onClick={() => {
            const el = scroll.current!;
            el.scrollTop = el.scrollHeight;
          }}
        >
          <ArrowDown />
          Latest
        </button>
      )}
    </div>
  );
}
