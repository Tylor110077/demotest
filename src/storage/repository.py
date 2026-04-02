from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterable, List, Optional, Union

from domain.models import CandidateProfile, Experience, ParsedCandidateData, QuerySpec, Score, Skill, TextChunk
from ingestion.parser import extract_candidate_data
from retrieval.vector_store import EmbeddingProvider, build_embedding_provider


CandidateIdentifier = Union[int, CandidateProfile]


class CandidateRepository:
    def __init__(self, db_path: Union[str, Path], embedding_provider: Optional[EmbeddingProvider] = None):
        self.db_path = str(db_path)
        self.connection = sqlite3.connect(self.db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.embedding_provider = embedding_provider or build_embedding_provider()
        self._init_schema()

    def _init_schema(self) -> None:
        cursor = self.connection.cursor()
        cursor.executescript(
            """
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                years_experience INTEGER NOT NULL,
                highest_degree TEXT NOT NULL,
                summary TEXT NOT NULL,
                raw_report_md TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS candidate_skills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                skill_name TEXT NOT NULL,
                skill_type TEXT NOT NULL,
                confidence REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS candidate_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                dimension TEXT NOT NULL,
                score REAL NOT NULL,
                evidence_text TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS candidate_experiences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                company TEXT NOT NULL,
                title TEXT NOT NULL,
                date_range TEXT NOT NULL,
                description TEXT NOT NULL,
                is_high_concurrency INTEGER NOT NULL,
                is_ai_related INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS candidate_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                chunk_type TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                embedding_json TEXT NOT NULL DEFAULT '[]'
            );
            """
        )
        chunk_columns = {
            row["name"] for row in self.connection.execute("PRAGMA table_info(candidate_chunks)").fetchall()
        }
        if "embedding_json" not in chunk_columns:
            self.connection.execute(
                "ALTER TABLE candidate_chunks ADD COLUMN embedding_json TEXT NOT NULL DEFAULT '[]'"
            )
        self.connection.commit()

    def ingest_markdown(self, markdown: str) -> CandidateProfile:
        parsed = extract_candidate_data(markdown)
        cursor = self.connection.cursor()
        cursor.execute(
            """
            INSERT INTO candidates (name, years_experience, highest_degree, summary, raw_report_md)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                parsed.profile.name,
                parsed.profile.years_experience,
                parsed.profile.highest_degree,
                parsed.profile.summary,
                parsed.profile.raw_report_md,
            ),
        )
        candidate_id = int(cursor.lastrowid)
        parsed.profile.candidate_id = candidate_id

        self._insert_skills(candidate_id, parsed.skills)
        self._insert_scores(candidate_id, parsed.scores)
        self._insert_experiences(candidate_id, parsed.experiences)
        self._insert_chunks(candidate_id, parsed.chunks)
        self.connection.commit()
        return parsed.profile

    def _insert_skills(self, candidate_id: int, skills: Iterable[Skill]) -> None:
        self.connection.executemany(
            """
            INSERT INTO candidate_skills (candidate_id, skill_name, skill_type, confidence)
            VALUES (?, ?, ?, ?)
            """,
            [(candidate_id, skill.skill_name, skill.skill_type, skill.confidence) for skill in skills],
        )

    def _insert_scores(self, candidate_id: int, scores: Iterable[Score]) -> None:
        self.connection.executemany(
            """
            INSERT INTO candidate_scores (candidate_id, dimension, score, evidence_text)
            VALUES (?, ?, ?, ?)
            """,
            [(candidate_id, score.dimension, score.score, score.evidence_text) for score in scores],
        )

    def _insert_experiences(self, candidate_id: int, experiences: Iterable[Experience]) -> None:
        self.connection.executemany(
            """
            INSERT INTO candidate_experiences (
                candidate_id, company, title, date_range, description, is_high_concurrency, is_ai_related
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    candidate_id,
                    exp.company,
                    exp.title,
                    exp.date_range,
                    exp.description,
                    int(exp.is_high_concurrency),
                    int(exp.is_ai_related),
                )
                for exp in experiences
            ],
        )

    def _insert_chunks(self, candidate_id: int, chunks: Iterable[TextChunk]) -> None:
        chunk_list = list(chunks)
        embeddings = self.embedding_provider.embed_texts(chunk.content for chunk in chunk_list)
        for chunk, embedding in zip(chunk_list, embeddings):
            chunk.embedding = embedding
        self.connection.executemany(
            """
            INSERT INTO candidate_chunks (candidate_id, chunk_type, content, metadata_json, embedding_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    candidate_id,
                    chunk.chunk_type,
                    chunk.content,
                    json.dumps(chunk.metadata, ensure_ascii=False),
                    json.dumps(chunk.embedding, ensure_ascii=False),
                )
                for chunk in chunk_list
            ],
        )

    def _coerce_candidate_id(self, candidate: CandidateIdentifier) -> int:
        if isinstance(candidate, CandidateProfile):
            if candidate.candidate_id is None:
                raise ValueError("candidate profile has no id")
            return candidate.candidate_id
        return int(candidate)

    def get_candidate(self, candidate: CandidateIdentifier) -> CandidateProfile | None:
        candidate_id = self._coerce_candidate_id(candidate)
        row = self.connection.execute("SELECT * FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        if row is None:
            return None
        return CandidateProfile(
            candidate_id=row["id"],
            name=row["name"],
            years_experience=row["years_experience"],
            highest_degree=row["highest_degree"],
            summary=row["summary"],
            raw_report_md=row["raw_report_md"],
        )

    def count_candidates(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM candidates").fetchone()
        return int(row["count"]) if row is not None else 0

    def reset_demo_data(self) -> None:
        self.connection.executescript(
            """
            DELETE FROM candidate_chunks;
            DELETE FROM candidate_experiences;
            DELETE FROM candidate_scores;
            DELETE FROM candidate_skills;
            DELETE FROM candidates;
            """
        )
        self.connection.commit()

    def list_chunks(self, candidate: CandidateIdentifier) -> List[TextChunk]:
        candidate_id = self._coerce_candidate_id(candidate)
        rows = self.connection.execute(
            "SELECT chunk_type, content, metadata_json, embedding_json FROM candidate_chunks WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchall()
        return [
            TextChunk(
                chunk_type=row["chunk_type"],
                content=row["content"],
                metadata=json.loads(row["metadata_json"]),
                embedding=json.loads(row["embedding_json"]),
            )
            for row in rows
        ]

    def prefilter_candidate_ids(self, query: QuerySpec) -> List[int]:
        sql = ["SELECT c.id FROM candidates c WHERE 1 = 1"]
        params: list[object] = []

        for skill in query.required_skills:
            sql.append(
                """
                AND EXISTS (
                    SELECT 1
                    FROM candidate_skills s
                    WHERE s.candidate_id = c.id AND lower(s.skill_name) = lower(?)
                )
                """
            )
            params.append(skill)

        for dimension, threshold in query.score_filters.items():
            sql.append(
                """
                AND EXISTS (
                    SELECT 1
                    FROM candidate_scores sc
                    WHERE sc.candidate_id = c.id AND sc.dimension = ? AND sc.score >= ?
                )
                """
            )
            params.extend([dimension, threshold])

        sql.append("ORDER BY c.id ASC")
        rows = self.connection.execute("\n".join(sql), params).fetchall()
        return [int(row["id"]) for row in rows]

    def list_candidate_reports(self, candidate_ids: Optional[List[int]] = None) -> List[ParsedCandidateData]:
        if candidate_ids is None:
            rows = self.connection.execute("SELECT id FROM candidates ORDER BY id ASC").fetchall()
        elif not candidate_ids:
            return []
        else:
            placeholders = ",".join("?" for _ in candidate_ids)
            rows = self.connection.execute(
                f"SELECT id FROM candidates WHERE id IN ({placeholders}) ORDER BY id ASC",
                candidate_ids,
            ).fetchall()
        return [self._load_candidate_report(row["id"]) for row in rows]

    def _load_candidate_report(self, candidate_id: int) -> ParsedCandidateData:
        profile = self.get_candidate(candidate_id)
        if profile is None:
            raise ValueError(f"candidate {candidate_id} not found")

        skill_rows = self.connection.execute(
            "SELECT skill_name, skill_type, confidence FROM candidate_skills WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchall()
        score_rows = self.connection.execute(
            "SELECT dimension, score, evidence_text FROM candidate_scores WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchall()
        experience_rows = self.connection.execute(
            """
            SELECT company, title, date_range, description, is_high_concurrency, is_ai_related
            FROM candidate_experiences WHERE candidate_id = ?
            """,
            (candidate_id,),
        ).fetchall()

        parsed = ParsedCandidateData(
            profile=profile,
            skills=[Skill(skill_name=row["skill_name"], skill_type=row["skill_type"], confidence=row["confidence"]) for row in skill_rows],
            scores=[Score(dimension=row["dimension"], score=row["score"], evidence_text=row["evidence_text"]) for row in score_rows],
            experiences=[
                Experience(
                    company=row["company"],
                    title=row["title"],
                    date_range=row["date_range"],
                    description=row["description"],
                    is_high_concurrency=bool(row["is_high_concurrency"]),
                    is_ai_related=bool(row["is_ai_related"]),
                )
                for row in experience_rows
            ],
            chunks=self.list_chunks(candidate_id),
        )
        return parsed
