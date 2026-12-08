import { useEffect, useRef } from "react";
import { agentLabel, formatWhen } from "@/lib/format";
import type { Message } from "@/lib/types";
import { MarkdownView } from "./MarkdownView";

const STARTERS = [
  "What do we already know about routing OpenAI and Llama 3.3?",
  "Plan a one-week evaluation of this research copilot.",
  "Write a short brief on using ChromaDB as long-term memory for agents.",
];

export function Transcript({
  messages,
  running,
  stageLabel,
  error,
  selectedId,
  onSelect,
  onStarter,
}: {
  messages: Message[];
  running: boolean;
  stageLabel: string;
  error: string;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onStarter: (text: string) => void;
}) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages, running, stageLabel, error]);

  return (
    <div className="messages">
      {messages.length === 0 && (
        <div className="welcome">
          <p className="eyebrow">Desk</p>
          <h2>Research, then plan, then write.</h2>
          <p>
            Three agents share each turn. They search ChromaDB memory, call tools when they need another
            passage, and route the work between OpenAI and Llama 3.3.
          </p>
          <div className="starters">
            {STARTERS.map((prompt) => (
              <button key={prompt} type="button" disabled={running} onClick={() => onStarter(prompt)}>
                {prompt}
              </button>
            ))}
          </div>
        </div>
      )}

      {messages.map((message) => {
        const who = message.role === "user" ? "You" : agentLabel(message.agent);
        const model = message.role === "assistant" && message.model ? ` · ${message.model}` : "";
        return (
          <article
            key={message.id}
            className={message.role === "user" ? "bubble user" : "bubble assistant"}
            data-selected={message.id === selectedId}
          >
            <header>
              <button
                type="button"
                className="who"
                onClick={() => message.role === "assistant" && onSelect(message.id)}
              >
                {who}
                {model}
              </button>
              <time dateTime={message.created_at}>{formatWhen(message.created_at)}</time>
            </header>
            {message.role === "assistant" ? <MarkdownView content={message.content} /> : <p>{message.content}</p>}
            {message.role === "assistant" && message.trace?.sources?.length ? (
              <ul className="source-row">
                {message.trace.sources.slice(0, 4).map((source) => (
                  <li key={`${source.document_id}-${source.chunk_index ?? 0}`}>
                    {source.title}
                    <span>{source.score.toFixed(2)}</span>
                  </li>
                ))}
              </ul>
            ) : null}
          </article>
        );
      })}

      {running && (
        <p className="live-line" aria-live="polite">
          <span className="pulse" />
          {stageLabel}
        </p>
      )}
      {error && <p className="banner">{error}</p>}
      <div ref={bottomRef} />
    </div>
  );
}
