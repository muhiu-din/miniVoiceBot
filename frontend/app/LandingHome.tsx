import { Suspense } from "react";
import { Show, SignInButton, SignUpButton } from "@clerk/nextjs";
import { Hand, Languages, ShieldCheck } from "lucide-react";

import AppShell from "../src/components/AppShell";
import HeroDemo from "../src/components/HeroDemo";
import VoiceBot from "./VoiceBot";

const STEPS = [
    {
        title: "Write what it should know",
        body: "Add notes about yourself, your work or your projects in the knowledge base. Each note can be up to 50,000 characters.",
    },
    {
        title: "Process it once",
        body: "The assistant reads your notes, pulls out the key facts and indexes them, so it can find the right one when you ask.",
    },
    {
        title: "Press the mic and talk",
        body: "Ask in Urdu, English or a mix of both. Interrupt whenever you like and it stops to listen.",
    },
];

const TRUST = [
    { icon: ShieldCheck, label: "Runs offline" },
    { icon: Languages, label: "Urdu and English" },
    { icon: Hand, label: "Interrupt any time" },
];

function Landing() {
    return (
        <div className="min-w-0 overflow-x-clip">
            {/* ------------------------------ hero ------------------------------ */}
            <section className="mx-auto grid w-full max-w-[1760px] min-w-0 items-center gap-14 px-4 py-12 sm:px-8 sm:py-16 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:gap-16 lg:py-24 2xl:gap-28 2xl:px-12">
                <div className="min-w-0 2xl:max-w-3xl">
                    <h1 className="vb-display text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl lg:text-6xl 2xl:text-7xl">
                        Talk to an assistant that already knows you.
                    </h1>

                    <p className="mt-6 text-base leading-relaxed text-zinc-400 sm:text-lg 2xl:text-2xl 2xl:leading-relaxed">
                        Add notes about your work and life, then just talk. It
                        answers in Urdu or English using what you taught it, and
                        it runs on your own machine.
                    </p>

                    <div className="mt-9 flex flex-wrap items-center gap-3">
                        <SignUpButton mode="modal">
                            <button className="vb-focus h-12 rounded-full bg-white px-7 text-sm font-medium text-zinc-950 shadow-[0_0_0_6px_rgba(255,255,255,.08),0_12px_40px_-8px_rgba(255,255,255,.45)] transition hover:bg-zinc-200 active:scale-[.98] 2xl:h-14 2xl:px-9 2xl:text-base">
                                Create account
                            </button>
                        </SignUpButton>

                        <SignInButton mode="modal">
                            <button className="vb-focus h-12 rounded-full px-6 text-sm font-medium text-zinc-200 ring-1 ring-white/15 transition hover:bg-white/[0.07] active:scale-[.98] 2xl:h-14 2xl:px-8 2xl:text-base">
                                Sign in
                            </button>
                        </SignInButton>
                    </div>

                    <ul className="mt-10 flex flex-wrap gap-x-6 gap-y-3 text-sm text-zinc-400 2xl:text-base">
                        {TRUST.map(({ icon: Icon, label }) => (
                            <li key={label} className="inline-flex items-center gap-2">
                                <Icon className="h-4 w-4 text-zinc-500" />
                                {label}
                            </li>
                        ))}
                    </ul>
                </div>

                <HeroDemo />
            </section>

            {/* --------------------------- how it works --------------------------- */}
            <section
                aria-labelledby="how"
                className="mx-auto w-full max-w-[1760px] px-4 pb-16 sm:px-8 sm:pb-24 2xl:px-12"
            >
                <h2
                    id="how"
                    className="vb-display text-2xl font-semibold tracking-tight sm:text-3xl 2xl:text-4xl"
                >
                    How it works
                </h2>

                <ol className="mt-10 grid gap-10 lg:grid-cols-3 lg:gap-12 2xl:gap-20">
                    {STEPS.map((step, i) => (
                        <li key={step.title} className="border-t border-white/10 pt-6">
                            <span className="vb-display text-4xl font-medium text-white/20 2xl:text-5xl">
                                {i + 1}
                            </span>
                            <h3 className="vb-display mt-4 text-xl font-semibold tracking-tight 2xl:text-2xl">
                                {step.title}
                            </h3>
                            <p className="mt-2 max-w-sm text-[15px] leading-relaxed text-zinc-400 2xl:max-w-md 2xl:text-lg">
                                {step.body}
                            </p>
                        </li>
                    ))}
                </ol>
            </section>

            {/* ------------------------------ closing ------------------------------ */}
            <section className="mx-auto w-full max-w-[1760px] px-4 pb-20 sm:px-8 sm:pb-28 2xl:px-12">
                <div className="flex flex-col items-start justify-between gap-6 border-t border-white/10 pt-12 sm:flex-row sm:items-center">
                    <div>
                        <h2 className="vb-display text-2xl font-semibold tracking-tight sm:text-3xl 2xl:text-4xl">
                            Start with one note.
                        </h2>
                        <p className="mt-2 text-zinc-400 2xl:text-lg">
                            Tell it who you are. It takes a minute.
                        </p>
                    </div>

                    <SignUpButton mode="modal">
                        <button className="vb-focus h-12 shrink-0 rounded-full bg-white px-7 text-sm font-medium text-zinc-950 transition hover:bg-zinc-200 active:scale-[.98] 2xl:h-14 2xl:px-9 2xl:text-base">
                            Create account
                        </button>
                    </SignUpButton>
                </div>
            </section>
        </div>
    );
}

export default function Home() {
    return (
        <AppShell>
            <Suspense
                fallback={
                    <div className="grid min-h-[60dvh] flex-1 place-items-center">
                        <div className="h-16 w-16 animate-pulse rounded-full bg-white/10" />
                    </div>
                }
            >
                <Show when="signed-out">
                    <Landing />
                </Show>

                <Show when="signed-in">
                    <VoiceBot />
                </Show>
            </Suspense>
        </AppShell>
    );
}
