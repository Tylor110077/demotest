from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, field_validator


class NormalizedBasicInfo(BaseModel):
    name: str = "未知候选人"
    years_experience: int = 0
    highest_degree: str = ""
    summary: str = ""


class NormalizedExperience(BaseModel):
    organization: str
    role: str = ""
    date_range: str = ""
    highlights: List[str] = Field(default_factory=list)

    @field_validator("highlights", mode="before")
    @classmethod
    def _coerce_highlights(cls, value: object) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()]


class NormalizedScore(BaseModel):
    dimension: str
    score: float
    evidence_text: str = ""


class NormalizedCandidateDocument(BaseModel):
    basic_info: NormalizedBasicInfo
    skills: List[str] = Field(default_factory=list)
    experiences: List[NormalizedExperience] = Field(default_factory=list)
    scores: List[NormalizedScore] = Field(default_factory=list)

    @field_validator("skills", mode="before")
    @classmethod
    def _coerce_skills(cls, value: object) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            candidates = [part.strip() for part in value.split(",")]
        else:
            candidates = [str(item).strip() for item in value if str(item).strip()]
        deduped: List[str] = []
        seen: set[str] = set()
        for skill in candidates:
            canonical = "MySQL" if skill.lower() == "mysql" else skill
            if not canonical or canonical in seen:
                continue
            seen.add(canonical)
            deduped.append(canonical)
        return deduped

    def to_canonical_markdown(self) -> str:
        info = self.basic_info.model_copy()
        summary = info.summary.strip() or self._build_summary()
        lines = [
            "# 候选人报告",
            "",
            "## 基本信息",
            "",
            f"- 姓名：{info.name}",
            f"- 工作年限：{info.years_experience} 年",
            f"- 学历：{info.highest_degree}",
            f"- 候选人摘要：{summary}",
            "",
            "## 核心技能",
            "",
        ]

        if self.skills:
            lines.extend(f"- {skill}" for skill in self.skills)
        else:
            lines.append("- 待补充")

        lines.extend(["", "## 工作经历", ""])
        if self.experiences:
            for experience in self.experiences:
                header = " / ".join(
                    part
                    for part in (experience.organization, experience.role, experience.date_range)
                    if part
                )
                lines.extend([f"### {header or '未命名经历 / 未知角色 / 未知时间'}", ""])
                highlights = experience.highlights or ["相关经历见原文。"]
                lines.extend(f"- {highlight}" for highlight in highlights)
                lines.append("")
        else:
            lines.extend(
                [
                    "### 校园经历 / 学生 / 在校期间",
                    "",
                    "- 暂未识别出标准经历，保留原文供后续检索。",
                    "",
                ]
            )

        if self.scores:
            lines.extend(["## AI 评分", ""])
            for score in self.scores:
                lines.append(f"- {score.dimension}：{score.score}")
            lines.extend(["", "## 评分理由", ""])
            for score in self.scores:
                if score.evidence_text:
                    lines.append(f"- {score.dimension}：{score.evidence_text}")

        return "\n".join(lines).strip() + "\n"

    def _build_summary(self) -> str:
        skill_summary = "、".join(self.skills[:4]) if self.skills else "多项技术"
        experience_hint = self.experiences[0].organization if self.experiences else "校园项目"
        return f"{self.basic_info.name}，具备 {skill_summary} 等能力，参与过 {experience_hint} 等经历。"
