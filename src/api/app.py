from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ingestion.service import IngestionService
from retrieval.query_parser import parse_hr_query
from retrieval.search_engine import rank_candidates
from storage.repository import CandidateRepository


class IngestRequest(BaseModel):
    markdown_text: str


class SearchRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=20)


def create_app(db_path: str | Path = ":memory:") -> FastAPI:
    app = FastAPI(title="L9 Hybrid Retrieval MVP")
    repository = CandidateRepository(db_path)
    ingestion_service = IngestionService(repository)
    static_dir = Path(__file__).resolve().parent / "static"

    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

        @app.get("/")
        def index():
            return FileResponse(static_dir / "index.html")

    @app.post("/ingest")
    def ingest(request: IngestRequest):
        ingest_result = ingestion_service.ingest(request.markdown_text)
        profile = repository.get_candidate(ingest_result.profile_id or 0)
        chunks = repository.list_chunks(profile)
        return {
            "candidate_id": profile.id,
            "candidate": {
                "id": profile.id,
                "name": profile.name,
                "years_experience": profile.years_experience,
                "highest_degree": profile.highest_degree,
            },
            "chunk_count": len(chunks),
            "normalizer_provider": ingest_result.normalizer_provider,
            "normalization_mode": ingest_result.normalization_mode,
            "normalization_error": ingest_result.normalization_error,
            "normalized_markdown": ingest_result.normalized_markdown,
        }

    @app.post("/search")
    def search(request: SearchRequest):
        query = parse_hr_query(request.query)
        prefiltered_ids = repository.prefilter_candidate_ids(query)
        results = rank_candidates(query, repository)[: request.top_k]
        return {
            "query_parse": {
                "required_skills": query.required_skills,
                "score_filters": query.score_filters,
                "preferences": query.preferences,
                "semantic_query": query.semantic_query,
            },
            "search_meta": {
                "total_candidates": repository.count_candidates(),
                "considered_candidates": len(prefiltered_ids),
                "returned_candidates": len(results),
            },
            "results": [
                {
                    "candidate_id": result.candidate_id,
                    "name": result.name,
                    "match_score": result.match_score,
                    "reasons": result.reasons,
                    "score_breakdown": result.score_breakdown,
                    "evidences": result.evidences,
                }
                for result in results
            ],
        }

    @app.post("/reset")
    def reset():
        repository.reset_demo_data()
        return {"ok": True, "candidate_count": repository.count_candidates()}

    return app
