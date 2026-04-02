from __future__ import annotations

from typing import List

from domain.models import QuerySpec, SearchResult
from retrieval.embeddings import build_similarity_backend
from retrieval.ranking import rank_candidates as rank_candidate_reports
from storage.repository import CandidateRepository


def rank_candidates(query: QuerySpec, repository: CandidateRepository) -> List[SearchResult]:
    candidate_ids = repository.prefilter_candidate_ids(query)
    reports = repository.list_candidate_reports(candidate_ids=candidate_ids)
    backend = build_similarity_backend()
    return rank_candidate_reports(reports, query, backend=backend)
