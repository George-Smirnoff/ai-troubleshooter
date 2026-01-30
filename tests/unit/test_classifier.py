"""Unit tests for error classifier."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.error_classifier import ErrorClassifier
from src.models import ErrorCategory, FileContext


class TestErrorClassifier:
    """Tests for ErrorClassifier."""

    @pytest.mark.asyncio
    async def test_classify_dependency_error(
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext]
    ) -> None:
        """Test classification of NPM dependency error."""
        with patch("src.error_classifier.genai") as mock_genai:
            # Mock Gemini API response
            mock_model = MagicMock()
            mock_response = MagicMock()
            mock_response.text = json.dumps(
                {
                    "category": "dependency",
                    "confidence": 0.95,
                    "is_fixable_in_repo": True,
                    "reasoning": "NPM ENOTFOUND error indicates missing package",
                    "affected_files": ["package.json"],
                    "error_pattern": "npm_enotfound",
                }
            )
            mock_model.generate_content.return_value = mock_response
            mock_genai.GenerativeModel.return_value = mock_model

            classifier = ErrorClassifier("test-api-key")
            result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

            assert result.category == ErrorCategory.DEPENDENCY
            assert result.confidence >= 0.9
            assert result.is_fixable_in_repo is True

    @pytest.mark.asyncio
    async def test_classify_yaml_error(
        self, yaml_syntax_error: str, sample_file_contexts: list[FileContext]
    ) -> None:
        """Test classification of YAML syntax error."""
        with patch("src.error_classifier.genai") as mock_genai:
            mock_model = MagicMock()
            mock_response = MagicMock()
            mock_response.text = json.dumps(
                {
                    "category": "config_file",
                    "confidence": 0.98,
                    "is_fixable_in_repo": True,
                    "reasoning": "YAML scanner error indicates syntax issue",
                    "affected_files": [".github/workflows/ci.yml"],
                    "error_pattern": "yaml_syntax",
                }
            )
            mock_model.generate_content.return_value = mock_response
            mock_genai.GenerativeModel.return_value = mock_model

            classifier = ErrorClassifier("test-api-key")
            result = await classifier.classify_error(yaml_syntax_error, sample_file_contexts)

            assert result.category == ErrorCategory.CONFIG_FILE
            assert result.confidence >= 0.9
            assert result.is_fixable_in_repo is True

    @pytest.mark.asyncio
    async def test_classify_kubernetes_error(
        self, kubernetes_error: str, sample_file_contexts: list[FileContext]
    ) -> None:
        """Test classification of Kubernetes error."""
        with patch("src.error_classifier.genai") as mock_genai:
            mock_model = MagicMock()
            mock_response = MagicMock()
            mock_response.text = json.dumps(
                {
                    "category": "external_k8s",
                    "confidence": 0.89,
                    "is_fixable_in_repo": False,
                    "reasoning": "CrashLoopBackOff is a runtime/infrastructure issue",
                    "affected_files": [],
                    "error_pattern": "k8s_crashloop",
                }
            )
            mock_model.generate_content.return_value = mock_response
            mock_genai.GenerativeModel.return_value = mock_model

            classifier = ErrorClassifier("test-api-key")
            result = await classifier.classify_error(kubernetes_error, sample_file_contexts)

            assert result.category == ErrorCategory.EXTERNAL_K8S
            assert result.is_fixable_in_repo is False

    @pytest.mark.asyncio
    async def test_quick_classify_patterns(self) -> None:
        """Test quick pattern-based classification."""
        classifier = ErrorClassifier("test-api-key")

        # Test various patterns
        assert await classifier.quick_classify("npm ERR!") == ErrorCategory.DEPENDENCY
        assert (
            await classifier.quick_classify("yaml.scanner.ScannerError")
            == ErrorCategory.CONFIG_FILE
        )
        assert await classifier.quick_classify("docker build failed") == ErrorCategory.BUILD_SCRIPT
        assert await classifier.quick_classify("FAILED tests/") == ErrorCategory.TEST_FAILURE
        assert await classifier.quick_classify("eslint error") == ErrorCategory.LINT_ERROR
        assert await classifier.quick_classify("kubectl error") == ErrorCategory.EXTERNAL_K8S
        assert (
            await classifier.quick_classify("AWS signature mismatch")
            == ErrorCategory.EXTERNAL_CLOUD
        )

    @pytest.mark.asyncio
    async def test_classification_api_error_handling(
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext]
    ) -> None:
        """Test handling of API errors."""
        with patch("src.error_classifier.genai") as mock_genai:
            mock_model = MagicMock()
            mock_model.generate_content.side_effect = Exception("API Error")
            mock_genai.GenerativeModel.return_value = mock_model

            classifier = ErrorClassifier("test-api-key")
            result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

            # Should fallback to UNKNOWN
            assert result.category == ErrorCategory.UNKNOWN
            assert result.confidence <= 0.5

    @pytest.mark.asyncio
    async def test_classification_json_parse_error(
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext]
    ) -> None:
        """Test handling of invalid JSON responses."""
        with patch("src.error_classifier.genai") as mock_genai:
            mock_model = MagicMock()
            mock_response = MagicMock()
            mock_response.text = "Invalid JSON{{{"
            mock_model.generate_content.return_value = mock_response
            mock_genai.GenerativeModel.return_value = mock_model

            classifier = ErrorClassifier("test-api-key")
            result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

            assert result.category == ErrorCategory.UNKNOWN
            assert "parse" in result.reasoning.lower()
