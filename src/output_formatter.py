"""Output formatter for GitHub Actions."""

import logging
import os

from src.models import ActionTaken, ErrorClassification, SolutionResult, TroubleshooterOutput

logger = logging.getLogger(__name__)


class OutputFormatter:
    """Formats outputs for GitHub Actions."""

    @staticmethod
    def create_job_summary(
        classification: ErrorClassification,
        solution: SolutionResult,
        pr_url: str | None,
        action_taken: ActionTaken,
        workflow_url: str,
    ) -> str:
        """Create GitHub Job Summary markdown."""
        summary = f"""# 🤖 AI Troubleshooting Report

## Error Classification

| Property | Value |
|----------|-------|
| **Category** | `{classification.category.value}` |
| **Confidence** | {classification.confidence * 100:.0f}% |
| **Fixable in Repo** | {"✅ Yes" if classification.is_fixable_in_repo else "❌ No"} |
| **Action Taken** | `{action_taken.value}` |

### Reasoning
{classification.reasoning}

"""

        if classification.affected_files:
            summary += "### Affected Files\n"
            for file in classification.affected_files:
                summary += f"- `{file}`\n"
            summary += "\n"

        summary += f"""## Solution

### Summary
{solution.summary}

### Details
{solution.detailed_explanation}

"""

        if solution.patches:
            summary += "### 📝 Proposed Changes\n\n"
            for patch in solution.patches:
                summary += f"#### `{patch.file_path}`\n"
                summary += f"{patch.description}\n\n"
                summary += "```diff\n"
                summary += f"+ {patch.description}\n"
                summary += "```\n\n"

        if solution.investigation_steps:
            summary += "### 🔍 Investigation Steps\n\n"
            for i, step in enumerate(solution.investigation_steps, 1):
                summary += f"{i}. {step}\n"
            summary += "\n"

        if solution.recommended_actions:
            summary += "### ✅ Recommended Actions\n\n"
            for action in solution.recommended_actions:
                summary += f"- {action}\n"
            summary += "\n"

        if solution.external_links:
            summary += "### 🔗 Resources\n\n"
            for link in solution.external_links:
                summary += f"- {link}\n"
            summary += "\n"

        if pr_url:
            summary += f"""## 🚀 Pull Request Created

A PR with proposed fixes has been created: [{pr_url}]({pr_url})

**⚠️ Please review the PR carefully before merging!**

"""

        summary += f"""---

<details>
<summary>Technical Details</summary>

- **AI Model**: Gemini 2.0 Flash
- **Solution Confidence**: {solution.confidence * 100:.0f}%
- **Error Pattern**: `{classification.error_pattern}`
- **Failed Workflow**: [View Run]({workflow_url})

</details>
"""

        return summary

    @staticmethod
    def write_job_summary(summary: str) -> None:
        """Write to GitHub Actions job summary."""
        summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_file:
            try:
                with open(summary_file, "a") as f:
                    f.write(summary)
                logger.info("Job summary written successfully")
            except Exception as e:
                logger.error(f"Failed to write job summary: {e}")
        else:
            logger.warning("GITHUB_STEP_SUMMARY not set, skipping")

    @staticmethod
    def set_outputs(output: TroubleshooterOutput) -> None:
        """Set GitHub Actions outputs."""
        output_file = os.environ.get("GITHUB_OUTPUT")
        if output_file:
            try:
                with open(output_file, "a") as f:
                    f.write(f"error-category={output.error_category}\n")
                    f.write(f"solution-summary={output.solution_summary}\n")
                    f.write(f"pr-url={output.pr_url or ''}\n")
                    f.write(f"action-taken={output.action_taken.value}\n")
                logger.info("Outputs set successfully")
            except Exception as e:
                logger.error(f"Failed to set outputs: {e}")
        else:
            logger.warning("GITHUB_OUTPUT not set, skipping")

    @staticmethod
    def create_annotations(solution: SolutionResult) -> None:
        """Create workflow annotations for specific file errors."""
        # This would create ::error:: or ::warning:: annotations
        # for specific files and lines if we can extract that info
        if solution.patches:
            for patch in solution.patches:
                # GitHub Actions annotation format
                print(f"::notice file={patch.file_path}::{patch.description}")
