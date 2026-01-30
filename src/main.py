"""Main entry point for AI troubleshooter."""

import asyncio
import json
import logging
import os
import sys

from src.context_collector import collect_context
from src.error_classifier import ErrorClassifier
from src.knowledge_base import KnowledgeBase
from src.log_retriever import LogRetriever, is_minimal_step_outcomes
from src.models import ActionTaken, ErrorCategory, KnowledgeBaseEntry, TroubleshooterOutput
from src.output_formatter import OutputFormatter
from src.pr_creator import PRCreator
from src.slack_notifier import SlackNotifier
from src.solution_generator import SolutionGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


class Config:
    """Configuration from environment variables."""

    def __init__(self) -> None:
        """Load configuration from environment."""
        # Required inputs
        self.gemini_api_key = os.environ.get("INPUT_GEMINI_API_KEY", "")
        self.step_outcomes = os.environ.get("INPUT_STEP_OUTCOMES", "")

        # Optional inputs
        self.job_context = os.environ.get("INPUT_JOB_CONTEXT", "{}")
        self.max_context_files = int(os.environ.get("INPUT_MAX_CONTEXT_FILES", "10"))
        self.enable_pr_creation = (
            os.environ.get("INPUT_ENABLE_PR_CREATION", "true").lower() == "true"
        )
        self.github_token = os.environ.get("INPUT_GITHUB_TOKEN", "")
        self.slack_webhook_url = os.environ.get("INPUT_SLACK_WEBHOOK_URL", "")
        self.knowledge_base_path = os.environ.get("INPUT_KNOWLEDGE_BASE_PATH", "")

        # GitHub context
        self.repository = os.environ.get("GITHUB_REPOSITORY", "unknown/unknown")
        self.ref = os.environ.get("GITHUB_REF", "main")
        self.base_branch = os.environ.get("GITHUB_BASE_REF") or self.ref.split("/")[-1]

    def validate(self) -> bool:
        """Validate required configuration."""
        if not self.gemini_api_key:
            logger.error("Missing required input: gemini-api-key")
            return False
        if not self.step_outcomes:
            logger.error("Missing required input: step-outcomes")
            return False
        return True


async def main() -> int:
    """Main orchestration logic."""
    logger.info("🤖 Starting AI Troubleshooter")

    # Load configuration
    config = Config()
    if not config.validate():
        logger.error("Configuration validation failed")
        return 1

    try:
        # Step 0: Check if we need to auto-retrieve logs
        step_outcomes_input = config.step_outcomes
        failed_step_info = None

        if is_minimal_step_outcomes(config.step_outcomes) and config.github_token:
            logger.info("📡 Error log is minimal, auto-retrieving from GitHub API...")

            # Parse run_id from job context
            try:
                github_ctx = json.loads(config.job_context)
                run_id = str(github_ctx.get("run_id", ""))
                repo = github_ctx.get("repository", config.repository)

                if run_id:
                    log_retriever = LogRetriever(config.github_token)
                    failed_step_info = await log_retriever.get_failed_step_logs(
                        repository=repo,
                        run_id=run_id,
                    )

                    print(f"failed_step_info.logs: {failed_step_info.logs}")

                    if failed_step_info and failed_step_info.logs:
                        step_outcomes_input = failed_step_info.logs
                        logger.info(
                            f"✅ Retrieved logs from failed step: '{failed_step_info.step_name}' "
                            f"in job '{failed_step_info.job_name}'"
                        )
                    else:
                        logger.warning("Could not retrieve logs from GitHub API, using provided step-outcomes")
                else:
                    logger.warning("No run_id in job context, cannot auto-retrieve logs")
            except json.JSONDecodeError:
                logger.warning("Failed to parse job context, using provided step-outcomes")

        # Step 1: Collect context using the (possibly enhanced) error log
        logger.info("📋 Collecting context...")
        workflow_context, file_contexts, sanitized_error = collect_context(
            config.job_context, step_outcomes_input, config.max_context_files
        )
        logger.info(f"Collected {len(file_contexts)} relevant files")

        # Step 2: Initialize components
        classifier = ErrorClassifier(config.gemini_api_key)
        solution_gen = SolutionGenerator(config.gemini_api_key)
        knowledge_base = KnowledgeBase(config.knowledge_base_path, config.gemini_api_key)

        if config.knowledge_base_path:
            await knowledge_base.init_db()

        # Step 3: Classify error
        logger.info("🔍 Classifying error...")
        classification = await classifier.classify_error(sanitized_error, file_contexts)
        logger.info(
            f"Classification: {classification.category.value} (confidence: {classification.confidence:.2f})"
        )

        # Step 4: Check knowledge base for similar issues
        similar_solutions = []
        if config.knowledge_base_path:
            logger.info("🔎 Searching knowledge base...")
            similar_solutions = await knowledge_base.search_similar(
                sanitized_error, classification.category, top_k=3
            )
            if similar_solutions:
                logger.info(f"Found {len(similar_solutions)} similar solutions")

        # Step 5: Generate solution
        logger.info("💡 Generating solution...")
        solution = await solution_gen.generate_solution(
            classification, sanitized_error, file_contexts
        )
        logger.info(f"Generated solution with confidence: {solution.confidence:.2f}")

        # Step 6: Determine action and execute
        action_taken = ActionTaken.GUIDANCE_PROVIDED
        pr_url = None

        # Route based on category
        if classification.category in [
            ErrorCategory.CONFIG_FILE,
            ErrorCategory.DEPENDENCY,
            ErrorCategory.BUILD_SCRIPT,
            ErrorCategory.LINT_ERROR,
        ]:
            # Auto-fix categories
            if config.enable_pr_creation and solution.patches and config.github_token:
                logger.info("🚀 Creating PR with fixes...")
                pr_creator = PRCreator(config.github_token)
                pr_details = await pr_creator.create_fix_pr(
                    config.repository,
                    solution,
                    config.base_branch,
                    workflow_context.workflow_url,
                )
                if pr_details:
                    pr_url = pr_details.url
                    action_taken = ActionTaken.PR_CREATED
                    logger.info(f"PR created: {pr_url}")

                    # Add to knowledge base
                    if config.knowledge_base_path:
                        kb_entry = KnowledgeBaseEntry(
                            error_pattern=classification.error_pattern,
                            solution_summary=solution.summary,
                            category=classification.category,
                            success_rate=0.0,  # Will be updated when PR is merged
                            times_used=1,
                            metadata={"pr_url": pr_url},
                        )
                        await knowledge_base.add_solution(kb_entry)
            else:
                logger.info("PR creation disabled or no patches available")
                action_taken = ActionTaken.ANALYSIS_ONLY

        elif classification.category == ErrorCategory.TEST_FAILURE:
            # Test failures get analysis only
            action_taken = ActionTaken.ANALYSIS_ONLY
            logger.info("Test failure - providing analysis only")

        elif classification.category in [
            ErrorCategory.EXTERNAL_K8S,
            ErrorCategory.EXTERNAL_CLOUD,
            ErrorCategory.EXTERNAL_API,
        ]:
            # External issues get guidance
            action_taken = ActionTaken.GUIDANCE_PROVIDED
            logger.info("External issue - providing investigation guidance")

        elif classification.category == ErrorCategory.UNKNOWN:
            # Unknown errors - escalate to platform team
            action_taken = ActionTaken.PLATFORM_ESCALATED
            logger.info("Unknown error - escalating to platform team")

            if config.slack_webhook_url:
                notifier = SlackNotifier(config.slack_webhook_url)
                await notifier.notify_platform_team(
                    classification,
                    sanitized_error,
                    workflow_context.workflow_url,
                    config.repository,
                )

        # Step 7: Create job summary
        logger.info("📝 Creating job summary...")
        summary = OutputFormatter.create_job_summary(
            classification, solution, pr_url, action_taken, workflow_context.workflow_url
        )
        OutputFormatter.write_job_summary(summary)

        # Step 8: Set outputs
        output = TroubleshooterOutput(
            error_category=classification.category.value,
            solution_summary=solution.summary,
            pr_url=pr_url,
            action_taken=action_taken,
            workflow_url=workflow_context.workflow_url,
            classification=classification,
            solution=solution,
        )
        OutputFormatter.set_outputs(output)

        # Step 9: Create annotations
        OutputFormatter.create_annotations(solution)

        logger.info("✅ AI Troubleshooter completed successfully")
        return 0

    except Exception as e:
        logger.error(f"❌ Fatal error: {e}", exc_info=True)

        # Write error to job summary
        error_summary = f"""# ❌ AI Troubleshooter Error

An error occurred while analyzing the CI/CD failure:

```
{str(e)}
```

Please review the error logs and try again. If the issue persists, contact the platform team.
"""
        OutputFormatter.write_job_summary(error_summary)

        return 1


def entrypoint() -> None:
    """Entry point for the action."""
    exit_code = asyncio.run(main())
    sys.exit(exit_code)


if __name__ == "__main__":
    entrypoint()
