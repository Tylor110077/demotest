from __future__ import annotations

import re
from typing import Dict, List, Tuple

from domain.models import CandidateProfile, Experience, ParsedCandidateData, Score, Skill, TextChunk


HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")
SUB_HEADING_RE = re.compile(r"^###\s+(.+?)\s*$")
KV_RE = re.compile(r"[:：]\s*")
SCORE_RE = re.compile(r"[-*]?\s*([^:：]+)[:：]\s*([0-9]+(?:\.[0-9]+)?)")

DIMENSION_MAP = {
    "python 熟练度": "python",
    "python": "python",
    "抗压能力": "stress_tolerance",
    "沟通表达": "communication",
}


def split_markdown_sections(markdown: str) -> Dict[str, str]:
    sections: Dict[str, List[str]] = {}
    current = None
    for line in markdown.splitlines():
        heading = HEADING_RE.match(line.strip())
        if heading:
            current = heading.group(1).strip()
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


def _extract_basic_info(section: str, raw_markdown: str) -> CandidateProfile:
    fields: Dict[str, str] = {}
    for line in section.splitlines():
        clean = line.strip().lstrip("-").strip()
        if "：" in clean or ":" in clean:
            parts = KV_RE.split(clean, maxsplit=1)
            if len(parts) == 2:
                fields[parts[0].strip()] = parts[1].strip()

    years_text = fields.get("工作年限", "0")
    years_match = re.search(r"(\d+)", years_text)
    years = int(years_match.group(1)) if years_match else 0
    return CandidateProfile(
        candidate_id=None,
        name=fields.get("姓名", "未知候选人"),
        years_experience=years,
        highest_degree=fields.get("学历", ""),
        summary=fields.get("候选人摘要", ""),
        raw_report_md=raw_markdown,
    )


def _extract_skills(section: str) -> List[Skill]:
    skills: List[Skill] = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("-"):
            skill_name = stripped.lstrip("-").strip()
            if skill_name:
                skill_type = "language" if skill_name.lower() == "python" else "general"
                skills.append(Skill(skill_name=skill_name, skill_type=skill_type))
    return skills


def _extract_experiences(section: str) -> List[Experience]:
    experiences: List[Experience] = []
    current_header = None
    current_lines: List[str] = []
    for line in section.splitlines():
        match = SUB_HEADING_RE.match(line.strip())
        if match:
            if current_header:
                experiences.append(_build_experience(current_header, current_lines))
            current_header = match.group(1).strip()
            current_lines = []
        elif current_header:
            current_lines.append(line)
    if current_header:
        experiences.append(_build_experience(current_header, current_lines))
    return experiences


def _build_experience(header: str, lines: List[str]) -> Experience:
    parts = [part.strip() for part in header.split("/")]
    company = parts[0] if parts else ""
    title = parts[1] if len(parts) > 1 else ""
    date_range = parts[2] if len(parts) > 2 else ""
    description = "\n".join(line.strip() for line in lines if line.strip())
    is_high_concurrency = any(keyword in description for keyword in ("高并发", "峰值流量", "削峰", "限流"))
    is_ai_related = any(keyword in description.lower() for keyword in ("ai", "机器学习", "llm"))
    return Experience(
        company=company,
        title=title,
        date_range=date_range,
        description=description,
        is_high_concurrency=is_high_concurrency,
        is_ai_related=is_ai_related,
    )


def _extract_scores(section: str) -> Dict[str, float]:
    scores: Dict[str, float] = {}
    for line in section.splitlines():
        match = SCORE_RE.search(line.strip())
        if not match:
            continue
        dimension = _normalize_dimension(match.group(1).strip())
        scores[dimension] = float(match.group(2))
    return scores


def _extract_score_reasons(section: str) -> Dict[str, str]:
    reasons: Dict[str, str] = {}
    for line in section.splitlines():
        match = KV_RE.split(line.strip().lstrip("-").strip(), maxsplit=1)
        if len(match) == 2:
            reasons[_normalize_dimension(match[0].strip())] = match[1].strip()
    return reasons


def _normalize_dimension(raw: str) -> str:
    key = raw.strip().lower()
    return DIMENSION_MAP.get(key, key.replace(" ", "_"))


def extract_candidate_data(markdown: str) -> ParsedCandidateData:
    sections = split_markdown_sections(markdown)
    profile = _extract_basic_info(sections.get("基本信息", ""), markdown)
    skills = _extract_skills(sections.get("核心技能", ""))
    experiences = _extract_experiences(sections.get("工作经历", ""))
    score_values = _extract_scores(sections.get("AI 评分", ""))
    score_reasons = _extract_score_reasons(sections.get("评分理由", ""))
    scores = [
        Score(dimension=dimension, score=value, evidence_text=score_reasons.get(dimension, ""))
        for dimension, value in score_values.items()
    ]
    parsed = ParsedCandidateData(profile=profile, skills=skills, scores=scores, experiences=experiences)
    parsed.chunks = build_chunks(parsed)
    return parsed


def parse_candidate_report(markdown: str) -> ParsedCandidateData:
    return extract_candidate_data(markdown)


def _extract_interview_chunks(section: str) -> List[Tuple[str, str]]:
    entries: List[Tuple[str, str]] = []
    current_header = None
    current_lines: List[str] = []
    for line in section.splitlines():
        match = SUB_HEADING_RE.match(line.strip())
        if match:
            if current_header:
                entries.append((current_header, "\n".join(current_lines).strip()))
            current_header = match.group(1).strip()
            current_lines = []
        elif current_header:
            current_lines.append(line)
    if current_header:
        entries.append((current_header, "\n".join(current_lines).strip()))
    return entries


def build_chunks(parsed: ParsedCandidateData) -> List[TextChunk]:
    chunks: List[TextChunk] = []
    if parsed.profile.summary:
        chunks.append(TextChunk(chunk_type="summary", content=parsed.profile.summary, metadata={"name": parsed.profile.name}))
    for experience in parsed.experiences:
        chunks.append(
            TextChunk(
                chunk_type="experience",
                content=f"{experience.company} {experience.title}\n{experience.description}".strip(),
                metadata={"company": experience.company, "title": experience.title},
            )
        )

    sections = split_markdown_sections(parsed.profile.raw_report_md)
    for question, answer in _extract_interview_chunks(sections.get("AI 面试对话记录", "")):
        chunks.append(TextChunk(chunk_type="interview_log", content=f"{question}\n{answer}".strip(), metadata={"question": question}))

    for score in parsed.scores:
        if score.evidence_text:
            chunks.append(
                TextChunk(
                    chunk_type="score_reason",
                    content=f"{score.dimension}: {score.evidence_text}",
                    metadata={"dimension": score.dimension},
                )
            )
    return chunks
