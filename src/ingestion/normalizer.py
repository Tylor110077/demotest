from __future__ import annotations

import json
import os
import re
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from pydantic import ValidationError

from config import load_local_env
from ingestion.schema import (
    NormalizedBasicInfo,
    NormalizedCandidateDocument,
    NormalizedExperience,
)


CANONICAL_REQUIRED_HEADINGS = ("## 基本信息", "## 核心技能", "## 工作经历")
SECTION_TITLES = ("教育经历", "实习经历", "科创经历", "学科竞赛", "社会实践")


class MarkdownNormalizer(Protocol):
    provider_name: str

    def normalize(self, markdown_text: str) -> str:
        ...


@dataclass
class PassthroughNormalizer:
    provider_name: str = "passthrough"
    last_mode: str = "passthrough"
    last_error: str = ""

    def normalize(self, markdown_text: str) -> str:
        self.last_mode = "passthrough"
        self.last_error = ""
        return markdown_text


@dataclass
class RuleBasedResumeNormalizer:
    provider_name: str = "rule"
    last_mode: str = "rule_direct"
    last_error: str = ""

    def normalize(self, markdown_text: str) -> str:
        self.last_mode = "rule_direct"
        self.last_error = ""
        if _looks_canonical(markdown_text):
            return markdown_text

        cleaned = _strip_front_matter(markdown_text)
        sections = _split_plain_sections(cleaned)
        basic = _extract_basic_info(cleaned, sections.get("教育经历", ""))
        skills = _extract_skills(cleaned, sections.get("教育经历", ""))
        experiences = _extract_experiences(sections)

        document = NormalizedCandidateDocument(
            basic_info=NormalizedBasicInfo(
                name=str(basic["name"]),
                years_experience=int(basic["years_experience"]),
                highest_degree=str(basic["highest_degree"]),
                summary=_build_summary(str(basic["name"]), skills, experiences),
            ),
            skills=skills,
            experiences=[
                NormalizedExperience(
                    organization=_header_part(header, 0),
                    role=_header_part(header, 1),
                    date_range=_header_part(header, 2),
                    highlights=description,
                )
                for header, description in experiences
            ],
        )
        return document.to_canonical_markdown()


@dataclass
class DashScopeJsonNormalizer:
    model: str = "qwen3.6-plus"
    endpoint: str = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    api_key: str | None = None
    fallback: MarkdownNormalizer | None = None
    provider_name: str = "aliyun"
    timeout_seconds: int = 20
    enable_thinking: bool = False
    last_mode: str = "aliyun_pending"
    last_error: str = ""

    def __post_init__(self) -> None:
        if self.api_key is None:
            self.api_key = os.getenv("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY is required for DashScopeJsonNormalizer")
        self.timeout_seconds = int(os.getenv("L9_NORMALIZER_TIMEOUT_SECONDS", str(self.timeout_seconds)))
        self.enable_thinking = os.getenv("L9_NORMALIZER_ENABLE_THINKING", "false").lower() == "true"

    def normalize(self, markdown_text: str) -> str:
        self.last_mode = "aliyun_pending"
        self.last_error = ""
        if _looks_canonical(markdown_text):
            self.last_mode = "aliyun_bypass_canonical"
            return markdown_text

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是简历归一化助手。"
                        "请把用户输入的任意中文 Markdown/简历整理为严格 JSON。"
                        "禁止输出 Markdown、解释、代码块或任何额外文字。"
                        "JSON schema 为："
                        "{"
                        "\"basic_info\":{\"name\":string,\"years_experience\":int,\"highest_degree\":string,\"summary\":string},"
                        "\"skills\":[string],"
                        "\"experiences\":[{\"organization\":string,\"role\":string,\"date_range\":string,\"highlights\":[string]}],"
                        "\"scores\":[{\"dimension\":string,\"score\":number,\"evidence_text\":string}]"
                        "}。"
                        "要求："
                        "1. 只提取原文已有信息，不伪造 AI 面试评分；"
                        "2. 工作、实习、项目、科研、竞赛、志愿经历都归到 experiences；"
                        "3. 缺失字段用空字符串、0 或空数组；"
                        "4. summary 用一两句话概括候选人的核心能力。"
                    ),
                },
                {"role": "user", "content": markdown_text},
            ],
            "temperature": 0.1,
            "enable_thinking": self.enable_thinking,
        }
        if not self.enable_thinking:
            payload["response_format"] = {"type": "json_object"}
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
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            if self.fallback is not None:
                self.last_mode = f"aliyun_fallback_{self.fallback.provider_name}"
                return self.fallback.normalize(markdown_text)
            raise

        content = body["choices"][0]["message"]["content"]
        try:
            normalized = _document_from_model_content(content).to_canonical_markdown()
            self.last_mode = "aliyun_success"
            return normalized
        except (json.JSONDecodeError, ValidationError, KeyError, TypeError, ValueError) as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            if self.fallback is not None:
                self.last_mode = f"aliyun_fallback_{self.fallback.provider_name}"
                return self.fallback.normalize(markdown_text)
            raise


DashScopeMarkdownNormalizer = DashScopeJsonNormalizer


def build_markdown_normalizer() -> MarkdownNormalizer:
    load_local_env()
    provider = os.getenv("L9_NORMALIZER_PROVIDER", "auto").lower()
    rule = RuleBasedResumeNormalizer()

    if provider in {"off", "none", "passthrough"}:
        return PassthroughNormalizer()
    if provider == "rule":
        return rule
    if provider in {"aliyun", "dashscope", "qwen"}:
        return DashScopeJsonNormalizer(
            model=os.getenv("L9_NORMALIZER_MODEL", "qwen3.6-plus"),
            endpoint=os.getenv(
                "L9_NORMALIZER_ENDPOINT",
                "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            ),
            fallback=rule,
        )
    if os.getenv("DASHSCOPE_API_KEY"):
        return DashScopeJsonNormalizer(
            model=os.getenv("L9_NORMALIZER_MODEL", "qwen3.6-plus"),
            endpoint=os.getenv(
                "L9_NORMALIZER_ENDPOINT",
                "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            ),
            fallback=rule,
        )
    return rule


def _looks_canonical(markdown_text: str) -> bool:
    return all(heading in markdown_text for heading in CANONICAL_REQUIRED_HEADINGS)


def _strip_front_matter(markdown_text: str) -> str:
    if markdown_text.startswith("---"):
        parts = markdown_text.split("---", 2)
        if len(parts) == 3:
            return parts[2].strip()
    return markdown_text.strip()


def _split_plain_sections(text: str) -> dict[str, str]:
    lines = text.splitlines()
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw in lines:
        line = raw.strip()
        if line in SECTION_TITLES:
            current = line
            sections[current] = []
            continue
        if current:
            sections[current].append(raw)
    return {key: "\n".join(value).strip() for key, value in sections.items()}


def _extract_basic_info(text: str, education_section: str) -> dict[str, str | int]:
    name = _match_value(text, r"姓名[:：]\s*([^\s]+)") or "未知候选人"
    degree = "本科" if "本科" in education_section or "本科" in text else ""
    return {
        "name": name,
        "highest_degree": degree,
        "years_experience": 0,
    }


def _extract_skills(text: str, education_section: str) -> list[str]:
    candidates: list[str] = []
    for source in (text, education_section):
        match = re.search(r"(?:专业技能|技能)[:：]\s*([^\n]+)", source)
        if match:
            candidates.extend(_split_skill_line(match.group(1)))
    known_keywords = [
        "Python",
        "C++",
        "C",
        "Mysql",
        "MySQL",
        "Django",
        "Appium",
        "ArkTS",
        "ArkUI",
        "Git",
        "前端",
    ]
    lowered_text = text.lower()
    for keyword in known_keywords:
        if keyword.lower() in lowered_text:
            candidates.append(keyword)
    normalized: list[str] = []
    seen: set[str] = set()
    for skill in candidates:
        canonical = "MySQL" if skill.lower() == "mysql" else skill.strip()
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        normalized.append(canonical)
    return normalized


def _split_skill_line(raw: str) -> list[str]:
    parts = re.split(r"[，,、/；;]\s*", raw)
    return [part.strip() for part in parts if part.strip()]


def _extract_experiences(sections: dict[str, str]) -> list[tuple[str, list[str]]]:
    experiences: list[tuple[str, list[str]]] = []
    for section_name in ("实习经历", "科创经历", "社会实践"):
        section = sections.get(section_name, "")
        if not section:
            continue
        experiences.extend(_parse_experience_blocks(section, section_name))
    return experiences


def _parse_experience_blocks(section_text: str, default_role: str) -> list[tuple[str, list[str]]]:
    entries: list[tuple[str, list[str]]] = []
    current_header: str | None = None
    current_lines: list[str] = []
    for raw in section_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _is_block_header(line):
            if current_header:
                entries.append((current_header, current_lines or ["相关经历见原文。"]))
            current_header = _normalize_header(line, default_role)
            current_lines = []
            continue
        current_lines.append(line.lstrip("·- ").strip())
    if current_header:
        entries.append((current_header, current_lines or ["相关经历见原文。"]))
    return entries


def _is_block_header(line: str) -> bool:
    return bool(re.match(r"^\d{4}\.\d{2}", line)) or line.startswith("项目：")


def _normalize_header(line: str, default_role: str) -> str:
    if line.startswith("项目："):
        title = line.removeprefix("项目：").strip()
        return f"{title} / {default_role} / 项目经历"
    date_match = re.match(r"^(\d{4}\.\d{2}(?:[—\-至]+\S+)?)\s*(.+)$", line)
    if not date_match:
        return f"{line} / {default_role} / 未知时间"
    date_range = date_match.group(1).replace("——", "-")
    remainder = date_match.group(2).strip()
    return f"{remainder} / {default_role} / {date_range}"


def _build_summary(name: str, skills: list[str], experiences: list[tuple[str, list[str]]]) -> str:
    skill_summary = "、".join(skills[:5]) if skills else "多项技术"
    experience_hint = experiences[0][0].split(" / ")[0] if experiences else "校园项目"
    return f"{name}，具备 {skill_summary} 等能力，参与过 {experience_hint} 等经历，可用于基础检索与召回。"


def _header_part(header: str, index: int) -> str:
    parts = [part.strip() for part in header.split("/")]
    return parts[index] if len(parts) > index else ""


def _document_from_model_content(content: object) -> NormalizedCandidateDocument:
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    raw = str(content).strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    payload = json.loads(raw)
    return NormalizedCandidateDocument.model_validate(payload)


def _match_value(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1).strip() if match else None
