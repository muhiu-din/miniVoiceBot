"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "@clerk/nextjs";

import {
  listKnowledge,
  createKnowledge,
  updateKnowledge,
  deleteKnowledge,
  processKnowledge,
} from "../lib/knowledge";

import type { KnowledgeDocument, DocumentInput } from "../lib/knowledge";

export function useKnowledge() {
  const [processingId, setProcessingId] = useState<string | null>(null);

  const [processingMessage, setProcessingMessage] = useState("");

  const { getToken } = useAuth();

  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);

  const [loading, setLoading] = useState(true);

  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");

  const operationLock = useRef(false);

  // ============================
  // OBTAIN SESSION TOKEN
  // ============================

  const requireToken = useCallback(async () => {
    const token = await getToken({
      skipCache: true,
    });

    if (!token) {
      throw new Error("Authentication required");
    }

    return token;
  }, [getToken]);

  // ============================
  // LOAD KNOWLEDGE
  // ============================

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const token = await requireToken();

        const result = await listKnowledge(token);

        if (!cancelled) {
          setDocuments(result.documents);
          setError("");
        }
      } catch (error) {
        if (!cancelled) {
          setError(
            error instanceof Error ? error.message : "Unable to load knowledge",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => {
      cancelled = true;
    };
  }, [requireToken]);

  // ============================
  // RUN MUTATION
  // ============================

  async function mutate(
    action: (token: string) => Promise<void>,
  ): Promise<boolean> {
    if (operationLock.current) {
      return false;
    }

    operationLock.current = true;

    setBusy(true);
    setError("");

    try {
      const token = await requireToken();

      await action(token);

      return true;
    } catch (error) {
      setError(error instanceof Error ? error.message : "Operation failed");

      return false;
    } finally {
      operationLock.current = false;

      setBusy(false);
    }
  }

  // ============================
  // CREATE
  // ============================

  function addDocument(data: DocumentInput) {
    return mutate(async (token) => {
      const document = await createKnowledge(token, data);

      setDocuments((previous) => [document, ...previous]);
    });
  }

  // ============================
  // UPDATE
  // ============================

  function editDocument(id: string, data: Partial<DocumentInput>) {
    return mutate(async (token) => {
      const updated = await updateKnowledge(token, id, data);

      setDocuments((previous) =>
        previous.map((document) => (document.id === id ? updated : document)),
      );
    });
  }

  // ============================
  // DELETE
  // ============================

  function removeDocument(id: string) {
    return mutate(async (token) => {
      await deleteKnowledge(token, id);

      setDocuments((previous) =>
        previous.filter((document) => document.id !== id),
      );
    });
  }
  async function processDocument(id: string) {

    if (operationLock.current) {
        return false;
    }

    setProcessingId(id);

    setProcessingMessage("");

    try {

        return await mutate(async token => {

            const result = await processKnowledge(
                token,
                id
            );

            setProcessingMessage(

                `Knowledge processed: ${result.facts_count} facts, ` +

                `${result.chunks_count} chunks and ` +

                `${result.vectors.new_vectors} newly indexed vectors.` +
                (result.extraction_mode === "raw_text_only"
                    ? " The full note is searchable; structured fact extraction was skipped because it is long."
                    : result.skipped_extraction_parts > 0
                      ? ` Fact extraction skipped ${result.skipped_extraction_parts} parts; the full document is still searchable.`
                      : "")

            );
        });

    } finally {

        setProcessingId(null);
    }
}

return {

    documents,

    loading,

    busy,

    error,

    addDocument,

    editDocument,

    removeDocument,

    processDocument,

    processingId,

    processingMessage
};
}
