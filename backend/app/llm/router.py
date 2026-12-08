import time
from dataclasses import dataclass
from enum import Enum

import httpx

from app.config import get_settings


class Provider(str, Enum):
    openai = "openai"
    llama = "llama"
    retrieval = "retrieval"


class ModelUnavailable(RuntimeError):
    pass


@dataclass
class ProviderStatus:
    openai: bool
    llama: bool


_llama_cache: dict[str, tuple[float, bool]] = {}


async def llama_reachable() -> bool:
    settings = get_settings()
    base = settings.llama_base_url.rstrip("/")
    cached = _llama_cache.get(base)
    now = time.monotonic()
    if cached and now - cached[0] < 15:
        return cached[1]
    ok = False
    try:
        async with httpx.AsyncClient(timeout=0.8) as client:
            response = await client.get(
                f"{base}/models",
                headers={"Authorization": f"Bearer {settings.llama_api_key}"},
            )
            ok = response.status_code < 500
    except httpx.HTTPError:
        ok = False
    _llama_cache[base] = (now, ok)
    return ok


async def probe_providers() -> ProviderStatus:
    settings = get_settings()
    return ProviderStatus(
        openai=bool(settings.openai_api_key.strip()),
        llama=await llama_reachable(),
    )


def model_name(provider: Provider) -> str:
    settings = get_settings()
    if provider == Provider.openai:
        return settings.openai_model
    if provider == Provider.llama:
        return settings.llama_model
    return "retrieval-only"


def select_provider(task: str, status: ProviderStatus) -> Provider:
    """Research prefers Llama. Planning, writing, and routing prefer OpenAI.

    Auto mode uses whichever provider is actually up. A forced mode raises
    when that provider is not available.
    """
    mode = get_settings().routing_mode
    if mode == "openai":
        if not status.openai:
            raise ModelUnavailable("Routing is set to OpenAI, but OPENAI_API_KEY is empty.")
        return Provider.openai
    if mode == "llama":
        if not status.llama:
            raise ModelUnavailable(
                "Routing is set to Llama, but the Llama endpoint is not reachable. "
                "Start Llama 3.3 at LLAMA_BASE_URL, or set ROUTING_MODE=auto."
            )
        return Provider.llama
    if task == "research" and status.llama:
        return Provider.llama
    if task in {"plan", "write", "route"} and status.openai:
        return Provider.openai
    if status.openai:
        return Provider.openai
    if status.llama:
        return Provider.llama
    return Provider.retrieval
