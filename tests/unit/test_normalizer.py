from ingestion.normalizer import RuleBasedResumeNormalizer
from ingestion.parser import parse_candidate_report


RAW_RESUME = """---
cdate: 2026-03-24 12:58
mtime: 2026-04-02 20:04
---
姓名： 李时宜 出生年月：2003.02
政治面貌：中共党员 联系方式：13971858195
邮箱地址：U202212031@hust.edu.cn
教育经历
2022.08——至今 华中科技大学 网络空间安全/本科
·专业技能：Python，C，C++，前端（小程序、APP和Web开发），Mysql
实习经历
2023.03——至今 华中科技大学AI宝贝志愿服务队 技术组组长
·前端开发：参与微信小程序前端开发，与后端开发人员协作，完成API接口对接和数据交互。
2025.07 烽火通信科技股份有限公司——华中科技大学联合实验室
·基于大语言模型的Android移动应用自动化测试：参与基于大语言模型的移动应用测试技术研究，使用Appium和LLM完成自动化测试。
科创经历
项目：基于步态识别的安全无人机送货系统 组员（2024.03——2025.04）
·负责内容：Web前后端的开发，服务器的搭建以及数据的筛选工作。网页以Django为框架。
社会实践
风信子12.0支教队（2024.7）
作为队长进行为期21天的支教活动。
"""


def test_rule_based_normalizer_converts_plain_resume_to_canonical_markdown():
    normalizer = RuleBasedResumeNormalizer()

    normalized = normalizer.normalize(RAW_RESUME)

    assert "## 基本信息" in normalized
    assert "## 核心技能" in normalized
    assert "## 工作经历" in normalized
    assert "- Python" in normalized
    assert "### 华中科技大学AI宝贝志愿服务队 技术组组长" in normalized


def test_normalized_resume_can_be_parsed_and_chunked():
    normalizer = RuleBasedResumeNormalizer()

    normalized = normalizer.normalize(RAW_RESUME)
    parsed = parse_candidate_report(normalized)

    assert parsed.candidate.name == "李时宜"
    assert "Python" in [skill.skill_name for skill in parsed.skills]
    assert parsed.chunks
    assert any(chunk.chunk_type == "experience" for chunk in parsed.chunks)


def test_rule_based_normalizer_outputs_parseable_canonical_markdown():
    normalizer = RuleBasedResumeNormalizer()

    normalized = normalizer.normalize(RAW_RESUME)

    parsed = parse_candidate_report(normalized)

    assert parsed.candidate.summary
    assert parsed.experiences[0].company
