import { Loader2, Mic, MicOff } from "lucide-react";

/* The orb's colour tells you what the bot is doing. */

export type Phase = "idle" | "listening" | "thinking" | "speaking";

export const PHASES: Phase[] = ["idle", "listening", "thinking", "speaking"];

export const THEME: Record<
    Phase,
    { core: string; glow: string; text: string; dot: string }
> = {
    idle: {
        core: "radial-gradient(circle at 50% 55%, #9fb0d4 0%, #566690 48%, #1d2540 86%)",
        glow: "#6b7fb8",
        text: "text-slate-300",
        dot: "bg-slate-300",
    },
    listening: {
        core: "radial-gradient(circle at 50% 55%, #7ff0c4 0%, #1fae86 46%, #06382d 88%)",
        glow: "#1fd1a0",
        text: "text-emerald-300",
        dot: "bg-emerald-300",
    },
    thinking: {
        core: "radial-gradient(circle at 50% 55%, #ffd277 0%, #e08a1e 48%, #3d1d05 88%)",
        glow: "#f0a024",
        text: "text-amber-300",
        dot: "bg-amber-300",
    },
    speaking: {
        core: "radial-gradient(circle at 50% 55%, #ff9a7a 0%, #e5484d 46%, #3a0d1c 88%)",
        glow: "#ff6b57",
        text: "text-rose-300",
        dot: "bg-rose-300",
    },
};

function Bars() {
    const heights = [38, 68, 100, 62, 86, 48, 30];
    return (
        <div className="flex h-[17%] items-center gap-1 sm:gap-1.5 2xl:gap-2" aria-hidden>
            {heights.map((h, i) => (
                <span
                    key={i}
                    className="w-1 rounded-full bg-white/95 sm:w-1.5 2xl:w-2"
                    style={{
                        height: `${h}%`,
                        animation: `vb-bar ${0.85 + (i % 3) * 0.18}s ease-in-out ${i * 0.09}s infinite`,
                    }}
                />
            ))}
        </div>
    );
}

/**
 * Size the orb from the parent with a CSS variable, e.g.
 * className="[--orb:clamp(200px,30vw,320px)]"
 */
export function Orb({
    phase,
    muted = false,
    className = "",
}: {
    phase: Phase;
    muted?: boolean;
    className?: string;
}) {
    const listening = phase === "listening" && !muted;

    const coreAnim =
        phase === "speaking"
            ? "vb-speak 1.5s ease-in-out infinite"
            : phase === "thinking"
              ? "vb-breathe 1.8s ease-in-out infinite"
              : phase === "listening"
                ? "vb-breathe 3.2s ease-in-out infinite"
                : "vb-breathe 7s ease-in-out infinite";

    const iconClass =
        "h-[19%] w-[19%] text-white/95 drop-shadow-[0_2px_10px_rgba(0,0,0,.35)] vb-fade";

    return (
        <div
            className={`relative grid place-items-center ${className}`}
            style={{ width: "var(--orb)", height: "var(--orb)" }}
            aria-hidden
        >
            {/* ambient glow, cross-fades between phases */}
            {PHASES.map((p) => (
                <div
                    key={p}
                    className="absolute inset-[-30%] rounded-full blur-3xl transition-opacity duration-700"
                    style={{
                        background: THEME[p].glow,
                        opacity: phase === p ? (muted ? 0.12 : 0.34) : 0,
                    }}
                />
            ))}

            {/* sonar rings: only while the mic is open */}
            {listening &&
                [0, 1, 2].map((i) => (
                    <span
                        key={i}
                        className="absolute inset-0 rounded-full border border-emerald-300/40"
                        style={{
                            animation: `vb-ripple 3.4s ease-out ${i * 1.1}s infinite`,
                        }}
                    />
                ))}

            {/* thinking ring */}
            <div
                className={`vb-ring absolute inset-[-5%] rounded-full transition-opacity duration-500 ${
                    phase === "thinking" ? "opacity-100" : "opacity-0"
                }`}
            />

            {/* sphere */}
            <div
                className={`relative h-full w-full overflow-hidden rounded-full transition-[filter] duration-500 ${
                    muted ? "saturate-[.3] brightness-90" : ""
                }`}
                style={{ animation: coreAnim }}
            >
                {PHASES.map((p) => (
                    <div
                        key={p}
                        className="absolute inset-0 transition-opacity duration-700"
                        style={{
                            background: THEME[p].core,
                            opacity: phase === p ? 1 : 0,
                        }}
                    />
                ))}

                {/* glass highlight + inner shade */}
                <div
                    className="absolute inset-0 rounded-full"
                    style={{
                        background:
                            "radial-gradient(120% 90% at 30% 8%, rgba(255,255,255,.42), rgba(255,255,255,0) 46%)",
                    }}
                />
                <div
                    className="absolute inset-0 rounded-full"
                    style={{
                        boxShadow:
                            "inset 0 -28px 60px rgba(0,0,0,.45), inset 0 1.5px 1px rgba(255,255,255,.45), inset 0 0 0 1px rgba(255,255,255,.08)",
                    }}
                />

                {/* centre glyph */}
                <div className="absolute inset-0 grid place-items-center">
                    {phase === "speaking" ? (
                        <Bars key="speaking" />
                    ) : phase === "thinking" ? (
                        <Loader2 key="thinking" className={`${iconClass} animate-spin`} strokeWidth={1.5} />
                    ) : muted ? (
                        <MicOff key="muted" className={iconClass} strokeWidth={1.5} />
                    ) : (
                        <Mic key="mic" className={iconClass} strokeWidth={1.5} />
                    )}
                </div>
            </div>
        </div>
    );
}