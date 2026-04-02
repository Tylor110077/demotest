from retrieval.query_parser import parse_hr_query
from storage.repository import CandidateRepository


def test_repository_prefilters_by_skill_and_score():
    repository = CandidateRepository(":memory:")
    repository.ingest_markdown(open("samples/candidate_zhangsan.md", encoding="utf-8").read())
    repository.ingest_markdown(
        """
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
### 某公司 / 后端工程师 / 2021-01 至今
- 负责内部服务开发。

## AI 面试对话记录
### 追问 1：高压下如何沟通？
候选人回答：保持冷静。

## AI 评分
- 抗压能力：7.0

## 评分理由
- 抗压能力：回答较为基础。
"""
    )
    query = parse_hr_query(
        "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人"
    )

    candidate_ids = repository.prefilter_candidate_ids(query)

    assert len(candidate_ids) == 1


def test_repository_returns_all_candidates_when_no_hard_filters():
    repository = CandidateRepository(":memory:")
    repository.ingest_markdown(open("samples/candidate_zhangsan.md", encoding="utf-8").read())
    repository.ingest_markdown(open("samples/candidate_zhangsan.md", encoding="utf-8").read().replace("张三", "王五"))
    query = parse_hr_query("最好有高并发经验的人")

    candidate_ids = repository.prefilter_candidate_ids(query)

    assert len(candidate_ids) == 2
