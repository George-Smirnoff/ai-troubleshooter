"""Knowledge base for storing and retrieving solutions."""

import json
import logging

import aiosqlite
from google import genai  # type: ignore

from src.models import ErrorCategory, KnowledgeBaseEntry

logger = logging.getLogger(__name__)


class KnowledgeBase:
    """SQLite-based knowledge base with semantic search."""

    def __init__(self, db_path: str | None, api_key: str):
        """Initialize knowledge base."""
        self.db_path = db_path
        self.api_key = api_key
        self.client = genai.Client(api_key=api_key) if api_key else None

    async def init_db(self) -> None:
        """Initialize database schema."""
        if not self.db_path:
            logger.info("Knowledge base disabled (no db_path provided)")
            return

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS solutions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    error_pattern TEXT NOT NULL,
                    solution_summary TEXT NOT NULL,
                    category TEXT NOT NULL,
                    success_rate REAL DEFAULT 0.0,
                    times_used INTEGER DEFAULT 0,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            await db.execute("""
                CREATE TABLE IF NOT EXISTS embeddings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    solution_id INTEGER NOT NULL,
                    embedding TEXT NOT NULL,
                    FOREIGN KEY (solution_id) REFERENCES solutions(id)
                )
            """)

            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_category ON solutions(category)
            """)

            await db.commit()
            logger.info(f"Knowledge base initialized at {self.db_path}")

    async def add_solution(self, entry: KnowledgeBaseEntry) -> int:
        """Add solution to knowledge base."""
        if not self.db_path:
            return -1

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO solutions (error_pattern, solution_summary, category, success_rate, times_used, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.error_pattern,
                    entry.solution_summary,
                    entry.category.value,
                    entry.success_rate,
                    entry.times_used,
                    json.dumps(entry.metadata),
                ),
            )
            solution_id = cursor.lastrowid

            # Generate and store embedding if we have API key
            if self.client and entry.error_pattern:
                try:
                    embedding = await self._generate_embedding(entry.error_pattern)
                    await db.execute(
                        "INSERT INTO embeddings (solution_id, embedding) VALUES (?, ?)",
                        (solution_id, json.dumps(embedding)),
                    )
                except Exception as e:
                    logger.warning(f"Failed to generate embedding: {e}")

            await db.commit()
            logger.info(f"Added solution to knowledge base: ID={solution_id}")
            return solution_id

    async def search_similar(
        self, error_log: str, category: ErrorCategory | None = None, top_k: int = 5
    ) -> list[KnowledgeBaseEntry]:
        """Search for similar errors using semantic search."""
        if not self.db_path or not self.client:
            return []

        try:
            # Generate embedding for query
            query_embedding = await self._generate_embedding(error_log[:1000])

            async with aiosqlite.connect(self.db_path) as db:
                # Fetch all solutions (with category filter if provided)
                if category:
                    cursor = await db.execute(
                        "SELECT id, error_pattern, solution_summary, category, success_rate, times_used, metadata FROM solutions WHERE category = ?",
                        (category.value,),
                    )
                else:
                    cursor = await db.execute(
                        "SELECT id, error_pattern, solution_summary, category, success_rate, times_used, metadata FROM solutions"
                    )

                solutions = await cursor.fetchall()

                if not solutions:
                    return []

                # Get embeddings
                solution_ids = [s[0] for s in solutions]
                placeholders = ",".join("?" * len(solution_ids))
                cursor = await db.execute(
                    f"SELECT solution_id, embedding FROM embeddings WHERE solution_id IN ({placeholders})",
                    solution_ids,
                )
                embeddings_data = await cursor.fetchall()
                embeddings_map = {row[0]: json.loads(row[1]) for row in embeddings_data}

                # Calculate similarity scores
                scored_solutions = []
                for sol in solutions:
                    sol_id = sol[0]
                    if sol_id in embeddings_map:
                        similarity = self._cosine_similarity(
                            query_embedding, embeddings_map[sol_id]
                        )
                        scored_solutions.append((similarity, sol))

                # Sort by similarity and return top k
                scored_solutions.sort(reverse=True, key=lambda x: x[0])

                results = []
                for _score, sol in scored_solutions[:top_k]:
                    results.append(
                        KnowledgeBaseEntry(
                            id=sol[0],
                            error_pattern=sol[1],
                            solution_summary=sol[2],
                            category=ErrorCategory(sol[3]),
                            success_rate=sol[4],
                            times_used=sol[5],
                            metadata=json.loads(sol[6]) if sol[6] else {},
                        )
                    )

                return results

        except Exception as e:
            logger.error(f"Failed to search knowledge base: {e}")
            return []

    async def update_success_rate(self, solution_id: int, was_successful: bool) -> None:
        """Update solution success rate based on PR merge status."""
        if not self.db_path:
            return

        async with aiosqlite.connect(self.db_path) as db:
            # Get current stats
            cursor = await db.execute(
                "SELECT success_rate, times_used FROM solutions WHERE id = ?",
                (solution_id,),
            )
            row = await cursor.fetchone()

            if row:
                current_rate, times_used = row

                # Calculate new success rate
                total_successes = current_rate * times_used
                if was_successful:
                    total_successes += 1
                new_rate = total_successes / (times_used + 1)

                await db.execute(
                    """
                    UPDATE solutions 
                    SET success_rate = ?, times_used = times_used + 1, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (new_rate, solution_id),
                )
                await db.commit()
                logger.info(f"Updated solution {solution_id}: success_rate={new_rate:.2f}")

    async def _generate_embedding(self, text: str) -> list[float]:
        """Generate embedding using Gemini API."""
        response = await self.client.aio.models.embed_content(
            model="gemini-embedding-001",
            contents=text,
        )
        return response.embeddings[0].values

    def _cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product: float = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1: float = sum(a * a for a in vec1) ** 0.5
        magnitude2: float = sum(b * b for b in vec2) ** 0.5

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)
