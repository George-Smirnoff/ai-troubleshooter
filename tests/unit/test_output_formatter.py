"""Unit tests for output formatter."""

import os
from unittest.mock import mock_open, patch

import pytest

from src.models import ActionTaken, ErrorCategory, ErrorClassification, FilePatch, SolutionResult
from src.output_formatter import OutputFormatter


class TestOutputFormatter:
    """Tests for OutputFormatter."""

    def test_create_job_summary_with_pr(self, mock_classification: ErrorClassification) -> None:
        """Test job summary creation with PR."""
        solution = SolutionResult(
            category=ErrorCategory.CONFIG_FILE,
            summary="Fixed YAML syntax error",
            detailed_explanation="The workflow file had incorrect indentation",
            patches=[
                FilePatch(
                    file_path=".github/workflows/ci.yml",
                    new_content="name: CI\non:\n  push:",
                    description="Fix indentation",
                )
            ],
            confidence=0.95,
        )

        summary = OutputFormatter.create_job_summary(
            mock_classification,
            solution,
            pr_url="https://github.com/test/test/pull/1",
            action_taken=ActionTaken.PR_CREATED,
            workflow_url="https://github.com/test/test/actions/runs/123",
        )

        assert "AI Troubleshooting Report" in summary
        assert "config_file" in summary
        assert "95%" in summary
        assert "Fixed YAML syntax error" in summary
        assert "Pull Request Created" in summary
        assert "https://github.com/test/test/pull/1" in summary

    def test_create_job_summary_investigation_guide(self) -> None:
        """Test job summary with investigation steps."""
        classification = ErrorClassification(
            category=ErrorCategory.EXTERNAL_K8S,
            confidence=0.85,
            is_fixable_in_repo=False,
            reasoning="Kubernetes pod failure",
            affected_files=[],
            error_pattern="k8s_crashloop",
        )

        solution = SolutionResult(
            category=ErrorCategory.EXTERNAL_K8S,
            summary="Investigate pod crash",
            detailed_explanation="Pod is in CrashLoopBackOff state",
            investigation_steps=[
                "Check pod logs",
                "Verify resource limits",
                "Review recent deployments",
            ],
            recommended_actions=["Contact platform team"],
            confidence=0.7,
        )

        summary = OutputFormatter.create_job_summary(
            classification,
            solution,
            pr_url=None,
            action_taken=ActionTaken.GUIDANCE_PROVIDED,
            workflow_url="https://github.com/test/test/actions/runs/123",
        )

        assert "Investigation Steps" in summary
        assert "Check pod logs" in summary
        assert "Recommended Actions" in summary
        assert "Contact platform team" in summary

    def test_write_job_summary(self) -> None:
        """Test writing to GitHub Actions job summary file."""
        with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": "/tmp/summary.md"}):
            with patch("builtins.open", mock_open()) as mock_file:
                OutputFormatter.write_job_summary("Test summary content")
                mock_file.assert_called_once_with("/tmp/summary.md", "a")
                mock_file().write.assert_called_once_with("Test summary content")

    def test_write_job_summary_no_env(self, caplog: pytest.LogCaptureFixture) -> None:
        """Test behavior when GITHUB_STEP_SUMMARY is not set."""
        with patch.dict(os.environ, {}, clear=True):
            OutputFormatter.write_job_summary("Test content")
            assert "GITHUB_STEP_SUMMARY not set" in caplog.text

    def test_set_outputs(self) -> None:
        """Test setting GitHub Actions outputs."""
        from src.models import TroubleshooterOutput

        classification = ErrorClassification(
            category=ErrorCategory.DEPENDENCY,
            confidence=0.9,
            is_fixable_in_repo=True,
            reasoning="Test",
            affected_files=[],
            error_pattern="test",
        )

        solution = SolutionResult(
            category=ErrorCategory.DEPENDENCY,
            summary="Test solution",
            detailed_explanation="Test",
            confidence=0.8,
        )

        output = TroubleshooterOutput(
            error_category="dependency",
            solution_summary="Test solution",
            pr_url="https://github.com/test/test/pull/1",
            action_taken=ActionTaken.PR_CREATED,
            workflow_url="https://github.com/test/test/actions/runs/123",
            classification=classification,
            solution=solution,
        )

        with patch.dict(os.environ, {"GITHUB_OUTPUT": "/tmp/output.txt"}):
            with patch("builtins.open", mock_open()) as mock_file:
                OutputFormatter.set_outputs(output)
                mock_file.assert_called_once_with("/tmp/output.txt", "a")

                # Verify all outputs were written
                calls = mock_file().write.call_args_list
                output_text = "".join(call[0][0] for call in calls)
                assert "error-category=dependency" in output_text
                assert "solution-summary=Test solution" in output_text
                assert "pr-url=https://github.com/test/test/pull/1" in output_text
                assert "action-taken=pr_created" in output_text

    def test_create_annotations(self) -> None:
        """Test creating workflow annotations."""
        solution = SolutionResult(
            category=ErrorCategory.CONFIG_FILE,
            summary="Test",
            detailed_explanation="Test",
            patches=[
                FilePatch(
                    file_path="test.yml",
                    new_content="fixed",
                    description="Fixed syntax",
                )
            ],
            confidence=0.9,
        )

        with patch("builtins.print") as mock_print:
            OutputFormatter.create_annotations(solution)
            mock_print.assert_called_once()
            call_args = mock_print.call_args[0][0]
            assert "::notice file=test.yml::Fixed syntax" in call_args
