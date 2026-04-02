from domain.models import TextChunk
from retrieval.vector_store import LocalHashEmbeddingProvider, cosine_similarity
from storage.repository import CandidateRepository


def test_local_embedding_provider_is_deterministic():
    provider = LocalHashEmbeddingProvider()

    left = provider.embed_text("Python 高并发 Kafka")
    right = provider.embed_text("Python 高并发 Kafka")

    assert left == right
    assert cosine_similarity(left, right) == 1.0


def test_repository_persists_chunk_embeddings():
    repository = CandidateRepository(":memory:")
    profile = repository.ingest_markdown(open("samples/candidate_zhangsan.md", encoding="utf-8").read())

    chunks = repository.list_chunks(profile)

    assert chunks
    assert any(isinstance(chunk, TextChunk) for chunk in chunks)
    assert all(chunk.embedding for chunk in chunks)


def test_repository_adds_embedding_column_for_legacy_schema(tmp_path):
    db_path = tmp_path / "legacy.db"
    legacy_repository = CandidateRepository(db_path)
    legacy_repository.connection.execute("DROP TABLE candidate_chunks")
    legacy_repository.connection.execute(
        """
        CREATE TABLE candidate_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            chunk_type TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata_json TEXT NOT NULL
        )
        """
    )
    legacy_repository.connection.commit()
    legacy_repository.connection.close()

    migrated_repository = CandidateRepository(db_path)
    migrated_repository.ingest_markdown(open("samples/candidate_zhangsan.md", encoding="utf-8").read())

    columns = {
        row["name"]
        for row in migrated_repository.connection.execute("PRAGMA table_info(candidate_chunks)").fetchall()
    }
    assert "embedding_json" in columns
