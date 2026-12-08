from collections.abc import Callable

from app.agents.prompts import AGENT_PROMPTS
from app.llm.client import complete
from app.llm.router import Provider
from app.tools.registry import TOOL_SCHEMA, execute_tool, parse_arguments, preview_tool, public_arguments

TEMPERATURE = {"research": 0.2, "plan": 0.3, "write": 0.4}


def read_tool_calls(message) -> list[dict]:
    calls = []
    for call in getattr(message, "tool_calls", None) or []:
        function = getattr(call, "function", None)
        name = getattr(function, "name", None) or getattr(call, "name", "")
        arguments = getattr(function, "arguments", None)
        if arguments is None:
            arguments = getattr(call, "arguments", "{}")
        calls.append(
            {
                "id": getattr(call, "id", None) or f"call_{name}",
                "name": name,
                "arguments": arguments or "{}",
            }
        )
    return calls


def assistant_message(message, calls: list[dict]) -> dict:
    payload: dict = {"role": "assistant", "content": message.content or None}
    if calls:
        payload["tool_calls"] = [
            {
                "id": call["id"],
                "type": "function",
                "function": {"name": call["name"], "arguments": call["arguments"]},
            }
            for call in calls
        ]
    return payload


def flatten_messages(messages: list[dict]) -> list[dict]:
    system = [message for message in messages if message.get("role") == "system"]
    lines = []
    for message in messages:
        role = message.get("role")
        if role == "system":
            continue
        content = message.get("content") or ""
        if role == "tool":
            lines.append(f"Tool result:\n{content}")
        elif content:
            lines.append(f"{role}: {content}")
    return [*system, {"role": "user", "content": "\n\n".join(lines) or "Continue."}]


def _has_tool_transcript(messages: list[dict]) -> bool:
    return any(message.get("role") == "tool" or message.get("tool_calls") for message in messages)


async def _complete(provider: Provider, messages: list[dict], *, temperature: float, max_tokens: int):
    try:
        return await complete(
            provider,
            messages,
            tools=TOOL_SCHEMA,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except Exception as exc:
        if not _has_tool_transcript(messages):
            raise
        try:
            return await complete(
                provider,
                flatten_messages(messages),
                tools=None,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception:
            raise exc


async def run_agent(
    *,
    provider: Provider,
    agent: str,
    history: list[dict],
    task_input: str,
    emit: Callable[[dict], None],
) -> tuple[str, list[dict], list[dict]]:
    messages = [
        {"role": "system", "content": AGENT_PROMPTS[agent]},
        *history,
        {"role": "user", "content": task_input},
    ]
    temperature = TEMPERATURE.get(agent, 0.2)
    tool_events: list[dict] = []
    sources: list[dict] = []
    output = ""

    for _ in range(4):
        completion = await _complete(provider, messages, temperature=temperature, max_tokens=1400)
        if not completion.choices:
            raise RuntimeError("The model returned no choices.")
        message = completion.choices[0].message
        calls = read_tool_calls(message)
        if not calls:
            output = (message.content or "").strip()
            break
        messages.append(assistant_message(message, calls))
        for call in calls:
            arguments = parse_arguments(call["arguments"])
            result, hits = await execute_tool(call["name"], arguments)
            event = {
                "name": call["name"],
                "arguments": public_arguments(call["name"], arguments),
                "preview": preview_tool(call["name"], result),
                "agent": agent,
            }
            tool_events.append(event)
            emit({**event, "sources": hits})
            sources.extend(hits)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result[:6000]})
    else:
        output = ""

    if not output:
        completion = await complete(
            provider,
            flatten_messages(messages),
            tools=None,
            temperature=temperature,
            max_tokens=1400,
        )
        if completion.choices:
            output = (completion.choices[0].message.content or "").strip()
    return output or "The model returned an empty response.", tool_events, sources
