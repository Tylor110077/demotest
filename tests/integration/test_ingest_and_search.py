from pathlib import Path

from fastapi.testclient import TestClient

from api.app import create_app
from storage.repository import CandidateRepository


def test_ingest_markdown_end_to_end(tmp_path):
    db_path = tmp_path / "app.db"
    repo = CandidateRepository(db_path)
    markdown = Path("samples/candidate_zhangsan.md").read_text(encoding="utf-8")

    candidate_id = repo.ingest_markdown(markdown)
    candidate = repo.get_candidate(candidate_id)

    assert candidate is not None
    assert candidate.name == "张三"
    assert repo.list_chunks(candidate_id)


def test_search_api_returns_match_score_and_reasons(tmp_path):
    db_path = tmp_path / "app.db"
    app = create_app(db_path)
    client = TestClient(app)
    markdown = Path("samples/candidate_zhangsan.md").read_text(encoding="utf-8")

    ingest_response = client.post("/ingest", json={"markdown_text": markdown})
    assert ingest_response.status_code == 200

    search_response = client.post(
        "/search",
        json={
            "query": "我要一个精通 Python 的，且在 AI 面试中抗压能力得分超过 8 分的人，最好有处理高并发的经验",
            "top_k": 3,
        },
    )

    assert search_response.status_code == 200
    payload = search_response.json()
    assert payload["results"]
    assert payload["search_meta"]["total_candidates"] >= 1
    assert payload["search_meta"]["considered_candidates"] >= 1
    assert payload["results"][0]["name"] == "张三"
    assert payload["results"][0]["match_score"] >= 80
    assert payload["results"][0]["reasons"]
    assert payload["results"][0]["score_breakdown"]["structured_score"] > 0
    assert payload["results"][0]["score_breakdown"]["semantic_score"] > 0
