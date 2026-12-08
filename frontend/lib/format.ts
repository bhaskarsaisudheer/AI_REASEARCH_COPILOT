export const AGENT_LABEL: Record<string, string> = {
  research: "Research",
  plan: "Planning",
  write: "Writing",
  memory: "Memory",
};

export function agentLabel(agent?: string | null) {
  if (!agent) return "Copilot";
  return agent
    .split("+")
    .map((part) => AGENT_LABEL[part] || part)
    .join(" · ");
}

export function formatWhen(iso: string) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function stageLabel(stage: string) {
  const labels: Record<string, string> = {
    routing: "Choosing agents",
    retrieving: "Searching memory",
    research: "Researching",
    plan: "Planning",
    write: "Writing",
  };
  return labels[stage] || stage;
}
