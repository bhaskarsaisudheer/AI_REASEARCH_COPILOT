import type { Message, ResearchDocument, RunEvent, Session, Source, SystemStatus } from "./types";

export function apiUrl() {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL;
  if (typeof window !== "undefined") {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return "http://127.0.0.1:8000";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiUrl()}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!response.ok) {
    let detail = response.statusText || "Request failed";
    try {
      detail = errorDetail(await response.json(), detail);
    } catch {
      detail = detail || "Request failed";
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

function errorDetail(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object" || !("detail" in body)) return fallback;
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) return String(item.msg);
        return "";
      })
      .filter(Boolean)
      .join(" ");
  }
  return fallback;
}

export function listSessions() {
  return request<Session[]>("/api/sessions");
}

export function createSession(title = "New research") {
  return request<Session>("/api/sessions", { method: "POST", body: JSON.stringify({ title }) });
}

export function deleteSession(id: string) {
  return request<void>(`/api/sessions/${id}`, { method: "DELETE" });
}

export function listMessages(id: string) {
  return request<Message[]>(`/api/sessions/${id}/messages`);
}

export function getStatus() {
  return request<SystemStatus>("/api/status");
}

export function listDocuments() {
  return request<ResearchDocument[]>("/api/documents");
}

export function createDocument(input: { title: string; content: string; source?: string }) {
  return request<ResearchDocument>("/api/documents", { method: "POST", body: JSON.stringify(input) });
}

export function deleteDocument(id: string) {
  return request<void>(`/api/documents/${id}`, { method: "DELETE" });
}

export function searchMemory(query: string, k = 5) {
  return request<{ hits: Source[] }>("/api/memory/search", {
    method: "POST",
    body: JSON.stringify({ query, k }),
  });
}

export async function streamRun(sessionId: string, content: string, onEvent: (event: RunEvent) => void) {
  const response = await fetch(`${apiUrl()}/api/sessions/${sessionId}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
  if (!response.ok || !response.body) {
    let detail = response.statusText || "The run failed";
    try {
      detail = errorDetail(await response.json(), detail);
    } catch {
      detail = detail || "The run failed";
    }
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      const parsed = parseSse(block);
      if (parsed) onEvent(parsed);
    }
  }
}

function parseSse(block: string): RunEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return null;
  try {
    const data = JSON.parse(dataLines.join("\n")) as RunEvent["data"];
    return { event, data } as RunEvent;
  } catch {
    return null;
  }
}
