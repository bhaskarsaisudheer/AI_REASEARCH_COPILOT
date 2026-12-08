import pytest

from app.agents.tasks import keyword_tasks, normalize_tasks, parse_route, retrieval_only_answer
from app.config import get_settings
from app.llm.router import ModelUnavailable, Provider, ProviderStatus, select_provider


def test_parse_route_reads_fenced_json():
    tasks, reason = parse_route('```json\n{"tasks": ["write"], "reason": "Draft requested"}\n```')
    assert tasks == ["write"]
    assert reason == "Draft requested"


def test_new_writing_request_includes_research():
    tasks = normalize_tasks(keyword_tasks("Write a short brief on ChromaDB"), has_history=False)
    assert tasks == ["research", "write"]


def test_revision_can_skip_research():
    tasks = normalize_tasks(["write"], has_history=True)
    assert tasks == ["write"]


def test_auto_routing_prefers_llama_for_research_and_openai_for_writing():
    status = ProviderStatus(openai=True, llama=True)
    assert select_provider("research", status) == Provider.llama
    assert select_provider("plan", status) == Provider.openai
    assert select_provider("write", status) == Provider.openai


def test_auto_routing_uses_the_provider_that_is_up():
    assert select_provider("research", ProviderStatus(True, False)) == Provider.openai
    assert select_provider("write", ProviderStatus(False, True)) == Provider.llama
    assert select_provider("write", ProviderStatus(False, False)) == Provider.retrieval


def test_forced_openai_without_a_key_is_rejected():
    settings = get_settings()
    original = settings.routing_mode
    settings.routing_mode = "openai"
    try:
        with pytest.raises(ModelUnavailable):
            select_provider("research", ProviderStatus(False, True))
    finally:
        settings.routing_mode = original


def test_retrieval_answer_states_that_no_model_ran():
    text = retrieval_only_answer("What is memory?", [])
    assert "semantic memory only" in text
    assert "Llama 3.3" in text
