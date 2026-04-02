from __future__ import annotations

import re

from domain.models import QuerySpec


SKILL_KEYWORDS = {
    "python": "Python",
    "fastapi": "FastAPI",
    "redis": "Redis",
    "kafka": "Kafka",
}

SCORE_DIMENSIONS = {
    "抗压能力": "stress_tolerance",
    "沟通表达": "communication",
}

THRESHOLD_OPERATORS = r"(?:超过|大于|高于|>=?|不低于|至少|达到)"


def parse_hr_query(query: str) -> QuerySpec:
    parsed = QuerySpec(raw_query=query, semantic_query=query)
    lowered = query.lower()

    for keyword, canonical in SKILL_KEYWORDS.items():
        if keyword not in lowered:
            continue
        if re.search(rf"最好有[^，。,；;\n]*{re.escape(canonical)}", query, flags=re.IGNORECASE):
            parsed.preferences[canonical] = True
            continue
        if canonical not in parsed.required_skills:
            parsed.required_skills.append(canonical)

    for label, dimension in SCORE_DIMENSIONS.items():
        match = re.search(rf"{re.escape(label)}.*?{THRESHOLD_OPERATORS}\s*(\d+(?:\.\d+)?)", query)
        if match:
            parsed.score_filters[dimension] = float(match.group(1))

    if "高并发" in query:
        parsed.preferences["high_concurrency"] = True

    semantic_parts = [*parsed.required_skills]
    for label, dimension in SCORE_DIMENSIONS.items():
        if dimension in parsed.score_filters:
            semantic_parts.append(label)
    if parsed.preferences.get("high_concurrency"):
        semantic_parts.append("高并发")
    for keyword, enabled in parsed.preferences.items():
        if enabled is True and keyword != "high_concurrency":
            semantic_parts.append(keyword)
    if semantic_parts:
        parsed.semantic_query = " ".join(semantic_parts)

    return parsed
