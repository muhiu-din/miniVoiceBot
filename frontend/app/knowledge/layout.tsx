import type { ReactNode } from "react";
import AppShell from "../../src/components/AppShell";

export default function KnowledgeLayout({ children }: { children: ReactNode }) {
    return <AppShell>{children}</AppShell>;
}