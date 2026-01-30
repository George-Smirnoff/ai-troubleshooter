"""Pytest configuration and shared fixtures."""

import sys
from unittest.mock import MagicMock

# Mock google.genai module before any imports
# We use separate mocks to ensure structure is correct
mock_genai = MagicMock()
mock_google = MagicMock()
mock_google.genai = mock_genai

# Inject into sys.modules
sys.modules["google"] = mock_google
sys.modules["google.genai"] = mock_genai
sys.modules["google.genai.types"] = MagicMock()

import json
from pathlib import Path
from typing import Any

import pytest

from src.models import ErrorCategory, ErrorClassification, FileContext, WorkflowContext


@pytest.fixture
def sample_workflow_context() -> WorkflowContext:
    """Sample workflow context for testing."""
    return WorkflowContext(
        repository="test-org/test-repo",
        workflow="CI",
        job="test",
        run_id="123456789",
        run_number=42,
        sha="abc123def456",
        ref="refs/heads/main",
        actor="testuser",
        event_name="push",
    )


@pytest.fixture
def sample_file_contexts() -> list[FileContext]:
    """Sample file contexts for testing."""
    return [
        FileContext(
            path="package.json",
            content='{"name": "test-app", "version": "1.0.0"}',
            relevance_score=0.9,
            file_type="json",
        ),
        FileContext(
            path=".github/workflows/ci.yml",
            content="name: CI\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest",
            relevance_score=0.8,
            file_type="yml",
        ),
    ]


@pytest.fixture
def npm_dependency_error() -> str:
    """Sample npm dependency error."""
    return """npm ERR! code ENOTFOUND
npm ERR! network request to https://registry.npmjs.org/express failed, reason: getaddrinfo ENOTFOUND registry.npmjs.org
npm ERR! network This is a problem related to network connectivity.
npm ERR! network In most cases you are behind a proxy or have bad network settings.
"""


@pytest.fixture
def yaml_syntax_error() -> str:
    """Sample YAML syntax error."""
    return """ERROR: yaml.scanner.ScannerError: while scanning a simple key
  in "<unicode string>", line 15, column 1
could not find expected ':'
  in "<unicode string>", line 16, column 1
"""


@pytest.fixture
def sample_pytest_failure() -> str:
    """Sample pytest test failure."""
    return """FAILED tests/test_user.py::test_create_user - AssertionError: assert 201 == 200
 +  where 201 = <Response [201]>.status_code
tests/test_user.py:25: AssertionError
"""


@pytest.fixture
def kubernetes_error() -> str:
    """Sample Kubernetes error."""
    return """Error: pods "myapp-5d7c8b9f4-abc123" is in CrashLoopBackOff state
Container "app" is waiting to start: CrashLoopBackOff
Last State: Terminated
Reason: Error
Exit Code: 1
"""


@pytest.fixture
def mock_classification() -> ErrorClassification:
    """Mock error classification."""
    return ErrorClassification(
        category=ErrorCategory.CONFIG_FILE,
        confidence=0.95,
        is_fixable_in_repo=True,
        reasoning="YAML syntax error detected in workflow file",
        affected_files=[".github/workflows/ci.yml"],
        error_pattern="yaml_syntax_error",
    )


@pytest.fixture
def mock_gemini_response_classification() -> dict[str, Any]:
    """Mock Gemini API response for classification."""
    return {
        "category": "dependency",
        "confidence": 0.92,
        "is_fixable_in_repo": True,
        "reasoning": "NPM package not found error",
        "affected_files": ["package.json", "package-lock.json"],
        "error_pattern": "npm_enotfound",
    }


@pytest.fixture
def mock_gemini_response_solution() -> dict[str, Any]:
    """Mock Gemini API response for solution."""
    return {
        "summary": "Fix missing package dependency",
        "detailed_explanation": "The package 'express' is missing from package.json",
        "patches": [
            {
                "file_path": "package.json",
                "new_content": '{"dependencies": {"express": "^4.18.0"}}',
                "description": "Add missing express dependency",
            }
        ],
        "recommended_actions": ["Run npm install", "Test locally"],
        "confidence": 0.85,
    }


@pytest.fixture
def temp_knowledge_base(tmp_path: Path) -> str:
    """Create temporary knowledge base for testing."""
    db_path = tmp_path / "test_kb.db"
    return str(db_path)
