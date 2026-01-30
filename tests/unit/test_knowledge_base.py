"""Unit tests for knowledge base."""

import pytest

from src.knowledge_base import KnowledgeBase
from src.models import ErrorCategory, KnowledgeBaseEntry


class TestKnowledgeBase:
    """Tests for KnowledgeBase."""

    @pytest.mark.asyncio
    async def test_init_db(self, temp_knowledge_base: str) -> None:
        """Test database initialization."""
        kb = KnowledgeBase(temp_knowledge_base, "test-api-key")
        await kb.init_db()

        # Verify db file was created
        import aiosqlite

        async with aiosqlite.connect(temp_knowledge_base) as db:
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='solutions'"
            )
            result = await cursor.fetchone()
            assert result is not None

    @pytest.mark.asyncio
    async def test_add_solution(self, temp_knowledge_base: str) -> None:
        """Test adding solution to knowledge base."""
        kb = KnowledgeBase(temp_knowledge_base, None)  # No API key for this test
        await kb.init_db()

        entry = KnowledgeBaseEntry(
            error_pattern="npm ENOTFOUND",
            solution_summary="Check network connectivity",
            category=ErrorCategory.DEPENDENCY,
            success_rate=0.8,
            times_used=5,
            metadata={"test": "value"},
        )

        solution_id = await kb.add_solution(entry)
        assert solution_id > 0

    @pytest.mark.asyncio
    async def test_update_success_rate(self, temp_knowledge_base: str) -> None:
        """Test updating solution success rate."""
        kb = KnowledgeBase(temp_knowledge_base, None)
        await kb.init_db()

        entry = KnowledgeBaseEntry(
            error_pattern="test pattern",
            solution_summary="test solution",
            category=ErrorCategory.CONFIG_FILE,
            success_rate=0.5,
            times_used=2,
        )

        solution_id = await kb.add_solution(entry)

        # Update with successful outcome
        await kb.update_success_rate(solution_id, was_successful=True)

        # Verify update
        import aiosqlite

        async with aiosqlite.connect(temp_knowledge_base) as db:
            cursor = await db.execute(
                "SELECT success_rate, times_used FROM solutions WHERE id = ?",
                (solution_id,),
            )
            result = await cursor.fetchone()

            assert result is not None
            new_rate, new_times = result
            assert new_times == 3
            # (0.5 * 2 + 1) / 3 = 2/3 ≈ 0.67
            assert 0.66 <= new_rate <= 0.68

    @pytest.mark.asyncio
    async def test_cosine_similarity(self, temp_knowledge_base: str) -> None:
        """Test cosine similarity calculation."""
        kb = KnowledgeBase(temp_knowledge_base, None)

        vec1 = [1.0, 0.0, 0.0]
        vec2 = [1.0, 0.0, 0.0]
        vec3 = [0.0, 1.0, 0.0]

        # Identical vectors
        assert kb._cosine_similarity(vec1, vec2) == pytest.approx(1.0)

        # Orthogonal vectors
        assert kb._cosine_similarity(vec1, vec3) == pytest.approx(0.0)

        # Zero vector
        assert kb._cosine_similarity([0, 0, 0], vec1) == 0.0

    @pytest.mark.asyncio
    async def test_disabled_knowledge_base(self) -> None:
        """Test behavior when knowledge base is disabled."""
        kb = KnowledgeBase(None, None)

        entry = KnowledgeBaseEntry(
            error_pattern="test",
            solution_summary="test",
            category=ErrorCategory.UNKNOWN,
        )

        # Should return -1 when disabled
        result = await kb.add_solution(entry)
        assert result == -1

        # Search should return empty list
        results = await kb.search_similar("error log")
        assert results == []
