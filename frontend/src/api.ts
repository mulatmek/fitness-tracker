import { queryClient } from "./query";
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 65000);
  try {
    const response = await fetch("/api/v1" + path, {
      method,
      signal: controller.signal,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!response.ok) {
      const data = await response
        .json()
        .catch(() => ({ message: "Connection failed" }));
      throw new ApiError(response.status, data.message || "Request failed");
    }
    if (method !== "GET") void queryClient.invalidateQueries();
    return response.status === 204 ? (undefined as T) : await response.json();
  } finally {
    clearTimeout(timeout);
  }
}
export const operation = (version: number) => ({
  expected_version: version,
  client_request_id: crypto.randomUUID(),
});
export async function downloadJson() {
  const data = await api<unknown>("/exports/json");
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = "fitness-backup.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
