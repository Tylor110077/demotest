from retrieval.embeddings import TokenSimilarityBackend


def test_token_similarity_backend_prefers_more_relevant_document():
    backend = TokenSimilarityBackend()
    query = "Python 高并发 抗压能力"
    documents = [
        "Java 开发，主要做报表系统。",
        "Python 后端开发，负责高并发交易系统，抗压能力评分高。",
    ]

    scores = backend.score(query, documents)

    assert len(scores) == 2
    assert scores[1] > scores[0]
    assert scores[1] > 0
