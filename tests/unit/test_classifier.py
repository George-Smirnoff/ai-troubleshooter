"""Unit tests for error classifier."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.error_classifier import ErrorClassifier
from src.models import ErrorCategory, FileContext


class TestErrorClassifier:
    """Tests for ErrorClassifier."""

    @pytest.fixture
    def mock_genai_client(self):
        """Create a mock for genai.Client."""
        with patch("src.error_classifier.genai") as mock_genai:
            mock_client = MagicMock()
            mock_aio = MagicMock()
            mock_models = MagicMock()
            
            # Setup the async generate_content method
            mock_generate = AsyncMock()
            mock_models.generate_content = mock_generate
            mock_aio.models = mock_models
            mock_client.aio = mock_aio
            
            mock_genai.Client.return_value = mock_client
            yield mock_genai, mock_generate

    @pytest.mark.asyncio
    async def test_classify_dependency_error(
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext], mock_genai_client
    ) -> None:
        """Test classification of NPM dependency error."""
        _, mock_generate = mock_genai_client
        
        # Mock response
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
        mock_generate.return_value = mock_response

        classifier = ErrorClassifier("test-api-key")
        result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

        assert result.category == ErrorCategory.DEPENDENCY
        assert result.confidence >= 0.9
        assert result.is_fixable_in_repo is True
        
        mock_generate.assert_called_once()

    @pytest.mark.asyncio
    async def test_classify_yaml_error(
        self, yaml_syntax_error: str, sample_file_contexts: list[FileContext], mock_genai_client
    ) -> None:
        """Test classification of YAML syntax error."""
        _, mock_generate = mock_genai_client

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
        mock_generate.return_value = mock_response

        classifier = ErrorClassifier("test-api-key")
        result = await classifier.classify_error(yaml_syntax_error, sample_file_contexts)

        assert result.category == ErrorCategory.CONFIG_FILE
        assert result.confidence >= 0.9
        assert result.is_fixable_in_repo is True

    @pytest.mark.asyncio
    async def test_classify_kubernetes_error(
        self, kubernetes_error: str, sample_file_contexts: list[FileContext], mock_genai_client
    ) -> None:
        """Test classification of Kubernetes error."""
        _, mock_generate = mock_genai_client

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
        mock_generate.return_value = mock_response

        classifier = ErrorClassifier("test-api-key")
        result = await classifier.classify_error(kubernetes_error, sample_file_contexts)

        assert result.category == ErrorCategory.EXTERNAL_K8S
        assert result.is_fixable_in_repo is False

    @pytest.mark.asyncio
    async def test_quick_classify_patterns(self, mock_genai_client) -> None:
        """Test quick pattern-based classification (fallback)."""
        classifier = ErrorClassifier("test-api-key")

        # Test various patterns
        assert await classifier.quick_classify("npm ERR!") == ErrorCategory.DEPENDENCY
        
        # NOTE: Config file detection now requires file extension presence in error log
        # based on logic: "yaml" AND ".yml"
        assert (
            await classifier.quick_classify("yaml.scanner.ScannerError in file.yml")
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
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext], mock_genai_client
    ) -> None:
        """Test handling of API errors."""
        _, mock_generate = mock_genai_client
        mock_generate.side_effect = Exception("API Error")

        classifier = ErrorClassifier("test-api-key")
        result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

        # Should fallback to UNKNOWN
        assert result.category == ErrorCategory.UNKNOWN
        assert result.confidence <= 0.5

    @pytest.mark.asyncio
    async def test_classification_json_parse_error(
        self, npm_dependency_error: str, sample_file_contexts: list[FileContext], mock_genai_client
    ) -> None:
        """Test handling of invalid JSON responses."""
        _, mock_generate = mock_genai_client

        mock_response = MagicMock()
        mock_response.text = "Invalid JSON{{{"
        mock_generate.return_value = mock_response

        classifier = ErrorClassifier("test-api-key")
        result = await classifier.classify_error(npm_dependency_error, sample_file_contexts)

        assert result.category == ErrorCategory.UNKNOWN
        assert "parse" in result.reasoning.lower()
