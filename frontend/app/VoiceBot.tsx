"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import {
    BookOpen,
    Download,
    Hand,
    Languages,
    MessageSquareText,
    Mic,
    MicOff,
    PhoneOff,
    ShieldCheck,
    Trash2,
    Wifi,
    WifiOff,
} from "lucide-react";

import { useVoiceBot } from "../src/hooks/useVoiceBot";
import { Orb, THEME } from "../src/components/Orb";
import type { Phase } from "../src/components/Orb";

const RTL = /[\u0600-\u06FF]/;

function Control({
    label,
    icon,
    onClick,
    disabled,
    tone = "default",
}: {
    label: string;
    icon: React.ReactNode;
    onClick: () => void;
    disabled?: boolean;
    tone?: "default" | "warn" | "hot";
}) {
    const tones = {
        default: "bg-white/[0.07] text-zinc-100 ring-white/10 hover:bg-white/[0.13]",
        warn: "bg-amber-400/15 text-amber-200 ring-amber-300/30 hover:bg-amber-400/25",
        hot: "bg-rose-400/15 text-rose-200 ring-rose-300/30 hover:bg-rose-400/25",
    };

    return (
        <div className="flex w-16 flex-col items-center gap-2 sm:w-20">
            <button
                type="button"
                onClick={onClick}
                disabled={disabled}
                aria-label={label}
                className={`vb-focus grid h-12 w-12 place-items-center rounded-full ring-1 transition active:scale-95 disabled:pointer-events-none disabled:opacity-30 sm:h-14 sm:w-14 2xl:h-16 2xl:w-16 ${tones[tone]}`}
            >
                {icon}
            </button>
            <span className="text-xs text-zinc-400">{label}</span>
        </div>
    );
}

export default function VoiceBot() {
    const bot = useVoiceBot();

    const status = String(bot.status ?? "");
    const s = status.toLowerCase();

    const phase: Phase = s.includes("speak")
        ? "speaking"
        : s.includes("think") ||
            s.includes("process") ||
            s.includes("transcrib") ||
            s.includes("generat")
          ? "thinking"
          : bot.recording || s.includes("listen")
            ? "listening"
            : "idle";

    const micMuted = Boolean(bot.active && bot.muted);
    const theme = THEME[phase];

    /* keep the latest message in view */
    const endRef = useRef<HTMLDivElement>(null);
    useEffect(() => {
        endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }, [bot.messages.length, phase]);

    const hint = bot.active
        ? "Speak naturally. Headphones let you interrupt by voice."
        : bot.connected
          ? "Press the mic and talk in Urdu or English."
          : "Waiting for the voice server to start.";

    return (
        <section className="relative mx-auto flex h-[calc(100dvh-4rem)] min-h-[560px] w-full max-w-[1760px] flex-col px-4 pb-4 sm:px-8 sm:pb-8 2xl:px-12 2xl:pb-12">
            {/* ---------------------------- top row ---------------------------- */}
            <div className="flex flex-wrap items-center justify-between gap-4 py-3 sm:py-4">
                <div className="hidden items-center gap-5 text-xs text-zinc-400 sm:flex 2xl:text-sm">
                    <span className="inline-flex items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Runs offline
                    </span>
                    <span className="inline-flex items-center gap-1.5">
                        <Languages className="h-3.5 w-3.5" />
                        Urdu and English
                    </span>
                </div>

                <label className="flex items-center gap-2 text-xs text-zinc-400">
                    <span>Speech language</span>
                    <select
                        value={bot.preferredLanguage}
                        onChange={event => bot.setPreferredLanguage(event.target.value as "bilingual" | "ur" | "en")}
                        disabled={bot.active}
                        className="vb-focus rounded-lg bg-[#1b1e23] px-2 py-1.5 text-zinc-100 ring-1 ring-white/15 disabled:opacity-50"
                    >
                        <option value="bilingual">Urdu + English</option>
                        <option value="ur">Urdu only</option>
                        <option value="en">English only</option>
                    </select>
                </label>

                <span
                    className={`ml-auto inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs ring-1 transition-colors ${
                        bot.connected
                            ? "bg-emerald-400/10 text-emerald-200 ring-emerald-300/20"
                            : "bg-white/5 text-zinc-400 ring-white/10"
                    }`}
                >
                    {bot.connected ? (
                        <Wifi className="h-3.5 w-3.5" />
                    ) : (
                        <WifiOff className="h-3.5 w-3.5" />
                    )}
                    {bot.connected ? "Connected" : "Disconnected"}
                </span>
            </div>

            {/* ------------------------------ body ------------------------------ */}
            <div className="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)_auto] gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(420px,520px)] lg:grid-rows-[minmax(0,1fr)_auto] lg:gap-x-12 2xl:grid-cols-[minmax(0,1fr)_minmax(560px,720px)] 2xl:gap-x-20">
                {/* stage */}
                <div className="flex min-h-0 flex-col items-center justify-center gap-4 sm:gap-6 lg:col-start-1 lg:row-start-1">
                    <Orb
                        phase={phase}
                        muted={micMuted}
                        className="[--orb:clamp(120px,21dvh,220px)] sm:[--orb:clamp(150px,25dvh,260px)] lg:[--orb:clamp(240px,38dvh,420px)] 2xl:[--orb:clamp(320px,42dvh,600px)]"
                    />

                    <div className="flex flex-col items-center gap-2 text-center sm:gap-3">
                        <p
                            key={status}
                            aria-live="polite"
                            className={`vb-fade vb-display flex items-center gap-3 text-2xl font-medium tracking-tight sm:text-3xl 2xl:text-5xl ${theme.text}`}
                        >
                            <span
                                className={`h-2 w-2 rounded-full 2xl:h-3 2xl:w-3 ${theme.dot} ${
                                    phase !== "idle" ? "animate-pulse" : ""
                                }`}
                            />
                            {status || "Ready"}
                        </p>

                        <p className="max-w-xs text-sm text-zinc-400 sm:max-w-sm 2xl:max-w-md 2xl:text-base">
                            {hint}
                        </p>

                        {micMuted && (
                            <span className="vb-fade inline-flex items-center gap-1.5 rounded-full bg-amber-400/10 px-3 py-1 text-xs text-amber-200 ring-1 ring-amber-300/25">
                                <MicOff className="h-3.5 w-3.5" />
                                Your mic is muted
                            </span>
                        )}
                    </div>
                </div>

                {/* transcript */}
                <div
                    role="region"
                    aria-label="Conversation"
                    className="flex min-h-0 flex-col lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:border-l lg:border-white/10 lg:pl-12 2xl:pl-20"
                >
                    <div className="flex items-center justify-between pb-3">
                        <h2 className="flex items-center gap-2 text-sm font-medium text-zinc-300 2xl:text-base">
                            <MessageSquareText className="h-4 w-4 text-zinc-500" />
                            Conversation
                        </h2>

                        <div className="flex items-center gap-1">
                            {bot.hasLastMicClip && (
                                <button
                                    type="button"
                                    onClick={bot.downloadLastMicClip}
                                    className="vb-focus inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs text-zinc-400 transition hover:bg-white/[0.07] hover:text-zinc-100"
                                    title="Download the last microphone clip sent for transcription"
                                >
                                    <Download className="h-3.5 w-3.5" />
                                    Mic clip
                                </button>
                            )}
                            <button
                                type="button"
                                onClick={bot.clearHistory}
                                disabled={!bot.connected || bot.messages.length === 0}
                                className="vb-focus inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs text-zinc-400 transition hover:bg-white/[0.07] hover:text-zinc-100 disabled:pointer-events-none disabled:opacity-30"
                            >
                                <Trash2 className="h-3.5 w-3.5" />
                                Clear
                            </button>
                        </div>
                    </div>

                    <div
                        className="vb-scroll min-h-0 flex-1 overflow-y-auto"
                        style={{
                            WebkitMaskImage:
                                "linear-gradient(to bottom, transparent 0, #000 20px, #000 calc(100% - 20px), transparent 100%)",
                            maskImage:
                                "linear-gradient(to bottom, transparent 0, #000 20px, #000 calc(100% - 20px), transparent 100%)",
                        }}
                    >
                        {bot.messages.length === 0 && phase !== "thinking" ? (
                            <div className="grid h-full min-h-40 place-items-center px-6 text-center">
                                <div className="max-w-xs">
                                    <p className="vb-display text-lg text-zinc-300">
                                        Nothing said yet
                                    </p>
                                    <p className="mt-2 text-sm text-zinc-500">
                                        Press the mic and start talking. Your words and the replies appear here.
                                    </p>
                                    <Link
                                        href="/knowledge"
                                        className="vb-focus mt-5 inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm text-zinc-200 ring-1 ring-white/15 transition hover:bg-white/[0.07]"
                                    >
                                        <BookOpen className="h-4 w-4" />
                                        Add to your knowledge base
                                    </Link>
                                </div>
                            </div>
                        ) : (
                            <div className="space-y-5 px-1 py-5 2xl:space-y-7">
                                {bot.messages.map((message, index) => {
                                    const isUser = message.role === "user";
                                    const rtl = RTL.test(message.text);

                                    return isUser ? (
                                        <article key={index} className="vb-in flex justify-end">
                                            <p
                                                dir="auto"
                                                className={`max-w-[85%] rounded-2xl rounded-br-md bg-white/10 px-4 py-2.5 text-[15px] leading-relaxed text-zinc-50 2xl:text-lg ${
                                                    rtl ? "vb-urdu" : ""
                                                }`}
                                            >
                                                {message.text}
                                            </p>
                                        </article>
                                    ) : (
                                        <article key={index} className="vb-in flex gap-3">
                                            <span className="mt-1 h-6 w-0.5 shrink-0 rounded-full bg-white/25" />
                                            <p
                                                dir="auto"
                                                className={`max-w-[90%] text-[16px] leading-relaxed text-zinc-100 2xl:text-xl ${
                                                    rtl ? "vb-urdu" : ""
                                                }`}
                                            >
                                                {message.text}
                                            </p>
                                        </article>
                                    );
                                })}

                                {phase === "thinking" && (
                                    <div
                                        className="vb-in flex items-center gap-1.5 pl-3.5"
                                        aria-label="Thinking"
                                    >
                                        {[0, 1, 2].map((i) => (
                                            <span
                                                key={i}
                                                className="h-1.5 w-1.5 rounded-full bg-amber-300"
                                                style={{
                                                    animation: `vb-dot 1.1s ease-in-out ${i * 0.15}s infinite`,
                                                }}
                                            />
                                        ))}
                                    </div>
                                )}

                                <div ref={endRef} />
                            </div>
                        )}
                    </div>
                </div>

                {/* dock */}
                <div className="flex justify-center lg:col-start-1 lg:row-start-2 lg:pt-4">
                    <div className="flex items-end gap-3 rounded-[28px] bg-white/[0.05] px-4 pb-3 pt-4 ring-1 ring-white/10 backdrop-blur-xl sm:gap-6 sm:px-6 2xl:gap-10 2xl:px-10 2xl:pb-4 2xl:pt-5">
                        <Control
                            label={bot.muted ? "Unmute" : "Mute"}
                            tone={micMuted ? "warn" : "default"}
                            disabled={!bot.active}
                            onClick={bot.toggleMute}
                            icon={
                                bot.muted ? (
                                    <MicOff className="h-5 w-5 2xl:h-6 2xl:w-6" />
                                ) : (
                                    <Mic className="h-5 w-5 2xl:h-6 2xl:w-6" />
                                )
                            }
                        />

                        {/* primary action */}
                        <div className="flex w-20 flex-col items-center gap-2 sm:w-24">
                            <button
                                type="button"
                                disabled={!bot.connected && !bot.active}
                                onClick={bot.active ? bot.endSession : bot.startSession}
                                aria-label={bot.active ? "End session" : "Start conversation"}
                                className={`vb-focus grid h-16 w-16 place-items-center rounded-full transition active:scale-95 disabled:pointer-events-none disabled:opacity-30 sm:h-[72px] sm:w-[72px] 2xl:h-24 2xl:w-24 ${
                                    bot.active
                                        ? "bg-rose-500 text-white shadow-[0_0_0_6px_rgba(244,63,94,.14),0_12px_36px_-8px_rgba(244,63,94,.7)] hover:bg-rose-400"
                                        : "bg-white text-zinc-950 shadow-[0_0_0_6px_rgba(255,255,255,.08),0_12px_40px_-8px_rgba(255,255,255,.5)] hover:bg-zinc-100"
                                }`}
                            >
                                {bot.active ? (
                                    <PhoneOff className="h-6 w-6 2xl:h-8 2xl:w-8" strokeWidth={1.75} />
                                ) : (
                                    <Mic className="h-6 w-6 2xl:h-8 2xl:w-8" strokeWidth={1.75} />
                                )}
                            </button>
                            <span className="text-xs font-medium text-zinc-200">
                                {bot.active ? "End" : "Start"}
                            </span>
                        </div>

                        <Control
                            label="Interrupt"
                            tone={phase === "speaking" ? "hot" : "default"}
                            disabled={!bot.active}
                            onClick={bot.interrupt}
                            icon={<Hand className="h-5 w-5 2xl:h-6 2xl:w-6" />}
                        />
                    </div>
                </div>
            </div>
        </section>
    );
}
