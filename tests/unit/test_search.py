from ingestion.parser import extract_candidate_data
from retrieval.query_parser import parse_hr_query
from retrieval.search_engine import rank_candidates
from storage.repository import CandidateRepository


def test_parse_hr_query():
    query = "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验"

    parsed = parse_hr_query(query)

    assert "Python" in parsed.required_skills
    assert parsed.score_filters["stress_tolerance"] == 8.0
    assert "high_concurrency" in parsed.preferences


def test_hybrid_rank_candidates():
    repository = CandidateRepository(":memory:")
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()
    candidate = repository.ingest_markdown(markdown)
    query = parse_hr_query(
        "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验"
    )

    results = rank_candidates(query, repository)

    assert results
    assert results[0].candidate_id == candidate.id
    assert results[0].match_score > 80
    assert any("抗压能力" in reason or "Python" in reason for reason in results[0].reasons)


def test_repository_prefilters_candidates_by_required_skill_and_score():
    repository = CandidateRepository(":memory:")
    matching_markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()
    non_matching_markdown = """
# 候选人报告

## 基本信息

- 姓名：李四
- 工作年限：4 年
- 学历：本科
- 候选人摘要：Java 后端工程师。

## 核心技能

- Java
- Spring Boot

## 工作经历

### 某公司 / 后端工程师 / 2022-01 至今

- 负责内部管理系统开发。

## AI 面试对话记录

### 追问 1：压力大的时候如何处理？

候选人回答：先沟通同步。

## AI 评分

- 抗压能力：7.0

## 评分理由

- 抗压能力：回答比较笼统。
"""
    matching_candidate = repository.ingest_markdown(matching_markdown)
    repository.ingest_markdown(non_matching_markdown)
    query = parse_hr_query("我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人")

    candidate_ids = repository.prefilter_candidate_ids(query)

    assert candidate_ids == [matching_candidate.id]
