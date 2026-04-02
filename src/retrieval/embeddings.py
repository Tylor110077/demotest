from __future__ import annotations

import json
import math
import os
import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from collections import Counter
from typing import Iterable, Sequence

from config import load_local_env


TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}")


class SimilarityBackend(ABC):
    @abstractmethod
    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        raise NotImplementedError


class TokenSimilarityBackend(SimilarityBackend):
    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        query_vector = self._tokenize(query)
        return [self._cosine_similarity(query_vector, self._tokenize(document)) for document in documents]

    def _tokenize(self, text: str) -> Counter[str]:
        normalized = text.lower()
        return Counter(TOKEN_RE.findall(normalized))

    def _cosine_similarity(self, left: Counter[str], right: Counter[str]) -> float:
        if not left or not right:
            return 0.0
        dot = sum(left[token] * right[token] for token in set(left) & set(right))
        left_norm = math.sqrt(sum(value * value for value in left.values()))
        right_norm = math.sqrt(sum(value * value for value in right.values()))
        if not left_norm or not right_norm:
            return 0.0
        return dot / (left_norm * right_norm)


class OpenAIEmbeddingBackend(SimilarityBackend):
    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
        endpoint: str = "https://api.openai.com/v1/embeddings",
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.endpoint = endpoint

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        if not documents:
            return []
        embeddings = self._embed([query, *documents])
        query_embedding = embeddings[0]
        return [self._cosine_similarity(query_embedding, candidate_embedding) for candidate_embedding in embeddings[1:]]

    def _embed(self, texts: Iterable[str]) -> list[list[float]]:
        payload = json.dumps(
            {
                "input": list(texts),
                "model": self.model,
                "encoding_format": "float",
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"failed to fetch embeddings: {exc}") from exc
        return [item["embedding"] for item in body["data"]]

    def _cosine_similarity(self, left: list[float], right: list[float]) -> float:
        if not left or not right:
            return 0.0
        dot = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if not left_norm or not right_norm:
            return 0.0
        return dot / (left_norm * right_norm)


class DashScopeEmbeddingBackend(OpenAIEmbeddingBackend):
    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-v4",
        endpoint: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings",
    ) -> None:
        super().__init__(api_key=api_key, model=model, endpoint=endpoint)


def build_similarity_backend() -> SimilarityBackend:
    load_local_env()
    provider = os.getenv("L9_EMBEDDING_PROVIDER", "token").lower()
    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required when L9_EMBEDDING_PROVIDER=openai")
        model = os.getenv("L9_EMBEDDING_MODEL", "text-embedding-3-small")
        return OpenAIEmbeddingBackend(api_key=api_key, model=model)
    if provider in {"aliyun", "dashscope", "qwen"}:
        api_key = os.getenv("DASHSCOPE_API_KEY")
        if not api_key:
            raise RuntimeError("DASHSCOPE_API_KEY is required when L9_EMBEDDING_PROVIDER=aliyun")
        model = os.getenv("L9_EMBEDDING_MODEL", "text-embedding-v4")
        endpoint = os.getenv(
            "L9_EMBEDDING_ENDPOINT",
            "https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings",
        )
        return DashScopeEmbeddingBackend(api_key=api_key, model=model, endpoint=endpoint)
    return TokenSimilarityBackend()
