from retrieval.embeddings import DashScopeEmbeddingBackend, TokenSimilarityBackend, build_similarity_backend
from retrieval.vector_store import DashScopeEmbeddingProvider, LocalHashEmbeddingProvider, build_embedding_provider


def test_build_similarity_backend_defaults_to_token(monkeypatch):
    monkeypatch.delenv("L9_EMBEDDING_PROVIDER", raising=False)

    backend = build_similarity_backend()

    assert isinstance(backend, TokenSimilarityBackend)


def test_build_similarity_backend_supports_aliyun(monkeypatch):
    monkeypatch.setenv("L9_EMBEDDING_PROVIDER", "aliyun")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "dummy")
    monkeypatch.setenv("L9_EMBEDDING_MODEL", "text-embedding-v4")

    backend = build_similarity_backend()

    assert isinstance(backend, DashScopeEmbeddingBackend)
    assert backend.model == "text-embedding-v4"


def test_build_embedding_provider_supports_aliyun(monkeypatch):
    monkeypatch.setenv("L9_EMBEDDING_PROVIDER", "aliyun")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "dummy")

    provider = build_embedding_provider()

    assert isinstance(provider, DashScopeEmbeddingProvider)


def test_build_embedding_provider_defaults_to_local(monkeypatch):
    monkeypatch.delenv("L9_EMBEDDING_PROVIDER", raising=False)

    provider = build_embedding_provider()

    assert isinstance(provider, LocalHashEmbeddingProvider)
