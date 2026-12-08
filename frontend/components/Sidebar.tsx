import type { Session } from "@/lib/types";
import { formatWhen } from "@/lib/format";

export function Sidebar({
  sessions,
  activeId,
  onSelect,
  onCreate,
  onDelete,
}: {
  sessions: Session[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onDelete: (id: string) => void;
}) {
  return (
    <aside className="sidebar">
      <div className="side-head">
        <p className="eyebrow">Sessions</p>
        <button className="text-button" onClick={onCreate} type="button">
          New
        </button>
      </div>
      <div className="session-list">
        {sessions.length === 0 && <p className="muted">No sessions yet. Start one from the desk.</p>}
        {sessions.map((session) => (
          <div key={session.id} className={session.id === activeId ? "session active" : "session"}>
            <button className="session-open" type="button" onClick={() => onSelect(session.id)}>
              <span className="session-title">{session.title}</span>
              <span className="session-time">{formatWhen(session.updated_at)}</span>
            </button>
            <button
              className="session-delete"
              type="button"
              aria-label={`Delete ${session.title}`}
              onClick={() => onDelete(session.id)}
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </aside>
  );
}
