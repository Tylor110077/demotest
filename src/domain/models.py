from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class CandidateProfile:
    candidate_id: Optional[int]
    name: str
    years_experience: int
    highest_degree: str
    summary: str
    raw_report_md: str = ""

    @property
    def id(self) -> Optional[int]:
        return self.candidate_id


@dataclass
class Skill:
    skill_name: str
    skill_type: str = "general"
    confidence: float = 1.0


@dataclass
class Score:
    dimension: str
    score: float
    evidence_text: str = ""


@dataclass
class Experience:
    company: str
    title: str
    date_range: str
    description: str
    is_high_concurrency: bool = False
    is_ai_related: bool = False


@dataclass
class TextChunk:
    chunk_type: str
    content: str
    metadata: Dict[str, str] = field(default_factory=dict)
    embedding: List[float] = field(default_factory=list)


@dataclass
class ParsedCandidateData:
    profile: CandidateProfile
    skills: List[Skill]
    scores: List[Score]
    experiences: List[Experience]
    chunks: List[TextChunk] = field(default_factory=list)

    @property
    def candidate(self) -> CandidateProfile:
        return self.profile


@dataclass
class QuerySpec:
    raw_query: str
    required_skills: List[str] = field(default_factory=list)
    score_filters: Dict[str, float] = field(default_factory=dict)
    preferences: Dict[str, bool] = field(default_factory=dict)
    semantic_query: str = ""


@dataclass
class SearchResult:
    candidate_id: Optional[int]
    name: str
    match_score: float
    reasons: List[str]
    score_breakdown: Dict[str, float] = field(default_factory=dict)
    evidences: List[Dict[str, str]] = field(default_factory=list)
