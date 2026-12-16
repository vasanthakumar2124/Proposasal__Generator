import logging
from dataclasses import dataclass

from app.config.settings import settings
from app.infrastructure.cache.redis_cache import redis_cache

logger = logging.getLogger("proposalcraft.embeddings")


@dataclass
class EmbeddingConfig:
    provider: str
    model: str
    dimensions: int
    cost_per_1k_tokens: float = 0.0


EMBEDDING_REGISTRY: list[EmbeddingConfig] = [
    EmbeddingConfig("fastembed", "sentence-transformers/all-MiniLM-L6-v2", 384, 0.0),
    EmbeddingConfig("fastembed", "BAAI/bge-small-en-v1.5", 384, 0.0),
    EmbeddingConfig("openai", "text-embedding-3-small", 1536, 0.00002),
    EmbeddingConfig("openai", "text-embedding-3-large", 3072, 0.00013),
]

_PROVIDER_ALIASES = {
    "sentence_transformers": "fastembed",
}


class EmbeddingService:
    def __init__(self):
        self._model = None
        self._enabled = settings.ENABLE_EMBEDDING_CACHE
        self._config = self._resolve_config()

    def _resolve_config(self) -> EmbeddingConfig:
        raw = str(settings.EMBEDDING_PROVIDER or "").strip().lower()
        provider = _PROVIDER_ALIASES.get(raw, raw)
        for cfg in EMBEDDING_REGISTRY:
            if cfg.provider == provider:
                return cfg
        return EMBEDDING_REGISTRY[0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._config.provider == "openai":
            return [self.embed_query(t) for t in texts]

        results: list[list[float] | None] = [None] * len(texts)
        missing_indices: list[int] = []
        missing_texts: list[str] = []

        for idx, text in enumerate(texts):
            if self._enabled:
                cached = redis_cache.get(self._cache_key(text))
                if cached is not None:
                    results[idx] = cached
                    continue
            missing_indices.append(idx)
            missing_texts.append(text)

        if missing_texts:
            vectors = self._embed_fastembed(missing_texts)
            for idx, text, vec in zip(missing_indices, missing_texts, vectors):
                results[idx] = vec
                if self._enabled:
                    redis_cache.set(self._cache_key(text), vec, ttl_seconds=86400)

        return [v for v in results if v is not None]

    def embed_query(self, text: str) -> list[float]:
        cache_key = self._cache_key(text)
        if self._enabled:
            cached = redis_cache.get(cache_key)
            if cached is not None:
                return cached

        if self._config.provider == "openai":
            vector = self._embed_openai(text)
        else:
            vector = self._embed_fastembed([text])[0]

        if self._enabled:
            redis_cache.set(cache_key, vector, ttl_seconds=86400)
        return vector

    def _cache_key(self, text: str) -> str:
        raw = f"{self._config.provider}:{self._config.model}:{text}"
        return redis_cache._make_key("embed", raw)

    def _embed_fastembed(self, texts: list[str]) -> list[list[float]]:
        from fastembed import TextEmbedding

        if self._model is None:
            self._model = TextEmbedding(model_name=self._config.model)
        return [[float(x) for x in vec] for vec in self._model.embed(texts)]

    def _embed_openai(self, text: str) -> list[float]:
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        resp = client.embeddings.create(model=self._config.model, input=text)
        return resp.data[0].embedding

    @property
    def dimensions(self) -> int:
        return self._config.dimensions


embedding_service = EmbeddingService()
