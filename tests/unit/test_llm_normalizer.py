import io
import json
import socket

from ingestion.normalizer import DashScopeJsonNormalizer, RuleBasedResumeNormalizer
from ingestion.parser import parse_candidate_report


RAW_RESUME = """姓名： 李时宜
教育经历
2022.08——至今 华中科技大学 网络空间安全/本科
·专业技能：Python，C，C++，前端，Mysql
实习经历
2023.03——至今 华中科技大学AI宝贝志愿服务队 技术组组长
·前端开发：参与微信小程序前端开发，与后端开发人员协作，完成API接口对接和数据交互。
"""


def test_dashscope_json_normalizer_converts_json_response_to_canonical_markdown(monkeypatch):
    captured = {}
    response_payload = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "basic_info": {
                                "name": "李时宜",
                                "years_experience": 0,
                                "highest_degree": "本科",
                                "summary": "具备 Python 和前端开发经验。",
                            },
                            "skills": ["Python", "C++", "MySQL"],
                            "experiences": [
                                {
                                    "organization": "华中科技大学AI宝贝志愿服务队",
                                    "role": "技术组组长",
                                    "date_range": "2023.03-至今",
                                    "highlights": [
                                        "参与微信小程序前端开发，与后端完成 API 对接。"
                                    ],
                                }
                            ],
                            "scores": [],
                        },
                        ensure_ascii=False,
                    )
                }
            }
        ]
    }

    def fake_urlopen(request, timeout=0):  # noqa: ARG001
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return io.BytesIO(json.dumps(response_payload, ensure_ascii=False).encode("utf-8"))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    normalizer = DashScopeJsonNormalizer(api_key="dummy", fallback=RuleBasedResumeNormalizer())
    normalized = normalizer.normalize(RAW_RESUME)
    parsed = parse_candidate_report(normalized)

    assert "## 基本信息" in normalized
    assert parsed.candidate.name == "李时宜"
    assert "Python" in [skill.skill_name for skill in parsed.skills]
    assert parsed.experiences
    assert normalizer.last_mode == "aliyun_success"
    assert normalizer.last_error == ""
    assert captured["payload"]["response_format"] == {"type": "json_object"}


def test_dashscope_json_normalizer_falls_back_on_timeout(monkeypatch):
    def fake_urlopen(request, timeout=0):  # noqa: ARG001
        raise socket.timeout("The read operation timed out")

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    normalizer = DashScopeJsonNormalizer(api_key="dummy", fallback=RuleBasedResumeNormalizer())
    normalized = normalizer.normalize(RAW_RESUME)

    assert "## 基本信息" in normalized
    assert normalizer.last_mode == "aliyun_fallback_rule"
    assert "timeout" in normalizer.last_error.lower()
