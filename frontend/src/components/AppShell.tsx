import type { ReactNode } from "react";
import "../styles/mvb.css";
import AppHeader from "./AppHeader";

export default function AppShell({ children }: { children: ReactNode }) {
    return (
        <div
            className="vb relative flex min-h-dvh flex-col bg-[#0e1013] text-zinc-100 antialiased selection:bg-white/20"
        >
            {/* soft top light, nothing else in the background */}
            <div
                aria-hidden
                className="pointer-events-none fixed inset-0"
                style={{
                    background:
                        "radial-gradient(60% 45% at 28% 0%, rgba(255,255,255,.06), transparent 70%)",
                }}
            />

            <AppHeader />

            <div className="relative flex flex-1 flex-col">{children}</div>
        </div>
    );
}