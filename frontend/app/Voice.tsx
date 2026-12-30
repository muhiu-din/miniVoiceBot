"use client";
import { useState, useEffect } from "react";
import { Mic, MicOff, PhoneOff, PanelRight, Hand, RefreshCw, Keyboard } from "lucide-react";
import { useVoiceBot } from "../src/hooks/useVoiceBot";
import { VoiceVisualizer } from "../src/components/VoiceVisualizer";
import { Transcript, type Line } from "../src/components/Transcript";
import { clock, ErrorNote } from "../src/components/UI";
function Timer() {
  const [seconds, set] = useState(0);
  useEffect(() => {
    const t = performance.now();
    const timer = setInterval(() => set(Math.floor((performance.now() - t) / 1000)), 500);
    return () => clearInterval(timer);
  }, []);
  return <time className="mono">{clock(seconds)}</time>;
}
export default function Voice({
  company,
  call,
  end,
  lines,
}: {
  company: string;
  call: string;
  end: () => void;
  lines: Line[];
}) {
  const bot = useVoiceBot(company, call);
  const [open, toggle] = useState(() => typeof window === "undefined" || window.innerWidth > 920);
  const [small, resize] = useState(() => typeof window !== "undefined" && window.innerWidth <= 920);
  useEffect(() => {
    const size = window.matchMedia("(max-width:920px)");
    function adjust() {
      resize(size.matches);
      toggle(!size.matches);
    }
    size.addEventListener("change", adjust);
    return () => size.removeEventListener("change", adjust);
  }, []);
  const state = bot.muted ? "Microphone muted" : bot.recording ? "Speech detected" : bot.status;
  const leave = () => {
    bot.endSession();
    end();
  };
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.target instanceof HTMLSelectElement || e.ctrlKey || e.metaKey || e.repeat) return;
      if (bot.active && e.key.toLowerCase() === "m") bot.toggleMute();
      if (e.key === "Escape" && open) toggle(false);
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [bot, open]);
  const all = [...lines, ...bot.messages];
  const draft = bot.messages.length ? bot.messages.at(-1)?.pending : lines.at(-1)?.pending;
  return (
    <div className={"voiceLayout" + (open ? " expanded" : "")}>
      <section className="console" inert={small && open}>
        <div className="spread">
          <button onClick={leave}>
            <Keyboard />
            Switch to text
          </button>
          <button aria-expanded={open} onClick={() => toggle(!open)}>
            <PanelRight />
            Transcript
          </button>
        </div>
        <div className="stage">
          <div className="time">{bot.active ? <Timer /> : "Voice support"}</div>
          <VoiceVisualizer status={state} meters={bot.meters} />
          <h2 key={state} role="status">
            {state === "Ready" ? "Ready when you are" : state}
          </h2>
          <ErrorNote text={bot.fault} />
          {!bot.active && !bot.fault && <p>Allow microphone access when prompted.</p>}
          {draft && (
            <p dir="auto">
              Say yes to submit, no to cancel, or &ldquo;change it to&rdquo; followed by your
              correction. “{draft}”
            </p>
          )}
        </div>
        <div className="controls">
          {bot.active ? (
            <>
              <button
                className="outline"
                title="Mute or unmute (M)"
                aria-pressed={bot.muted}
                onClick={bot.toggleMute}
              >
                {bot.muted ? <MicOff /> : <Mic />}
                {bot.muted ? "Unmute" : "Mute"}
              </button>
              {["Speaking", "Thinking"].includes(bot.status) && (
                <button className="outline" onClick={bot.interrupt}>
                  <Hand />
                  Interrupt
                </button>
              )}
              <button className="danger" onClick={leave}>
                <PhoneOff />
                End call
              </button>
            </>
          ) : (
            <>
              <select
                aria-label="Speech recognition language"
                value={bot.preferredLanguage}
                onChange={(e) =>
                  bot.setPreferredLanguage(e.target.value as "bilingual" | "ur" | "en")
                }
              >
                <option value="bilingual">Urdu + English</option>
                <option value="en">English</option>
                <option value="ur">اردو</option>
              </select>
              {bot.connected ? (
                <button
                  className="primary"
                  disabled={state === "Preparing microphone"}
                  onClick={bot.startSession}
                >
                  <Mic />
                  {bot.fault ? "Retry microphone" : "Start call"}
                </button>
              ) : (
                <button className="outline" onClick={() => location.reload()}>
                  <RefreshCw />
                  Reconnect
                </button>
              )}
            </>
          )}
        </div>
      </section>
      <aside className="liveTranscript" inert={!open}>
        <div className="spread">
          <h2>Transcript</h2>
          <button onClick={() => toggle(false)}>Close</button>
        </div>
        {all.length ? (
          <Transcript lines={all} talking={state === "Speaking"} />
        ) : (
          <p>Your words and the agent’s replies will appear here.</p>
        )}
      </aside>
    </div>
  );
}
