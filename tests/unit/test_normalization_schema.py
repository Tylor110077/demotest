from ingestion.schema import (
    NormalizedBasicInfo,
    NormalizedCandidateDocument,
    NormalizedExperience,
    NormalizedScore,
)


def test_normalized_candidate_document_renders_canonical_markdown():
    document = NormalizedCandidateDocument(
        basic_info=NormalizedBasicInfo(
            name="李时宜",
            years_experience=0,
            highest_degree="本科",
            summary="具备 Python、Django 和移动端自动化测试经验。",
        ),
        skills=["Python", "Django", "Appium"],
        experiences=[
            NormalizedExperience(
                organization="华中科技大学AI宝贝志愿服务队",
                role="技术组组长",
                date_range="2023.03-至今",
                highlights=[
                    "参与微信小程序前端开发，与后端协作完成 API 对接。",
                    "负责团队代码仓库管理和协作流程。",
                ],
            ),
        ],
        scores=[
            NormalizedScore(
                dimension="抗压能力",
                score=8.6,
                evidence_text="面对技术追问时回答稳定。",
            )
        ],
    )

    markdown = document.to_canonical_markdown()

    assert "## 基本信息" in markdown
    assert "## 核心技能" in markdown
    assert "## 工作经历" in markdown
    assert "### 华中科技大学AI宝贝志愿服务队 / 技术组组长 / 2023.03-至今" in markdown
    assert "## AI 评分" in markdown
    assert "抗压能力：8.6" in markdown
