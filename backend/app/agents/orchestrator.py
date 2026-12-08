import asyncio
import json
import logging
from collections.abc import AsyncIterator

from app.agents.prompts import ROUTER_PROMPT
from app.agents.runner import run_agent
from app.agents.tasks import (
    build_task_input,
    keyword_tasks,
    normalize_tasks,
    parse_route,
    preview_hits,
    retrieval_only_answer,
)
from app.llm.client import complete
from app.llm.router import Provider, model_name, probe_providers, select_provider
from app.models import Message, ResearchSession, utcnow
from app.schemas import MessageOut

logger = logging.getLogger("copilot.orchestrator")

SECTION_TITLES = {"research": "Research", "plan": "Plan", "write": "Draft"}


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def history_payload(messages: list[Message]) -> list[dict]:
    payload = []
    for message in messages[-8:]:
        if message.role not in {"user", "assistant"}:
            continue
        payload.append({"role": message.role, "content": message.content[:4000]})
    return payload


def add_sources(bucket: list[dict], hits: list[dict]) -> None:
    seen = {(item.get("document_id"), item.get("chunk_index")) for item in bucket}
    for hit in hits:
        key = (hit.get("document_id"), hit.get("chunk_index"))
        if key in seen or not hit.get("document_id"):
            continue
        seen.add(key)
        bucket.append(hit)


def assemble(steps: list[dict]) -> str:
    if len(steps) == 1:
        return steps[0]["output"]
    parts = [f"## {SECTION_TITLES.get(step['agent'], step['agent'].title())}\n\n{step['output']}" for step in steps]
    return "\n\n".join(parts)


async def classify(provider: Provider, content: str, history: list[dict]) -> str:
    messages = [
        {"role": "system", "content": ROUTER_PROMPT},
        *history,
        {"role": "user", "content": content},
    ]
    completion = await complete(provider, messages, temperature=0, max_tokens=220, json_mode=True)
    if not completion.choices:
        return ""
    return completion.choices[0].message.content or ""


async def choose_tasks(content: str, history: list[dict], has_history: bool, status) -> tuple[list[str], str]:
    from app.config import get_settings

    mode = get_settings().routing_mode
    if mode in {"openai", "llama"} or status.openai or status.llama:
        provider = select_provider("route", status)
        try:
            raw = await classify(provider, content, history)
            tasks, reason = parse_route(raw)
        except Exception:
            logger.exception("agent router failed; using the request wording")
            tasks, reason = [], ""
        if not tasks:
            tasks = keyword_tasks(content)
            reason = reason or "Routed from the wording of the request."
        return normalize_tasks(tasks, has_history=has_history), reason
    return ["research"], "No language model is configured, so this turn only retrieves semantic memory."


async def stream_run(db, store, session: ResearchSession, content: str) -> AsyncIterator[str]:
    prior = (
        db.query(Message)
        .filter(Message.session_id == session.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    has_history = any(message.role == "assistant" for message in prior)
    history = history_payload(prior)
    if session.title in {"New research", "Untitled"}:
        session.title = content.splitlines()[0][:72]
    session.updated_at = utcnow()
    db.add(Message(session_id=session.id, role="user", content=content))
    db.commit()
    session_id = session.id

    yield sse("status", {"stage": "routing"})
    status = await probe_providers()
    tasks, reason = await choose_tasks(content, history, has_history, status)
    logger.info("run session=%s tasks=%s", session_id, ",".join(tasks))
    yield sse("route", {"tasks": tasks, "reason": reason})

    yield sse("status", {"stage": "retrieving"})
    hits = await asyncio.to_thread(store.search, content, 6)
    sources: list[dict] = []
    add_sources(sources, hits)
    yield sse(
        "tool",
        {
            "name": "search_memory",
            "agent": "memory",
            "arguments": {"query": content[:500], "k": 6},
            "preview": preview_hits(hits),
            "sources": hits,
        },
    )

    prior_steps: list[dict] = []
    trace_steps: list[dict] = []
    models: list[str] = []
    for task in tasks:
        provider = select_provider(task, status)
        model = model_name(provider)
        models.append(model)
        yield sse(
            "step",
            {"agent": task, "status": "start", "model": model, "provider": provider.value, "output": "", "tools": []},
        )
        if provider == Provider.retrieval:
            output = retrieval_only_answer(content, hits)
            tool_events: list[dict] = []
        else:
            queue: asyncio.Queue = asyncio.Queue()

            def emit(event: dict, pending: asyncio.Queue = queue) -> None:
                pending.put_nowait(event)

            worker = asyncio.create_task(
                run_agent(
                    provider=provider,
                    agent=task,
                    history=history,
                    task_input=build_task_input(content, hits, prior_steps),
                    emit=emit,
                )
            )
            while not worker.done() or not queue.empty():
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=0.2)
                except asyncio.TimeoutError:
                    continue
                if event.get("sources"):
                    add_sources(sources, event["sources"])
                yield sse("tool", event)
            output, tool_events, extra_sources = await worker
            add_sources(sources, extra_sources)

        prior_steps.append({"agent": task, "output": output})
        trace_steps.append(
            {
                "agent": task,
                "provider": provider.value,
                "model": model,
                "output": output,
                "tools": tool_events,
            }
        )
        yield sse(
            "step",
            {
                "agent": task,
                "status": "done",
                "model": model,
                "provider": provider.value,
                "output": output,
                "tools": tool_events,
            },
        )

    final = assemble(prior_steps)
    stored = db.get(ResearchSession, session_id)
    if stored is None:
        raise RuntimeError("Session disappeared during the run.")
    stored.updated_at = utcnow()
    message = Message(
        session_id=session_id,
        role="assistant",
        content=final,
        agent="+".join(tasks)[:80],
        model=" + ".join(dict.fromkeys(models))[:160],
        trace={"tasks": tasks, "reason": reason, "steps": trace_steps, "sources": sources},
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    yield sse("done", {"message": MessageOut.model_validate(message).model_dump(mode="json")})
