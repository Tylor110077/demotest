from ingestion.chunk_builder import build_chunks
from ingestion.parser import extract_candidate_data, split_markdown_sections


def test_split_markdown_sections():
    markdown = """
# 候选人报告
## 基本信息
姓名：张三
## 核心技能
- Python
"""
    sections = split_markdown_sections(markdown)

    assert "基本信息" in sections
    assert "核心技能" in sections
    assert "张三" in sections["基本信息"]


def test_extract_candidate_profile():
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()

    parsed = extract_candidate_data(markdown)

    assert parsed.profile.name == "张三"
    assert parsed.profile.years_experience == 6
    assert parsed.profile.highest_degree == "本科"
    assert "后端工程师" in parsed.profile.summary


def test_extract_scores_and_skills():
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()

    parsed = extract_candidate_data(markdown)
    skill_names = {skill.skill_name for skill in parsed.skills}
    score_map = {score.dimension: score.score for score in parsed.scores}

    assert "Python" in skill_names
    assert score_map["python"] == 9.0
    assert score_map["stress_tolerance"] == 8.5


def test_build_chunks():
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()

    parsed = extract_candidate_data(markdown)
    chunks = build_chunks(parsed)

    assert len(chunks) >= 4
    assert any(chunk.chunk_type == "experience" for chunk in chunks)
    assert any("高并发" in chunk.content for chunk in chunks)
