const API_URL = process.env.NEXT_PUBLIC_API_URL;

// ============================
// AUTHENTICATED REQUEST
// ============================

export async function request<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  if (!API_URL) {
    throw new Error("API URL is missing");
  }

  const headers = new Headers(options.headers);

  headers.set("Authorization", `Bearer ${token}`);

  if (options.body) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    const error = await response.json().catch(() => null);

    throw new Error(
      typeof error?.detail === "string" ? error.detail : `Request failed: ${response.status}`,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}
