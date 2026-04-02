from fastapi.testclient import TestClient

from api.app import create_app


RAW_RESUME = """---
cdate: 2026-03-24 12:58
mtime: 2026-04-02 20:04
---
姓名： 李时宜 出生年月：2003.02
教育经历
2022.08——至今 华中科技大学 网络空间安全/本科
·专业技能：Python，C，C++，前端（小程序、APP和Web开发），Mysql
实习经历
2023.03——至今 华中科技大学AI宝贝志愿服务队 技术组组长
·前端开发：参与微信小程序前端开发，与后端开发人员协作，完成API接口对接和数据交互。
科创经历
项目：基于步态识别的安全无人机送货系统 组员（2024.03——2025.04）
·负责内容：Web前后端的开发，服务器的搭建以及数据的筛选工作。网页以Django为框架。
"""


def test_ingest_accepts_noncanonical_resume_and_searches_it():
    app = create_app(":memory:")
    client = TestClient(app)

    ingest_response = client.post("/ingest", json={"markdown_text": RAW_RESUME})
    assert ingest_response.status_code == 200
    ingest_payload = ingest_response.json()
    assert ingest_payload["candidate"]["name"] == "李时宜"
    assert ingest_payload["chunk_count"] >= 2
    assert ingest_payload["normalizer_provider"] in {"rule", "aliyun"}

    search_response = client.post(
        "/search",
        json={"query": "我要一个懂 Python 和 Django 的人", "top_k": 3},
    )
    assert search_response.status_code == 200
    search_payload = search_response.json()
    assert search_payload["results"]
    assert search_payload["results"][0]["name"] == "李时宜"
