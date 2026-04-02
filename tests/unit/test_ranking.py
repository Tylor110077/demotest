from pathlib import Path

from ingestion.parser import parse_candidate_report
from retrieval.query_parser import parse_hr_query
from retrieval.ranking import rank_candidates


SAMPLE = Path("samples/candidate_zhangsan.md").read_text(encoding="utf-8")


def test_hybrid_rank_candidates():
    report = parse_candidate_report(SAMPLE)
    parsed_query = parse_hr_query(
        "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验"
    )

    results = rank_candidates([report], parsed_query)

    assert len(results) == 1
    assert results[0].candidate_id == report.candidate.candidate_id
    assert results[0].match_score >= 80
    assert any("Python" in reason for reason in results[0].reasons)
    assert any("抗压能力" in reason for reason in results[0].reasons)
    assert results[0].score_breakdown["structured_score"] > 0
    assert results[0].score_breakdown["semantic_score"] > 0
    assert results[0].evidences
    assert any("高并发" in evidence["snippet"] or "抗压" in evidence["snippet"] for evidence in results[0].evidences)


def test_hard_filters_exclude_non_matching_candidates():
    non_matching_report = parse_candidate_report(
        """
# 候选人报告
## 基本信息
- 姓名：李四
- 工作年限：5 年
- 学历：本科
- 候选人摘要：主要负责 Java 服务。

## 核心技能
- Java
- Spring Boot

## 工作经历
### 某公司 / 后端工程师 / 2020-01 至今
- 负责交易接口和内部服务开发。

## AI 面试对话记录
### 追问 1：你如何处理高压场景？
候选人回答：我会尽力协调。

## AI 评分
- 抗压能力：7.0

## 评分理由
- 抗压能力：回答比较笼统。
"""
    )
    parsed_query = parse_hr_query(
        "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人"
    )

    results = rank_candidates([non_matching_report], parsed_query)

    assert results == []
