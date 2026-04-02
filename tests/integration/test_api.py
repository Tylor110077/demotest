from fastapi.testclient import TestClient

from api.app import create_app


def test_root_serves_frontend():
    app = create_app(":memory:")
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert "L9 Dynamic Sandbox" in response.text


def test_ingest_markdown_end_to_end():
    app = create_app(":memory:")
    client = TestClient(app)
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()

    response = client.post("/ingest", json={"markdown_text": markdown})

    assert response.status_code == 200
    data = response.json()
    assert data["candidate"]["name"] == "张三"
    assert data["chunk_count"] >= 4
    assert data["normalization_mode"]
    assert "normalization_error" in data
    assert "## 基本信息" in data["normalized_markdown"]


def test_search_api_returns_match_score_and_reasons():
    app = create_app(":memory:")
    client = TestClient(app)
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()
    client.post("/ingest", json={"markdown_text": markdown})

    response = client.post(
        "/search",
        json={
            "query": "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验",
            "top_k": 3,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["results"]
    assert data["search_meta"]["total_candidates"] >= 1
    assert data["search_meta"]["considered_candidates"] >= 1
    assert data["results"][0]["match_score"] > 80
    assert data["results"][0]["reasons"]
    assert data["results"][0]["score_breakdown"]["structured_score"] > 0
    assert data["results"][0]["score_breakdown"]["semantic_score"] > 0
    assert data["results"][0]["evidences"]
    assert data["results"][0]["evidences"][0]["snippet"]


def test_reset_clears_demo_data():
    app = create_app(":memory:")
    client = TestClient(app)
    markdown = open("samples/candidate_zhangsan.md", encoding="utf-8").read()
    client.post("/ingest", json={"markdown_text": markdown})

    response = client.post("/reset")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["candidate_count"] == 0
