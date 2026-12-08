import asyncio
import json

from app.agents.tasks import preview_hits
from app.rag.store import get_store
from app.services.library import save_note

TOOL_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_memory",
            "description": "Search long-term research memory by meaning when the passages already in the prompt are not enough.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "A focused search query."},
                    "k": {"type": "integer", "description": "How many passages to return, from 1 to 8."},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_note",
            "description": "Save a durable research note into long-term memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["title", "content"],
                "additionalProperties": False,
            },
        },
    },
]


def parse_arguments(raw: str) -> dict:
    try:
        parsed = json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def public_arguments(name: str, arguments: dict) -> dict:
    if name == "save_note":
        return {
            "title": str(arguments.get("title") or "")[:200],
            "content": str(arguments.get("content") or "")[:400],
        }
    if name == "search_memory":
        return {"query": str(arguments.get("query") or "")[:500], "k": arguments.get("k", 4)}
    return {key: arguments[key] for key in list(arguments)[:8]}


def preview_tool(name: str, payload: str) -> str:
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return payload[:300]
    if name == "search_memory" and isinstance(data, list):
        return preview_hits(data)
    if name == "save_note" and isinstance(data, dict):
        if data.get("saved"):
            return f"Saved note {data.get('title') or data.get('id')} ({data.get('chunks', 0)} chunks)."
        return str(data.get("error") or payload)[:300]
    return payload[:300]


async def execute_tool(name: str, arguments: dict) -> tuple[str, list[dict]]:
    if name == "search_memory":
        query = str(arguments.get("query") or "").strip()
        if not query:
            return json.dumps({"error": "query is required"}), []
        try:
            k = int(arguments.get("k") or 4)
        except (TypeError, ValueError):
            k = 4
        k = min(max(k, 1), 8)
        hits = await asyncio.to_thread(get_store().search, query, k)
        return json.dumps(hits), hits
    if name == "save_note":
        title = str(arguments.get("title") or "").strip()
        content = str(arguments.get("content") or "").strip()
        if not title or not content:
            return json.dumps({"error": "title and content are required"}), []
        saved = await asyncio.to_thread(save_note, title[:200], content[:8000])
        return json.dumps(saved), []
    return json.dumps({"error": f"Unknown tool: {name}"}), []
