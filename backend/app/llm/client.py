from openai import AsyncOpenAI

from app.config import get_settings
from app.llm.router import Provider, model_name


def _client(provider: Provider) -> AsyncOpenAI:
    settings = get_settings()
    if provider == Provider.openai:
        return AsyncOpenAI(api_key=settings.openai_api_key, timeout=90)
    return AsyncOpenAI(
        api_key=settings.llama_api_key or "ollama",
        base_url=settings.llama_base_url,
        timeout=90,
    )


def _retry_without_extras(exc: Exception, request: dict) -> bool:
    if "tools" not in request and "response_format" not in request:
        return False
    text = str(exc).lower()
    if any(bit in text for bit in ("api key", "unauthorized", "invalid_api_key", "insufficient_quota")):
        return False
    return any(bit in text for bit in ("tool", "response_format", "json_object", "unsupported", "unrecognized"))


async def complete(
    provider: Provider,
    messages: list[dict],
    *,
    tools: list[dict] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 900,
    json_mode: bool = False,
):
    request: dict = {
        "model": model_name(provider),
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        request["tools"] = tools
        request["tool_choice"] = "auto"
    if json_mode:
        request["response_format"] = {"type": "json_object"}
    client = _client(provider)
    try:
        return await client.chat.completions.create(**request)
    except Exception as exc:
        if not _retry_without_extras(exc, request):
            raise
        request.pop("tools", None)
        request.pop("tool_choice", None)
        request.pop("response_format", None)
        return await client.chat.completions.create(**request)
