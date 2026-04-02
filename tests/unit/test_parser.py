from pathlib import Path

from ingestion.parser import build_chunks, parse_candidate_report, split_markdown_sections


SAMPLE = Path("samples/candidate_zhangsan.md").read_text(encoding="utf-8")


def test_split_markdown_sections():
    sections = split_markdown_sections(SAMPLE)

    assert "基本信息" in sections
    assert "核心技能" in sections
    assert "工作经历" in sections
    assert "AI 面试对话记录" in sections
    assert "AI 评分" in sections
    assert "评分理由" in sections


def test_extract_candidate_profile():
    report = parse_candidate_report(SAMPLE)

    assert report.candidate.name == "张三"
    assert report.candidate.years_experience == 6
    assert report.candidate.highest_degree == "本科"
    assert "Python" in [skill.skill_name for skill in report.skills]


def test_extract_scores_and_skills():
    report = parse_candidate_report(SAMPLE)
    scores = {score.dimension: score.score for score in report.scores}

    assert scores["stress_tolerance"] == 8.5
    assert scores["python"] == 9.0
    assert any(exp.is_high_concurrency for exp in report.experiences)


def test_build_chunks():
    report = parse_candidate_report(SAMPLE)
    chunks = build_chunks(report)

    assert len(chunks) >= 5
    assert any(chunk.chunk_type == "experience" for chunk in chunks)
    assert any("高并发" in chunk.content for chunk in chunks)
    assert any(chunk.chunk_type == "score_reason" for chunk in chunks)
