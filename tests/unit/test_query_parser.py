from retrieval.query_parser import parse_hr_query


def test_parse_hr_query():
    query = "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验"

    parsed = parse_hr_query(query)

    assert "Python" in parsed.required_skills
    assert parsed.score_filters["stress_tolerance"] == 8.0
    assert parsed.preferences["high_concurrency"] is True
    assert "高并发" in parsed.semantic_query


def test_parse_hr_query_supports_multiple_threshold_phrasings():
    query = "希望候选人熟悉 Python，抗压能力不低于 8.5，最好处理过高并发系统"

    parsed = parse_hr_query(query)

    assert "Python" in parsed.required_skills
    assert parsed.score_filters["stress_tolerance"] == 8.5
    assert parsed.preferences["high_concurrency"] is True


def test_parse_hr_query_with_multiple_dimensions_and_decimal_threshold():
    query = "需要 FastAPI 背景，沟通表达至少 7.5 分，抗压能力高于 8.2，最好有 Kafka 经验"

    parsed = parse_hr_query(query)

    assert "FastAPI" in parsed.required_skills
    assert parsed.score_filters["communication"] == 7.5
    assert parsed.score_filters["stress_tolerance"] == 8.2
    assert parsed.preferences["Kafka"] is True
