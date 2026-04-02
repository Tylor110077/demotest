from __future__ import annotations

import hashlib
import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Iterable, List, Optional, Protocol

from config import load_local_env


class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        ...


def cosine_similarity(left: List[float], right: List[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(l * r for l, r in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    similarity = dot / (left_norm * right_norm)
    similarity = max(-1.0, min(1.0, similarity))
    return round(similarity, 10)


@dataclass
class LocalTokenEmbeddingProvider:
    dimensions: int = 128

    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        return [self._embed_single(text) for text in texts]

    def embed_text(self, text: str) -> List[float]:
        return self._embed_single(text)

    def _embed_single(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        tokens = [token for token in _tokenize(text) if token]
        if not tokens:
            return vector
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).hexdigest()
            index = int(digest, 16) % self.dimensions
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if not norm:
            return vector
        return [value / norm for value in vector]


@dataclass
class OpenAIEmbeddingProvider:
    model: str = "text-embedding-3-small"
    dimensions: Optional[int] = None
    api_key: Optional[str] = None
    endpoint: str = "https://api.openai.com/v1/embeddings"

    def __post_init__(self) -> None:
        if self.api_key is None:
            self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAIEmbeddingProvider")

    def embed_texts(self, texts: Iterable[str]) -> List[List[float]]:
        payload = {
            "input": list(texts),
            "model": self.model,
            "encoding_format": "float",
        }
        if self.dimensions is not None:
            payload["dimensions"] = self.dimensions
        request = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"OpenAI embeddings request failed: {exc.code} {details}") from exc
        return [item["embedding"] for item in body["data"]]


@dataclass
class DashScopeEmbeddingProvider(OpenAIEmbeddingProvider):
    model: str = "text-embedding-v4"
    dimensions: Optional[int] = None
    api_key: Optional[str] = None
    endpoint: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings"

    def __post_init__(self) -> None:
        if self.api_key is None:
            self.api_key = os.getenv("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY is required for DashScopeEmbeddingProvider")


def _tokenize(text: str) -> List[str]:
    tokens: List[str] = []
    current: List[str] = []
    for char in text.lower():
        if char.isalnum() or "\u4e00" <= char <= "\u9fff":
            current.append(char)
            continue
        if current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return tokens


class LocalHashEmbeddingProvider(LocalTokenEmbeddingProvider):
    pass


def build_embedding_provider() -> EmbeddingProvider:
    load_local_env()
    provider = os.getenv("L9_EMBEDDING_PROVIDER", "token").lower()
    if provider in {"aliyun", "dashscope", "qwen"}:
        return DashScopeEmbeddingProvider(
            model=os.getenv("L9_EMBEDDING_MODEL", "text-embedding-v4"),
            endpoint=os.getenv(
                "L9_EMBEDDING_ENDPOINT",
                "https://dashscope.aliyuncs.com/compatible-mode/v1/embeddings",
            ),
        )
    if provider == "openai":
        return OpenAIEmbeddingProvider(
            model=os.getenv("L9_EMBEDDING_MODEL", "text-embedding-3-small"),
            endpoint=os.getenv("L9_EMBEDDING_ENDPOINT", "https://api.openai.com/v1/embeddings"),
        )
    return LocalHashEmbeddingProvider()
