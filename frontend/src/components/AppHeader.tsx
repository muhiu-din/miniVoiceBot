"use client";

import { Suspense } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
    Show,
    SignInButton,
    SignUpButton,
    UserButton,
} from "@clerk/nextjs";
import { BookOpen, Mic } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import LogoMark from "./LogoMark";

const NAV: { href: string; label: string; icon: LucideIcon }[] = [
    { href: "/", label: "Assistant", icon: Mic },
    { href: "/knowledge", label: "Knowledge", icon: BookOpen },
];

export default function AppHeader() {
    const pathname = usePathname();

    return (
        <header className="sticky top-0 z-40 h-16 border-b border-white/[0.07] bg-[#0e1013]/75 backdrop-blur-xl">
            <div className="mx-auto flex h-full w-full max-w-[1760px] items-center justify-between gap-4 px-4 sm:px-8 2xl:px-12">
                <Link
                    href="/"
                    className="vb-focus flex items-center gap-3 rounded-xl"
                    aria-label="MiniVoiceBot home"
                >
                    <LogoMark />
                    <span className="vb-display hidden text-lg font-semibold tracking-tight min-[400px]:inline 2xl:text-xl">
                        MiniVoiceBot
                    </span>
                </Link>

                <Suspense fallback={null}>
                    {/* signed in: navigation + account */}
                    <Show when="signed-in">
                        <div className="flex items-center gap-3 sm:gap-5">
                            <nav
                                aria-label="Main"
                                className="flex items-center gap-1 rounded-full bg-white/5 p-1 ring-1 ring-white/10"
                            >
                                {NAV.map(({ href, label, icon: Icon }) => {
                                    const active =
                                        href === "/"
                                            ? pathname === "/"
                                            : pathname.startsWith(href);

                                    return (
                                        <Link
                                            key={href}
                                            href={href}
                                            aria-current={active ? "page" : undefined}
                                            aria-label={label}
                                            className={`vb-focus inline-flex h-9 items-center gap-2 rounded-full px-3 text-sm font-medium transition sm:px-4 ${
                                                active
                                                    ? "bg-white text-zinc-950"
                                                    : "text-zinc-400 hover:text-zinc-100"
                                            }`}
                                        >
                                            <Icon className="h-4 w-4" />
                                            <span className="hidden sm:inline">{label}</span>
                                        </Link>
                                    );
                                })}
                            </nav>

                            <UserButton
                                appearance={{ elements: { avatarBox: "h-9 w-9" } }}
                            />
                        </div>
                    </Show>

                    {/* signed out: sign in / sign up */}
                    <Show when="signed-out">
                        <div className="flex items-center gap-2">
                            <SignInButton mode="modal">
                                <button className="vb-focus hidden h-10 rounded-full px-4 text-sm font-medium text-zinc-300 transition hover:text-white sm:inline-flex sm:items-center">
                                    Sign in
                                </button>
                            </SignInButton>

                            <SignUpButton mode="modal">
                                <button className="vb-focus h-10 rounded-full bg-white px-5 text-sm font-medium text-zinc-950 transition hover:bg-zinc-200">
                                    Create account
                                </button>
                            </SignUpButton>
                        </div>
                    </Show>
                </Suspense>
            </div>
        </header>
    );
}
