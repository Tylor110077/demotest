from __future__ import annotations

from dataclasses import dataclass

from ingestion.normalizer import MarkdownNormalizer, build_markdown_normalizer
from storage.repository import CandidateRepository


@dataclass
class IngestResult:
    profile_id: int | None
    normalized_markdown: str
    normalizer_provider: str
    normalization_mode: str
    normalization_error: str


class IngestionService:
    def __init__(self, repository: CandidateRepository, normalizer: MarkdownNormalizer | None = None):
        self.repository = repository
        self.normalizer = normalizer or build_markdown_normalizer()

    def ingest(self, markdown_text: str) -> IngestResult:
        normalized = self.normalizer.normalize(markdown_text)
        profile = self.repository.ingest_markdown(normalized)
        return IngestResult(
            profile_id=profile.id,
            normalized_markdown=normalized,
            normalizer_provider=self.normalizer.provider_name,
            normalization_mode=getattr(self.normalizer, "last_mode", self.normalizer.provider_name),
            normalization_error=getattr(self.normalizer, "last_error", ""),
        )
