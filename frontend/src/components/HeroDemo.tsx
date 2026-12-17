"use client";

import { useEffect, useState } from "react";
import { Orb, THEME } from "./Orb";
import type { Phase } from "./Orb";

const EXCHANGES = [
    {
        user: "میری اگلی میٹنگ کب ہے؟",
        bot: "آپ کی اگلی میٹنگ جمعرات کو صبح دس بجے ہے۔",
    },
    {
        user: "What did I note about the project deadline?",
        bot: "You wrote that the draft is due Friday and the review is on Monday.",
    },
];

const STEPS: { phase: Phase; label: string; ms: number }[] = [
    { phase: "listening", label: "Listening", ms: 2600 },
    { phase: "thinking", label: "Thinking", ms: 1700 },
    { phase: "speaking", label: "Speaking", ms: 3800 },
    { phase: "idle", label: "Ready", ms: 1600 },
];

const RTL = /[\u0600-\u06FF]/;

/** A looping sample exchange. Purely decorative, so hidden from screen readers. */
export default function HeroDemo() {
    const [ex, setEx] = useState(0);
    const [step, setStep] = useState(0);

    useEffect(() => {
        const timer = setTimeout(() => {
            if (step === STEPS.length - 1) {
                setStep(0);
                setEx((e) => (e + 1) % EXCHANGES.length);
            } else {
                setStep((s) => s + 1);
            }
        }, STEPS[step].ms);

        return () => clearTimeout(timer);
    }, [step]);

    const { phase, label } = STEPS[step];
    const turn = EXCHANGES[ex];
    const showUser = step >= 1;
    const showBot = step >= 2;

    return (
        <div
            aria-hidden="true"
            className="flex min-w-0 flex-col items-center gap-8 sm:gap-10"
        >
            <Orb
                phase={phase}
                className="[--orb:clamp(190px,52vw,280px)] lg:[--orb:clamp(240px,24vw,380px)] 2xl:[--orb:480px]"
            />

            <p
                key={label}
                className={`vb-fade vb-display flex items-center gap-3 text-2xl font-medium tracking-tight sm:text-3xl 2xl:text-4xl ${THEME[phase].text}`}
            >
                <span
                    className={`h-2 w-2 rounded-full ${THEME[phase].dot} ${
                        phase !== "idle" ? "animate-pulse" : ""
                    }`}
                />
                {label}
            </p>

            {/* fixed height so the page never jumps while the demo loops */}
            <div className="min-h-42 w-full min-w-0 max-w-md space-y-4 2xl:max-w-xl">
                {showUser && (
                    <div key={`u${ex}`} className="vb-in flex justify-end">
                        <p
                            dir="auto"
                            className={`max-w-[85%] break-words rounded-2xl rounded-br-md bg-white/10 px-4 py-2.5 text-[15px] leading-relaxed text-zinc-50 2xl:text-lg ${
                                RTL.test(turn.user) ? "vb-urdu" : ""
                            }`}
                        >
                            {turn.user}
                        </p>
                    </div>
                )}

                {showBot && (
                    <div key={`b${ex}`} className="vb-in flex gap-3">
                        <span className="mt-1 h-6 w-0.5 shrink-0 rounded-full bg-white/25" />
                        <p
                            dir="auto"
                            className={`max-w-[90%] break-words text-[16px] leading-relaxed text-zinc-100 2xl:text-xl ${
                                RTL.test(turn.bot) ? "vb-urdu" : ""
                            }`}
                        >
                            {turn.bot}
                        </p>
                    </div>
                )}
            </div>
        </div>
    );
}
