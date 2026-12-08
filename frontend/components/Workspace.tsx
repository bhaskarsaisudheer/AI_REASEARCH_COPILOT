"use client";

import { useEffect, useRef, useState } from "react";
import {
  apiUrl,
  createDocument,
  createSession,
  deleteDocument,
  deleteSession,
  getStatus,
  listDocuments,
  listMessages,
  listSessions,
  streamRun,
} from "@/lib/api";
import { stageLabel } from "@/lib/format";
import type { LiveRun, Message, ResearchDocument, RunEvent, Session, Source, SystemStatus, Trace } from "@/lib/types";
import { Composer } from "./Composer";
import { Inspector } from "./Inspector";
import { Sidebar } from "./Sidebar";
import { Transcript } from "./Transcript";

function emptyLive(): LiveRun {
  return { stage: "routing", reason: "", tasks: [], steps: [], sources: [], memoryPreview: "" };
}

function mergeSources(current: Source[], extra: Source[] = []) {
  const seen = new Set(current.map((item) => `${item.document_id}:${item.chunk_index ?? 0}`));
  const next = [...current];
  for (const hit of extra) {
    const key = `${hit.document_id}:${hit.chunk_index ?? 0}`;
    if (seen.has(key)) continue;
    seen.add(key);
    next.push(hit);
  }
  return next;
}

function applyEvent(
  event: RunEvent,
  setLive: (value: LiveRun | null | ((current: LiveRun | null) => LiveRun | null)) => void,
  setError: (value: string) => void,
) {
  if (event.event === "status") {
    setLive((current) => ({ ...(current ?? emptyLive()), stage: event.data.stage }));
  } else if (event.event === "route") {
    setLive((current) => ({ ...(current ?? emptyLive()), tasks: event.data.tasks, reason: event.data.reason }));
  } else if (event.event === "tool") {
    setLive((current) => {
      const base = current ?? emptyLive();
      const sources = mergeSources(base.sources, event.data.sources);
      if (!base.steps.length || event.data.agent === "memory") {
        return { ...base, sources, memoryPreview: event.data.preview };
      }
      const steps = base.steps.map((step, index) =>
        index === base.steps.length - 1
          ? {
              ...step,
              tools: [
                ...step.tools,
                { name: event.data.name, arguments: event.data.arguments, preview: event.data.preview },
              ],
            }
          : step,
      );
      return { ...base, sources, steps };
    });
  } else if (event.event === "step" && event.data.status === "start") {
    setLive((current) => ({
      ...(current ?? emptyLive()),
      stage: event.data.agent,
      steps: [
        ...(current ?? emptyLive()).steps,
        {
          agent: event.data.agent,
          provider: event.data.provider,
          model: event.data.model,
          output: "",
          tools: [],
          status: "start",
        },
      ],
    }));
  } else if (event.event === "step") {
    setLive((current) => ({
      ...(current ?? emptyLive()),
      steps: (current ?? emptyLive()).steps.map((step) =>
        step.agent === event.data.agent && step.status !== "done"
          ? {
              ...step,
              status: "done",
              output: event.data.output ?? step.output,
              tools: event.data.tools ?? step.tools,
            }
          : step,
      ),
    }));
  } else if (event.event === "error") {
    setError(event.data.detail);
  }
}

export function Workspace() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [documents, setDocuments] = useState<ResearchDocument[]>([]);
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [live, setLive] = useState<LiveRun | null>(null);
  const [runError, setRunError] = useState("");
  const [bootError, setBootError] = useState("");
  const runToken = useRef(0);
  const runningRef = useRef(false);

  useEffect(() => {
    void refreshDesk();
  }, []);

  useEffect(() => {
    if (!activeId && sessions[0] && !runningRef.current) {
      setActiveId(sessions[0].id);
    }
  }, [sessions, activeId]);

  useEffect(() => {
    if (!activeId || runningRef.current) {
      if (!activeId) setMessages([]);
      return;
    }
    let cancelled = false;
    listMessages(activeId)
      .then((rows) => {
        if (!cancelled) setMessages(rows);
      })
      .catch((error: Error) => {
        if (!cancelled) setBootError(error.message);
      });
    return () => {
      cancelled = true;
    };
  }, [activeId]);

  useEffect(() => {
    const last = [...messages].reverse().find((message) => message.role === "assistant");
    setSelectedId(last?.id ?? null);
  }, [messages]);

  async function refreshDesk() {
    try {
      const [nextSessions, nextDocuments, nextStatus] = await Promise.all([
        listSessions(),
        listDocuments(),
        getStatus(),
      ]);
      setSessions(nextSessions);
      setDocuments(nextDocuments);
      setStatus(nextStatus);
      setBootError("");
    } catch (error) {
      setBootError(`The API at ${apiUrl()} is not responding. Start the backend and retry.`);
      console.error(error);
    }
  }

  function selectSession(id: string) {
    runToken.current += 1;
    runningRef.current = false;
    setRunning(false);
    setLive(null);
    setRunError("");
    setActiveId(id);
  }

  async function startSession() {
    const created = await createSession("New research");
    setSessions((current) => [created, ...current]);
    setActiveId(created.id);
    setMessages([]);
  }

  async function removeSession(id: string) {
    const session = sessions.find((item) => item.id === id);
    if (!window.confirm(`Delete “${session?.title ?? "this session"}”?`)) return;
    const remaining = sessions.filter((item) => item.id !== id);
    setSessions(remaining);
    if (activeId === id) {
      runningRef.current = false;
      setRunning(false);
      setActiveId(remaining[0]?.id ?? null);
    }
    await deleteSession(id);
  }

  async function send(text: string) {
    const cleaned = text.trim();
    if (!cleaned || runningRef.current) return;
    const token = ++runToken.current;
    runningRef.current = true;
    setRunning(true);
    setRunError("");
    setLive(emptyLive());
    let sessionId = activeId;
    try {
      if (!sessionId) {
        const created = await createSession("New research");
        sessionId = created.id;
        setSessions((current) => [created, ...current.filter((session) => session.id !== created.id)]);
        setActiveId(created.id);
      }
      if (token !== runToken.current) return;
      setMessages((current) => [
        ...current,
        { id: `local-${token}`, role: "user", content: cleaned, created_at: new Date().toISOString() },
      ]);
      await streamRun(sessionId, cleaned, (event) => {
        if (token !== runToken.current) return;
        applyEvent(event, setLive, setRunError);
      });
    } catch (error) {
      if (token === runToken.current) {
        setRunError(error instanceof Error ? error.message : "The run failed.");
      }
    } finally {
      if (token === runToken.current) {
        runningRef.current = false;
        setRunning(false);
        setLive(null);
        if (sessionId) {
          try {
            const [rows, nextSessions, nextStatus, nextDocuments] = await Promise.all([
              listMessages(sessionId),
              listSessions(),
              getStatus(),
              listDocuments(),
            ]);
            if (token === runToken.current) {
              setMessages(rows);
              setSessions(nextSessions);
              setStatus(nextStatus);
              setDocuments(nextDocuments);
            }
          } catch (error) {
            if (token === runToken.current) {
              setRunError(error instanceof Error ? error.message : "The desk could not refresh.");
            }
          }
        }
      }
    }
  }

  async function ingest(input: { title: string; content: string; source: string }) {
    await createDocument(input);
    setDocuments(await listDocuments());
    setStatus(await getStatus());
  }

  async function removeDocument(id: string) {
    const doc = documents.find((item) => item.id === id);
    if (!window.confirm(`Remove “${doc?.title ?? "this document"}” from memory?`)) return;
    await deleteDocument(id);
    setDocuments((current) => current.filter((doc) => doc.id !== id));
    const nextStatus = await getStatus();
    setStatus(nextStatus);
  }

  const selected = messages.find((message) => message.id === selectedId);
  const trace: Trace | null = selected?.trace ?? null;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="mark" aria-hidden="true">
            R
          </span>
          <div>
            <strong>Research Copilot</strong>
            <p>Multi-agent desk</p>
          </div>
        </div>
        <div className="pills">
          <span className="mode">{status?.routing_mode ?? "auto"}</span>
          <button type="button" className={status?.providers.openai.configured ? "pill on" : "pill"} onClick={() => void refreshDesk()} title={status?.providers.openai.model}>
            <i /> OpenAI
          </button>
          <button type="button" className={status?.providers.llama.reachable ? "pill on" : "pill"} onClick={() => void refreshDesk()} title={status?.providers.llama.model}>
            <i /> Llama
          </button>
        </div>
      </header>
      {bootError && (
        <div className="boot-error">
          <p>{bootError}</p>
          <button type="button" onClick={() => void refreshDesk()}>
            Retry
          </button>
        </div>
      )}
      <div className="workspace">
        <Sidebar
          sessions={sessions}
          activeId={activeId}
          onSelect={selectSession}
          onCreate={() => void startSession().catch((error: Error) => setBootError(error.message))}
          onDelete={(id) => void removeSession(id).catch((error: Error) => setBootError(error.message))}
        />
        <section className="thread">
          <Transcript
            messages={messages}
            running={running}
            stageLabel={stageLabel(live?.stage || "routing")}
            error={runError}
            selectedId={selectedId}
            onSelect={setSelectedId}
            onStarter={(prompt) => void send(prompt)}
          />
          <Composer running={running} onSend={(text) => void send(text)} />
        </section>
        <Inspector
          running={running}
          live={live}
          trace={trace}
          documents={documents}
          chunks={status?.memory_chunks ?? 0}
          onIngest={ingest}
          onDelete={(id) => void removeDocument(id)}
        />
      </div>
    </div>
  );
}
