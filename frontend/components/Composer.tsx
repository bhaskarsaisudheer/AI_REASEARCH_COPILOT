import { useState } from "react";

export function Composer({
  running,
  onSend,
}: {
  running: boolean;
  onSend: (text: string) => void;
}) {
  const [value, setValue] = useState("");

  function submit() {
    const text = value.trim();
    if (!text || running) return;
    setValue("");
    onSend(text);
  }

  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <label className="sr-only" htmlFor="composer">
        Research request
      </label>
      <textarea
        id="composer"
        value={value}
        placeholder="Ask for research, a plan, or a draft…"
        rows={3}
        disabled={running}
        onChange={(event) => setValue(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            submit();
          }
        }}
      />
      <div className="composer-bar">
        <span>Enter to send · Shift+Enter for a new line</span>
        <button type="submit" disabled={running || !value.trim()}>
          {running ? "Working" : "Send"}
        </button>
      </div>
    </form>
  );
}
