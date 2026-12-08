import { useEffect, useState, type FormEvent } from "react";
import { agentLabel, stageLabel } from "@/lib/format";
import { searchMemory } from "@/lib/api";
import type { LiveRun, ResearchDocument, Source, Trace } from "@/lib/types";

export function Inspector({
  running,
  live,
  trace,
  documents,
  chunks,
  onIngest,
  onDelete,
}: {
  running: boolean;
  live: LiveRun | null;
  trace: Trace | null;
  documents: ResearchDocument[];
  chunks: number;
  onIngest: (input: { title: string; content: string; source: string }) => Promise<void>;
  onDelete: (id: string) => void;
}) {
  const [tab, setTab] = useState<"run" | "memory">("run");
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const [content, setContent] = useState("");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Source[]>([]);
  const [formError, setFormError] = useState("");
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    if (running) setTab("run");
  }, [running]);

  const view = running && live ? live : null;
  const steps = view ? view.steps : trace?.steps ?? [];
  const sources = view ? view.sources : trace?.sources ?? [];
  const tasks = view ? view.tasks : trace?.tasks ?? [];
  const reason = view ? view.reason : trace?.reason ?? "";
  const memoryPreview = view?.memoryPreview ?? "";

  async function ingest(event: FormEvent) {
    event.preventDefault();
    if (!title.trim() || !content.trim()) {
      setFormError("Add a title and the source text.");
      return;
    }
    setFormError("");
    await onIngest({ title: title.trim(), content: content.trim(), source: source.trim() || "upload" });
    setTitle("");
    setSource("");
    setContent("");
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      const result = await searchMemory(query.trim(), 5);
      setHits(result.hits);
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  return (
    <aside className="inspector">
      <div className="tabs">
        <button type="button" className={tab === "run" ? "on" : ""} onClick={() => setTab("run")}>
          This run
        </button>
        <button type="button" className={tab === "memory" ? "on" : ""} onClick={() => setTab("memory")}>
          Memory
        </button>
      </div>

      {tab === "run" ? (
        <div className="panel">
          {running && <p className="stage">{stageLabel(live?.stage || "routing")}</p>}
          {tasks.length > 0 && <p className="task-pills">{tasks.map((task) => agentLabel(task)).join("  ·  ")}</p>}
          {reason && <p className="reason">{reason}</p>}
          {memoryPreview && (
            <section>
              <h3>Memory search</h3>
              <p className="preview">{memoryPreview}</p>
            </section>
          )}
          {steps.length === 0 && !running && (
            <p className="muted">Agent steps, tool calls, and retrieved sources show up here after a turn.</p>
          )}
          <ol className="steps">
            {steps.map((step, index) => (
              <li key={`${step.agent}-${index}`}>
                <div className="step-head">
                  <strong>{agentLabel(step.agent)}</strong>
                  <span>
                    {step.model}
                    {step.status === "start" ? " · running" : ""}
                  </span>
                </div>
                {step.tools.map((tool, toolIndex) => (
                  <p key={`${tool.name}-${toolIndex}`} className="tool">
                    <span>{tool.name}</span>
                    {tool.preview}
                  </p>
                ))}
              </li>
            ))}
          </ol>
          {sources.length > 0 && (
            <section>
              <h3>Sources</h3>
              <ul className="sources">
                {sources.map((sourceHit) => (
                  <li key={`${sourceHit.document_id}-${sourceHit.chunk_index ?? 0}`}>
                    <div>
                      <strong>{sourceHit.title}</strong>
                      <span>{sourceHit.score.toFixed(2)}</span>
                    </div>
                    <p>{sourceHit.excerpt}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      ) : (
        <div className="panel">
          <form className="stack" onSubmit={ingest}>
            <label>
              Title
              <input value={title} onChange={(event) => setTitle(event.target.value)} />
            </label>
            <label>
              Source
              <input value={source} placeholder="paper, notes, url" onChange={(event) => setSource(event.target.value)} />
            </label>
            <label>
              Text
              <textarea rows={5} value={content} onChange={(event) => setContent(event.target.value)} />
            </label>
            <button type="submit">Add to memory</button>
          </form>
          {formError && <p className="banner">{formError}</p>}

          <form className="search-row" onSubmit={search}>
            <input
              value={query}
              placeholder="Search memory"
              aria-label="Search memory"
              onChange={(event) => setQuery(event.target.value)}
            />
            <button type="submit" disabled={searching}>
              {searching ? "…" : "Search"}
            </button>
          </form>
          {hits.length > 0 && (
            <ul className="sources">
              {hits.map((hit) => (
                <li key={`${hit.document_id}-${hit.chunk_index ?? 0}`}>
                  <div>
                    <strong>{hit.title}</strong>
                    <span>{hit.score.toFixed(2)}</span>
                  </div>
                  <p>{hit.excerpt}</p>
                </li>
              ))}
            </ul>
          )}

          <p className="eyebrow">{chunks} chunks indexed</p>
          <ul className="docs">
            {documents.map((doc) => (
              <li key={doc.id}>
                <div>
                  <strong>{doc.title}</strong>
                  <span>
                    {doc.source} · {doc.chunk_count}
                  </span>
                  <p>{doc.preview}</p>
                </div>
                <button type="button" onClick={() => onDelete(doc.id)} aria-label={`Remove ${doc.title}`}>
                  Remove
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </aside>
  );
}
