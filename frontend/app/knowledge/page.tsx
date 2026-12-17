"use client";

import { useAuth, SignInButton } from "@clerk/nextjs";
import { useRef, useState, Suspense } from "react";
import type { FormEvent } from "react";
import {
    AlertCircle,
    BookOpen,
    CheckCircle2,
    Loader2,
    Lock,
    Pencil,
    Play,
    Plus,
    Save,
    Trash2,
    X,
} from "lucide-react";

import { useKnowledge } from "../../src/hooks/useKnowledge";

type KnowledgeDocument = {
    id: string;
    title: string;
    raw_text: string;
};

const RTL = /[\u0600-\u06FF]/;
const MAX_CHARS = 50000;

const inputClass =
    "w-full rounded-xl bg-black/30 px-4 py-3 text-[15px] text-zinc-50 ring-1 ring-white/10 transition placeholder:text-zinc-600 focus:outline-none focus:ring-2 focus:ring-white/50 disabled:opacity-50 2xl:text-base";

// ============================
// KNOWLEDGE MANAGER
// ============================

function KnowledgeManager() {
    const {
        documents,
        loading,
        busy,
        error,
        addDocument,
        editDocument,
        removeDocument,
        processDocument,
        processingId,
        processingMessage,
    } = useKnowledge();

    const [title, setTitle] = useState("");
    const [rawText, setRawText] = useState("");
    const [editingId, setEditingId] = useState<string | null>(null);
    const [confirmId, setConfirmId] = useState<string | null>(null);

    const composerRef = useRef<HTMLDivElement>(null);

    // ============================
    // RESET FORM
    // ============================

    function resetForm() {
        setTitle("");
        setRawText("");
        setEditingId(null);
    }

    // ============================
    // CREATE OR UPDATE
    // ============================

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();

        if (busy || loading) return;

        if (!title.trim() || !rawText.trim()) {
            return;
        }

        const data = {
            title: title.trim(),
            raw_text: rawText.trim(),
        };

        const success = editingId
            ? await editDocument(editingId, data)
            : await addDocument(data);

        if (success) {
            resetForm();
        }
    }

    // ============================
    // EDIT EXISTING DOCUMENT
    // ============================

    function startEditing(doc: KnowledgeDocument) {
        if (busy) return;

        setConfirmId(null);
        setEditingId(doc.id);
        setTitle(doc.title);
        setRawText(doc.raw_text);

        // On small screens the form sits above the list, so bring it into view.
        if (window.matchMedia("(max-width: 1023px)").matches) {
            composerRef.current?.scrollIntoView({
                behavior: "smooth",
                block: "start",
            });
        }
    }

    // ============================
    // DELETE DOCUMENT
    // ============================

    async function handleDelete(id: string) {
        if (busy) return;

        const success = await removeDocument(id);

        setConfirmId(null);

        if (success && editingId === id) {
            resetForm();
        }
    }

    // ============================
    // PROCESS DOCUMENT
    // ============================

    async function handleProcess(id: string) {
        if (busy || loading) return;

        await processDocument(id);
    }

    const pct = Math.min(100, (rawText.length / MAX_CHARS) * 100);
    const nearLimit = rawText.length > MAX_CHARS * 0.9;

    // ============================
    // USER INTERFACE
    // ============================

    return (
        <section className="mx-auto w-full max-w-[1760px] px-4 py-8 sm:px-8 sm:py-12 2xl:px-12">
            <div className="max-w-2xl">
                <h1 className="vb-display text-3xl font-semibold tracking-tight sm:text-4xl 2xl:text-5xl">
                    Knowledge base
                </h1>
                <p className="mt-3 text-zinc-400 2xl:text-lg">
                    Everything your assistant knows about you lives here. Add
                    notes, then process them so it can use them in conversation.
                </p>
            </div>

            <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:gap-16 2xl:gap-24">
                {/* ------------------------- composer ------------------------- */}
                <div
                    ref={composerRef}
                    className="scroll-mt-24 lg:sticky lg:top-24 lg:self-start"
                >
                    <form
                        onSubmit={handleSubmit}
                        className="space-y-5 rounded-2xl bg-white/4 p-5 ring-1 ring-white/10 sm:p-6"
                    >
                        <div className="flex items-center justify-between gap-3">
                            <h2 className="vb-display text-xl font-semibold tracking-tight 2xl:text-2xl">
                                {editingId ? "Edit knowledge" : "Add knowledge"}
                            </h2>

                            {editingId && (
                                <span className="vb-fade inline-flex items-center gap-1.5 rounded-full bg-amber-400/10 px-3 py-1 text-xs text-amber-200 ring-1 ring-amber-300/25">
                                    <Pencil className="h-3 w-3" />
                                    Editing
                                </span>
                            )}
                        </div>

                        <div className="space-y-2">
                            <label
                                htmlFor="title"
                                className="text-sm font-medium text-zinc-300 2xl:text-base"
                            >
                                Title
                            </label>

                            <input
                                id="title"
                                value={title}
                                onChange={(event) => setTitle(event.target.value)}
                                placeholder="My professional profile"
                                maxLength={200}
                                required
                                disabled={busy}
                                dir="auto"
                                className={inputClass}
                            />
                        </div>

                        <div className="space-y-2">
                            <label
                                htmlFor="knowledge"
                                className="text-sm font-medium text-zinc-300 2xl:text-base"
                            >
                                What should it know?
                            </label>

                            <textarea
                                id="knowledge"
                                value={rawText}
                                onChange={(event) => setRawText(event.target.value)}
                                placeholder="Your background, your business, your projects, how you like things done. Anything you want it to remember."
                                rows={10}
                                maxLength={MAX_CHARS}
                                disabled={busy}
                                required
                                dir="auto"
                                className={`${inputClass} min-h-48 resize-y leading-relaxed`}
                            />

                            <div className="flex items-center gap-3">
                                <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/10">
                                    <div
                                        className={`h-full rounded-full transition-all ${
                                            nearLimit ? "bg-amber-300" : "bg-white/60"
                                        }`}
                                        style={{ width: `${pct}%` }}
                                    />
                                </div>
                                <p className="text-xs tabular-nums text-zinc-500">
                                    {rawText.length.toLocaleString()} / {MAX_CHARS.toLocaleString()}
                                </p>
                            </div>
                        </div>

                        <div className="flex flex-wrap gap-3 pt-1">
                            <button
                                type="submit"
                                disabled={
                                    busy || loading || !title.trim() || !rawText.trim()
                                }
                                className="vb-focus inline-flex h-11 items-center gap-2 rounded-full bg-white px-6 text-sm font-medium text-zinc-950 transition hover:bg-zinc-200 active:scale-[.98] disabled:pointer-events-none disabled:opacity-40 2xl:h-12 2xl:text-base"
                            >
                                {busy && !processingId ? (
                                    <>
                                        <Loader2 className="h-4 w-4 animate-spin" />
                                        Working...
                                    </>
                                ) : editingId ? (
                                    <>
                                        <Save className="h-4 w-4" />
                                        Save changes
                                    </>
                                ) : (
                                    <>
                                        <Plus className="h-4 w-4" />
                                        Add knowledge
                                    </>
                                )}
                            </button>

                            {editingId && (
                                <button
                                    type="button"
                                    onClick={resetForm}
                                    disabled={busy}
                                    className="vb-focus inline-flex h-11 items-center gap-2 rounded-full px-5 text-sm font-medium text-zinc-300 ring-1 ring-white/15 transition hover:bg-white/[0.07] disabled:pointer-events-none disabled:opacity-40 2xl:h-12 2xl:text-base"
                                >
                                    <X className="h-4 w-4" />
                                    Cancel
                                </button>
                            )}
                        </div>
                    </form>
                </div>

                {/* ---------------------------- list ---------------------------- */}
                <div className="min-w-0 space-y-5">
                    {/* error */}
                    {error && (
                        <div
                            role="alert"
                            className="vb-in flex items-start gap-3 rounded-2xl bg-red-500/10 p-4 text-sm text-red-200 ring-1 ring-red-400/25"
                        >
                            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                            <p>{error}</p>
                        </div>
                    )}

                    {/* processing finished */}
                    {processingMessage && !error && !busy && (
                        <div
                            role="status"
                            className="vb-in flex items-start gap-3 rounded-2xl bg-emerald-400/10 p-4 text-sm text-emerald-200 ring-1 ring-emerald-300/25"
                        >
                            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                            <p>{processingMessage}</p>
                        </div>
                    )}

                    {/* processing in progress */}
                    {processingId && (
                        <div
                            role="status"
                            className="vb-in rounded-2xl bg-amber-400/10 p-4 ring-1 ring-amber-300/20"
                        >
                            <p className="flex items-center gap-2 font-medium text-amber-100">
                                <Loader2 className="h-4 w-4 animate-spin" />
                                Processing your notes
                            </p>
                            <p className="mt-1 text-sm text-amber-200/80">
                                The assistant is reading them, pulling out key facts
                                and indexing them for search. This can take a moment.
                            </p>
                            <div className="relative mt-3 h-1 overflow-hidden rounded-full bg-amber-300/15">
                                <div
                                    className="absolute inset-y-0 w-2/5 rounded-full bg-amber-300"
                                    style={{ animation: "vb-slide 1.4s ease-in-out infinite" }}
                                />
                            </div>
                        </div>
                    )}

                    <div className="flex items-center justify-between">
                        <h2 className="vb-display text-xl font-semibold tracking-tight 2xl:text-2xl">
                            Saved notes
                        </h2>

                        <span className="text-sm text-zinc-500">
                            {documents.length}{" "}
                            {documents.length === 1 ? "document" : "documents"}
                        </span>
                    </div>

                    {/* loading skeleton */}
                    {loading && (
                        <div className="space-y-4" aria-label="Loading your knowledge">
                            {[0, 1, 2].map((i) => (
                                <div
                                    key={i}
                                    className="vb-skeleton h-24 rounded-2xl bg-white/4"
                                />
                            ))}
                        </div>
                    )}

                    {/* empty */}
                    {!loading && !error && !documents.length && (
                        <div className="grid place-items-center rounded-2xl border border-dashed border-white/15 px-6 py-14 text-center">
                            <BookOpen className="h-6 w-6 text-zinc-500" />
                            <p className="vb-display mt-4 text-lg text-zinc-300">
                                Nothing here yet
                            </p>
                            <p className="mt-1 max-w-xs text-sm text-zinc-500">
                                Write your first note to get started. Your
                                background and current projects are a good place
                                to begin.
                            </p>
                        </div>
                    )}

                    {/* documents */}
                    {!loading && documents.length > 0 && (
                        <ul className="divide-y divide-white/10 border-y border-white/10">
                            {documents.map((doc) => {
                                const isProcessing = processingId === doc.id;
                                const confirming = confirmId === doc.id;

                                const preview =
                                    doc.raw_text.length > 500
                                        ? doc.raw_text.slice(0, 500) + "…"
                                        : doc.raw_text;

                                return (
                                    <li key={doc.id} className="relative py-5">
                                        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-3">
                                            <div className="min-w-0 flex-1">
                                                <h3
                                                    dir="auto"
                                                    className={`wrap-break-word text-lg font-semibold tracking-tight 2xl:text-xl ${
                                                        RTL.test(doc.title) ? "vb-urdu" : "vb-display"
                                                    }`}
                                                >
                                                    {doc.title}
                                                </h3>
                                                <p className="mt-0.5 text-xs text-zinc-500">
                                                    {doc.raw_text.length.toLocaleString()} characters
                                                </p>
                                            </div>

                                            {confirming ? (
                                                <div className="vb-fade flex items-center gap-2">
                                                    <span className="text-sm text-zinc-300">
                                                        Delete this document?
                                                    </span>
                                                    <button
                                                        type="button"
                                                        disabled={busy}
                                                        onClick={() => {
                                                            void handleDelete(doc.id);
                                                        }}
                                                        className="vb-focus h-9 rounded-full bg-red-500 px-4 text-sm font-medium text-white transition hover:bg-red-400 disabled:opacity-50"
                                                    >
                                                        Delete
                                                    </button>
                                                    <button
                                                        type="button"
                                                        onClick={() => setConfirmId(null)}
                                                        className="vb-focus h-9 rounded-full px-4 text-sm text-zinc-300 ring-1 ring-white/15 transition hover:bg-white/[0.07]"
                                                    >
                                                        Keep
                                                    </button>
                                                </div>
                                            ) : (
                                                <div className="flex items-center gap-1">
                                                    <button
                                                        type="button"
                                                        disabled={busy || loading}
                                                        onClick={() => {
                                                            void handleProcess(doc.id);
                                                        }}
                                                        className="vb-focus mr-1 inline-flex h-9 items-center gap-1.5 rounded-full bg-white/10 px-3.5 text-sm text-zinc-100 transition hover:bg-white/15 disabled:pointer-events-none disabled:opacity-40"
                                                    >
                                                        {isProcessing ? (
                                                            <>
                                                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                                                                Processing
                                                            </>
                                                        ) : (
                                                            <>
                                                                <Play className="h-3.5 w-3.5" />
                                                                Process
                                                            </>
                                                        )}
                                                    </button>

                                                    <button
                                                        type="button"
                                                        disabled={busy || loading}
                                                        onClick={() => startEditing(doc)}
                                                        aria-label={`Edit ${doc.title}`}
                                                        title="Edit"
                                                        className="vb-focus grid h-9 w-9 place-items-center rounded-full text-zinc-400 transition hover:bg-white/10 hover:text-white disabled:pointer-events-none disabled:opacity-40"
                                                    >
                                                        <Pencil className="h-4 w-4" />
                                                    </button>

                                                    <button
                                                        type="button"
                                                        disabled={busy || loading}
                                                        onClick={() => setConfirmId(doc.id)}
                                                        aria-label={`Delete ${doc.title}`}
                                                        title="Delete"
                                                        className="vb-focus grid h-9 w-9 place-items-center rounded-full text-zinc-400 transition hover:bg-red-500/15 hover:text-red-300 disabled:pointer-events-none disabled:opacity-40"
                                                    >
                                                        <Trash2 className="h-4 w-4" />
                                                    </button>
                                                </div>
                                            )}
                                        </div>

                                        <p
                                            dir="auto"
                                            className={`mt-3 line-clamp-3 whitespace-pre-wrap wrap-break-word text-[15px] leading-relaxed text-zinc-400 2xl:text-lg ${
                                                RTL.test(doc.raw_text) ? "vb-urdu" : ""
                                            }`}
                                        >
                                            {preview}
                                        </p>

                                        {isProcessing && (
                                            <div className="vb-fade mt-4 space-y-2">
                                                <div className="relative h-0.5 overflow-hidden rounded-full bg-amber-300/15">
                                                    <div
                                                        className="absolute inset-y-0 w-2/5 rounded-full bg-amber-300"
                                                        style={{
                                                            animation: "vb-slide 1.4s ease-in-out infinite",
                                                        }}
                                                    />
                                                </div>
                                                <p className="text-sm text-amber-300">
                                                    Extracting facts and creating embeddings...
                                                </p>
                                            </div>
                                        )}
                                    </li>
                                );
                            })}
                        </ul>
                    )}
                </div>
            </div>
        </section>
    );
}

// ============================
// AUTHENTICATED PAGE
// ============================

function Splash({ label }: { label: string }) {
    return (
        <div className="grid min-h-[60dvh] flex-1 place-items-center" role="status">
            <div className="flex flex-col items-center gap-4 text-zinc-500">
                <div className="h-12 w-12 animate-pulse rounded-full bg-white/10" />
                <p className="text-sm">{label}</p>
            </div>
        </div>
    );
}

function AuthenticatedKnowledgePage() {
    const { isLoaded, isSignedIn, userId, sessionId } = useAuth();

    if (!isLoaded) {
        return <Splash label="Loading session..." />;
    }

    if (!isSignedIn) {
        return (
            <div className="grid min-h-[60dvh] flex-1 place-items-center p-6">
                <div className="flex max-w-sm flex-col items-center gap-5 text-center">
                    <span className="grid h-14 w-14 place-items-center rounded-full bg-white/6 ring-1 ring-white/10">
                        <Lock className="h-6 w-6 text-zinc-300" />
                    </span>

                    <div>
                        <h1 className="vb-display text-2xl font-semibold tracking-tight">
                            Sign in to manage your knowledge
                        </h1>
                        <p className="mt-2 text-zinc-400">
                            Your notes belong to your account, so we need to know
                            who you are first.
                        </p>
                    </div>

                    <SignInButton mode="modal">
                        <button className="vb-focus h-12 rounded-full bg-white px-7 text-sm font-medium text-zinc-950 transition hover:bg-zinc-200 active:scale-[.98]">
                            Sign in
                        </button>
                    </SignInButton>
                </div>
            </div>
        );
    }

    return <KnowledgeManager key={`${userId}:${sessionId}`} />;
}

// ============================
// PAGE ENTRY POINT
// ============================

export default function KnowledgePage() {
    return (
        <Suspense fallback={<Splash label="Loading knowledge base..." />}>
            <AuthenticatedKnowledgePage />
        </Suspense>
    );
}
