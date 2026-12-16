from pathlib import Path
from types import SimpleNamespace
import numpy as np

from app.config.settings import settings
from app.llm.embeddings import EmbeddingService


class _FakeTextEmbedding:
    calls: list[tuple[str, list[str]]] = []

    def __init__(self, model_name: str):
        self.model_name = model_name

    def embed(self, texts):
        batch = list(texts)
        self.calls.append((self.model_name, batch))
        return [np.full(384, float(i + 1), dtype=np.float32) for i, _ in enumerate(batch)]


def test_default_provider_is_fastembed_384d():
    svc = EmbeddingService()
    assert settings.EMBEDDING_PROVIDER == "fastembed"
    assert svc._config.provider == "fastembed"
    assert svc._config.model == "sentence-transformers/all-MiniLM-L6-v2"
    assert svc.dimensions == 384


def test_legacy_sentence_transformers_setting_aliases_to_fastembed(monkeypatch):
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "sentence_transformers")
    svc = EmbeddingService()
    assert svc._config.provider == "fastembed"
    assert svc.dimensions == 384


def test_embed_query_and_batched_documents_use_fastembed_and_cache(monkeypatch):
    _FakeTextEmbedding.calls = []
    cache_store = {}

    monkeypatch.setattr("fastembed.TextEmbedding", _FakeTextEmbedding)
    monkeypatch.setattr("app.llm.embeddings.redis_cache.get", lambda k: cache_store.get(k))
    monkeypatch.setattr(
        "app.llm.embeddings.redis_cache.set",
        lambda k, v, ttl_seconds=86400: cache_store.__setitem__(k, v),
    )
    monkeypatch.setattr(settings, "ENABLE_EMBEDDING_CACHE", True)
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "fastembed")

    svc = EmbeddingService()
    vec = svc.embed_query("alpha")
    assert len(vec) == 384
    assert isinstance(vec[0], float)
    assert len(_FakeTextEmbedding.calls) == 1

    # "alpha" hits cache; only "beta" and "gamma" hit TextEmbedding in a single batch
    vecs = svc.embed_documents(["alpha", "beta", "gamma"])
    assert len(vecs) == 3
    assert len(_FakeTextEmbedding.calls) == 2
    assert _FakeTextEmbedding.calls[1][1] == ["beta", "gamma"]


def test_openai_provider_routes_cleanly(monkeypatch):
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "openai")
    monkeypatch.setattr(settings, "ENABLE_EMBEDDING_CACHE", False)
    svc = EmbeddingService()
    assert svc._config.provider == "openai"
    assert svc.dimensions == 1536

    monkeypatch.setattr(
        "openai.OpenAI",
        lambda api_key="": SimpleNamespace(
            embeddings=SimpleNamespace(
                create=lambda model, input: SimpleNamespace(
                    data=[SimpleNamespace(embedding=[0.25] * 1536)]
                )
            )
        ),
    )
    vec = svc.embed_query("hello")
    assert len(vec) == 1536
    assert vec[0] == 0.25


def test_requirements_excludes_heavy_torch_and_sentence_transformers():
    req_path = Path(__file__).resolve().parents[2] / "requirements.txt"
    content = req_path.read_text(encoding="utf-8")
    assert "fastembed==" in content
    assert "torch==" not in content
    assert "sentence-transformers==" not in content
