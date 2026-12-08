import json
import re

TASK_ORDER = ("research", "plan", "write")


def parse_route(text: str) -> tuple[list[str], str]:
    raw = text.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.IGNORECASE | re.MULTILINE).strip()
    data = None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
            except json.JSONDecodeError:
                data = None
    if not isinstance(data, dict):
        return [], ""
    tasks = data.get("tasks") or []
    if isinstance(tasks, str):
        tasks = [tasks]
    if not isinstance(tasks, list):
        tasks = []
    reason = data.get("reason") if isinstance(data.get("reason"), str) else ""
    return [task for task in tasks if isinstance(task, str)], reason


def keyword_tasks(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    if any(word in lowered for word in ("plan", "roadmap", "schedule", "milestone")):
        found.append("plan")
    if any(word in lowered for word in ("write", "draft", "brief", "article", "report", "rewrite", "summar")):
        found.append("write")
    if any(word in lowered for word in ("research", "what", "how", "why", "compare", "explain", "find")):
        found.append("research")
    return found or ["research"]


def normalize_tasks(tasks: list[str], *, has_history: bool) -> list[str]:
    picked: list[str] = []
    for task in tasks:
        name = task.strip().lower()
        if name in TASK_ORDER and name not in picked:
            picked.append(name)
    if not picked:
        picked = ["research"]
    if not has_history and any(name in picked for name in ("plan", "write")) and "research" not in picked:
        picked.append("research")
    return [name for name in TASK_ORDER if name in picked]


def format_hits(hits: list[dict]) -> str:
    blocks = []
    for index, hit in enumerate(hits, start=1):
        blocks.append(
            f"[{index}] {hit['title']} | source: {hit['source']} | score: {hit['score']:.2f}\n{hit['excerpt']}"
        )
    return "\n\n".join(blocks)


def preview_hits(hits: list[dict]) -> str:
    if not hits:
        return "No matching memory."
    lines = [f"{hit['title']} ({hit['score']:.2f}): {hit['excerpt'][:160]}" for hit in hits[:3]]
    return "\n".join(lines)


def retrieval_only_answer(goal: str, hits: list[dict]) -> str:
    header = (
        "This turn used semantic memory only. "
        "Add an OpenAI API key or start Llama 3.3 to generate research, plans, and drafts."
    )
    if not hits:
        return (
            f"{header}\n\n"
            "Semantic memory has no matching passages yet. Add a source in the Memory tab and ask again.\n\n"
            f"Request: {goal}"
        )
    lines = [header, "", f"Request: {goal}", "", "## Retrieved passages"]
    for index, hit in enumerate(hits, start=1):
        lines.append(f"### {index}. {hit['title']}")
        lines.append(str(hit["excerpt"]).strip())
        lines.append("")
    return "\n".join(lines).strip()


def build_task_input(goal: str, hits: list[dict], prior: list[dict]) -> str:
    memory = format_hits(hits) if hits else "No retrieved memory."
    done = "\n\n".join(f"[{item['agent']}]\n{item['output']}" for item in prior) or "Nothing yet."
    return f"User request:\n{goal}\n\nRetrieved memory:\n{memory}\n\nWork already completed in this turn:\n{done}"
