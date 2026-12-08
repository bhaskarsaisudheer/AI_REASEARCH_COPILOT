import os
import tempfile
from pathlib import Path

import pytest

_ROOT = Path(tempfile.mkdtemp(prefix="copilot-test-"))
os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{_ROOT / 'test.db'}"
os.environ["CHROMA_PATH"] = str(_ROOT / "chroma")
os.environ["EMBEDDING_BACKEND"] = "hash"
os.environ["OPENAI_API_KEY"] = ""
os.environ["ROUTING_MODE"] = "auto"
os.environ["LLAMA_BASE_URL"] = "http://127.0.0.1:9/v1"


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
