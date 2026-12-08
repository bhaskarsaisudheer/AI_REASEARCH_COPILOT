import hashlib
import math
import re

from chromadb.utils.embedding_functions import EmbeddingFunction, register_embedding_function

HASH_DIM = 64


def hash_embed(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for text in texts:
        vector = [0.0] * HASH_DIM
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            vector[0] = 1.0
        for token in tokens:
            digest = hashlib.sha256(token.encode()).digest()
            bucket = int.from_bytes(digest[:4], "little") % HASH_DIM
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[bucket] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        vectors.append([value / norm for value in vector])
    return vectors


@register_embedding_function
class HashEmbedding(EmbeddingFunction):
    """Deterministic bag-of-tokens vectors for tests. Not used in production."""

    def __init__(self) -> None:
        self.dim = HASH_DIM

    def __call__(self, input):
        texts = [str(item) for item in input]
        return hash_embed(texts)

    def default_space(self) -> str:
        return "cosine"

    @staticmethod
    def name() -> str:
        return "research_copilot_hash"

    def get_config(self) -> dict:
        return {"dim": HASH_DIM}

    @staticmethod
    def build_from_config(config: dict) -> "HashEmbedding":
        return HashEmbedding()


@register_embedding_function
class OpenAIEmbedding(EmbeddingFunction):
    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def __call__(self, input):
        from openai import OpenAI

        texts = [str(item) for item in input]
        response = OpenAI(api_key=self.api_key).embeddings.create(model=self.model, input=texts)
        ordered = sorted(response.data, key=lambda item: item.index)
        return [item.embedding for item in ordered]

    def default_space(self) -> str:
        return "cosine"

    @staticmethod
    def name() -> str:
        return "research_copilot_openai"

    def get_config(self) -> dict:
        return {"model": self.model}

    @staticmethod
    def build_from_config(config: dict) -> "OpenAIEmbedding":
        from app.config import get_settings

        settings = get_settings()
        return OpenAIEmbedding(settings.openai_api_key, config.get("model") or settings.openai_embedding_model)


def build_embedding(backend: str):
    if backend == "hash":
        return HashEmbedding(), "hash"
    if backend == "openai":
        from app.config import get_settings

        settings = get_settings()
        if settings.openai_api_key.strip():
            return OpenAIEmbedding(settings.openai_api_key.strip(), settings.openai_embedding_model), "openai"
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    return DefaultEmbeddingFunction(), "local"
