export type KnowledgeDocument = {
    id: string;
    tenant_id: string;
    title: string;
    raw_text: string;
    created_at?: string;
};

export type DocumentInput = {
    title: string;
    raw_text: string;
};

type KnowledgeResponse = {
    count: number;
    documents: KnowledgeDocument[];
};


const API_URL = process.env.NEXT_PUBLIC_API_URL;


// ============================
// AUTHENTICATED REQUEST
// ============================

async function request<T>(
    path: string,
    token: string,
    options: RequestInit = {}
): Promise<T> {

    if (!API_URL) {
        throw new Error("API URL is missing");
    }

    const headers = new Headers(options.headers);

    headers.set(
        "Authorization",
        `Bearer ${token}`
    );

    if (options.body) {
        headers.set(
            "Content-Type",
            "application/json"
        );
    }

    const response = await fetch(
        `${API_URL}${path}`,
        {
            ...options,
            headers,
            cache: "no-store"
        }
    );


    if (!response.ok) {

        const error = await response.json()
            .catch(() => null);

        throw new Error(
            typeof error?.detail === "string"
                ? error.detail
                : `Request failed: ${response.status}`
        );
    }


    if (response.status === 204) {
        return undefined as T;
    }


    return response.json();
}


// ============================
// LIST DOCUMENTS
// ============================

export function listKnowledge(token: string) {

    return request<KnowledgeResponse>(
        "/knowledge",
        token
    );
}


// ============================
// CREATE DOCUMENT
// ============================

export function createKnowledge(
    token: string,
    data: DocumentInput
) {

    return request<KnowledgeDocument>(
        "/knowledge",
        token,
        {
            method: "POST",
            body: JSON.stringify(data)
        }
    );
}


// ============================
// UPDATE DOCUMENT
// ============================

export function updateKnowledge(
    token: string,
    id: string,
    data: Partial<DocumentInput>
) {

    return request<KnowledgeDocument>(
        `/knowledge/${encodeURIComponent(id)}`,
        token,
        {
            method: "PATCH",
            body: JSON.stringify(data)
        }
    );
}


// ============================
// DELETE DOCUMENT
// ============================

export function deleteKnowledge(
    token: string,
    id: string
) {

    return request<void>(
        `/knowledge/${encodeURIComponent(id)}`,
        token,
        {
            method: "DELETE"
        }
    );
}

export type ProcessingResult = {

    status: string;

    document_id: string;

    facts_count: number;

    chunks_count: number;
    segments_count: number;
    skipped_extraction_parts: number;
    extraction_mode: "structured" | "raw_text_only";

    vectors: {

        total_chunks: number;

        new_vectors: number;

        removed_vectors: number;

        stored_vectors: number;
    };
};


export function processKnowledge(
    token: string,
    id: string
) {

    return request<ProcessingResult>(

        `/knowledge/${encodeURIComponent(id)}/process`,

        token,

        {
            method: "POST"
        }
    );
}
