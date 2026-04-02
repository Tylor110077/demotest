from __future__ import annotations

from typing import Iterable, List

from domain.models import ParsedCandidateData, QuerySpec, SearchResult, TextChunk
from retrieval.embeddings import SimilarityBackend, TokenSimilarityBackend


def _structured_score(
    report: ParsedCandidateData, query: QuerySpec
) -> tuple[float, float, float, float, List[str], bool]:
    reasons: List[str] = []
    skill_score = 0.0
    dimension_score = 0.0
    preference_score = 0.0
    hard_filters_passed = True

    skill_names = {skill.skill_name.lower() for skill in report.skills}
    if query.required_skills:
        matched_skills = [skill for skill in query.required_skills if skill.lower() in skill_names]
        skill_score = len(matched_skills) / len(query.required_skills)
        if len(matched_skills) != len(query.required_skills):
            hard_filters_passed = False
        if matched_skills:
            reasons.extend(f"{skill} 技能命中" for skill in matched_skills)
    else:
        skill_score = 1.0

    score_map = {item.dimension: item for item in report.scores}
    if query.score_filters:
        matched = 0
        for dimension, threshold in query.score_filters.items():
            score_item = score_map.get(dimension)
            if score_item and score_item.score >= threshold:
                matched += 1
                label = "抗压能力" if dimension == "stress_tolerance" else dimension
                reasons.append(f"{label} {score_item.score:.1f} 分")
        dimension_score = matched / len(query.score_filters)
        if matched != len(query.score_filters):
            hard_filters_passed = False
    else:
        dimension_score = 1.0

    if query.preferences.get("high_concurrency") and any(exp.is_high_concurrency for exp in report.experiences):
        preference_score = 1.0
        reasons.append("具备高并发相关经验")

    structured_components = []
    if query.required_skills:
        structured_components.append(skill_score)
    if query.score_filters:
        structured_components.append(dimension_score)
    structured_score = sum(structured_components) / len(structured_components) if structured_components else 1.0

    return structured_score, skill_score, dimension_score, preference_score, reasons, hard_filters_passed


def _semantic_scores(
    reports: list[ParsedCandidateData],
    query: QuerySpec,
    backend: SimilarityBackend,
) -> list[float]:
    corpora = ["\n".join(chunk.content for chunk in report.chunks) or report.profile.summary for report in reports]
    return backend.score(query.semantic_query or query.raw_query, corpora)


def _collect_evidences(report: ParsedCandidateData, query: QuerySpec, limit: int = 3) -> List[dict[str, str]]:
    evidences: List[dict[str, str]] = []
    seen_snippets: set[str] = set()

    prioritized_chunks: List[TextChunk] = []
    if query.score_filters:
        prioritized_chunks.extend(chunk for chunk in report.chunks if chunk.chunk_type == "score_reason")
    if query.preferences.get("high_concurrency"):
        prioritized_chunks.extend(
            chunk
            for chunk in report.chunks
            if chunk.chunk_type in {"experience", "interview_log"} and "高并发" in chunk.content
        )
    if query.required_skills:
        prioritized_chunks.extend(
            chunk
            for chunk in report.chunks
            if any(skill.lower() in chunk.content.lower() for skill in query.required_skills)
        )
    if not prioritized_chunks:
        prioritized_chunks = report.chunks

    for chunk in prioritized_chunks:
        snippet = _evidence_snippet(chunk)
        if not snippet or snippet in seen_snippets:
            continue
        evidences.append({"type": chunk.chunk_type, "label": _chunk_label(chunk), "snippet": snippet})
        seen_snippets.add(snippet)
        if len(evidences) >= limit:
            break

    return evidences


def _chunk_label(chunk: TextChunk) -> str:
    labels = {
        "summary": "候选人摘要",
        "experience": "工作经历",
        "interview_log": "面试对话",
        "score_reason": "评分理由",
    }
    return labels.get(chunk.chunk_type, chunk.chunk_type)


def _compact_snippet(text: str, max_length: int = 120) -> str:
    normalized = " ".join(segment.strip("- ").strip() for segment in text.splitlines() if segment.strip())
    if len(normalized) <= max_length:
        return normalized
    return normalized[: max_length - 1].rstrip() + "…"


def _evidence_snippet(chunk: TextChunk) -> str:
    snippet = _compact_snippet(chunk.content)
    if chunk.chunk_type == "score_reason":
        dimension = chunk.metadata.get("dimension", "")
        labels = {
            "stress_tolerance": "抗压能力",
            "python": "Python 熟练度",
            "communication": "沟通表达",
        }
        prefix = labels.get(dimension, dimension)
        if prefix and prefix not in snippet:
            return f"{prefix}: {snippet}"
    return snippet


def rank_candidates(
    reports: Iterable[ParsedCandidateData],
    query: QuerySpec,
    backend: SimilarityBackend | None = None,
) -> List[SearchResult]:
    report_list = list(reports)
    similarity_backend = backend or TokenSimilarityBackend()
    semantic_scores = _semantic_scores(report_list, query, similarity_backend)
    results: List[SearchResult] = []
    for report, semantic in zip(report_list, semantic_scores):
        structured, skill_score, dimension_score, preference_score, reasons, hard_filters_passed = _structured_score(
            report, query
        )
        if not hard_filters_passed:
            continue
        final_score = min(
            100.0,
            round((structured * 0.65 + semantic * 0.20 + preference_score * 0.15) * 100, 2),
        )
        if final_score <= 0:
            continue
        results.append(
            SearchResult(
                candidate_id=report.profile.candidate_id,
                name=report.profile.name,
                match_score=final_score,
                reasons=reasons[:3] or ["语义相关性命中"],
                score_breakdown={
                    "structured_score": round(structured * 100, 2),
                    "semantic_score": round(semantic * 100, 2),
                    "preference_score": round(preference_score * 100, 2),
                    "skill_score": round(skill_score * 100, 2),
                    "dimension_score": round(dimension_score * 100, 2),
                },
                evidences=_collect_evidences(report, query),
            )
        )
    return sorted(results, key=lambda item: item.match_score, reverse=True)
