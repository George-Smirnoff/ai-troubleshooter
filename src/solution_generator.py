"""Solution generator for creating fixes and guidance."""

import json
import logging

from google import genai  # type: ignore
from google.genai import types  # type: ignore

from src.models import ErrorCategory, ErrorClassification, FileContext, FilePatch, SolutionResult
from src.prompts.config_fixer import get_config_fix_prompt
from src.prompts.dependency_fixer import get_dependency_fix_prompt
from src.prompts.external_guide import get_external_guide_prompt
from src.prompts.test_analyzer import get_test_analysis_prompt

logger = logging.getLogger(__name__)


class SolutionGenerator:
    """Generates solutions for classified errors."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash"):
        """Initialize solution generator."""
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name
        self.config = types.GenerateContentConfig(
            temperature=0.2,  # Slightly higher for creative solutions
            top_p=0.95,
            top_k=40,
            max_output_tokens=8192,
            response_mime_type="application/json",
        )

    async def generate_solution(
        self,
        classification: ErrorClassification,
        error_log: str,
        file_contexts: list[FileContext],
    ) -> SolutionResult:
        """Generate solution based on error category."""
        try:
            if classification.category == ErrorCategory.CONFIG_FILE:
                return await self._generate_config_fix(error_log, file_contexts)
            elif classification.category == ErrorCategory.DEPENDENCY:
                return await self._generate_dependency_fix(error_log, file_contexts)
            elif classification.category == ErrorCategory.BUILD_SCRIPT:
                return await self._generate_build_fix(error_log, file_contexts)
            elif classification.category == ErrorCategory.LINT_ERROR:
                return await self._generate_lint_fix(error_log, file_contexts)
            elif classification.category == ErrorCategory.TEST_FAILURE:
                return await self._generate_test_analysis(error_log, file_contexts)
            elif classification.category == ErrorCategory.DEPLOYMENT:
                return await self._generate_deployment_fix(error_log, file_contexts)
            elif classification.category in [
                ErrorCategory.EXTERNAL_K8S,
                ErrorCategory.EXTERNAL_CLOUD,
                ErrorCategory.EXTERNAL_API,
            ]:
                return await self._generate_external_guide(error_log, classification.category)
            else:
                return self._generate_unknown_guidance(error_log, classification)

        except Exception as e:
            logger.error(f"Failed to generate solution: {e}")
            return SolutionResult(
                category=classification.category,
                summary="Failed to generate solution",
                detailed_explanation=f"Error: {str(e)}",
                confidence=0.0,
            )

    async def _call_model(self, prompt: str) -> str:
        """Helper to call the model and get response text."""
        response = await self.client.aio.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=self.config,
        )
        return str(response.text)

    async def _generate_config_fix(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate fix for configuration file errors."""
        # Find config file in contexts
        config_file = None
        for ctx in file_contexts:
            if ctx.file_type in ["yml", "yaml", "json", "toml"]:
                config_file = ctx
                break

        if not config_file:
            return SolutionResult(
                category=ErrorCategory.CONFIG_FILE,
                summary="Config file not found in context",
                detailed_explanation="Could not locate the configuration file to fix.",
                confidence=0.3,
            )

        prompt = get_config_fix_prompt(error_log, config_file.content, config_file.path)
        response_text = await self._call_model(prompt)
        solution_data = json.loads(response_text)

        patches = [FilePatch(**patch) for patch in solution_data.get("patches", [])]

        return SolutionResult(
            category=ErrorCategory.CONFIG_FILE,
            summary=solution_data["summary"],
            detailed_explanation=solution_data["detailed_explanation"],
            patches=patches,
            recommended_actions=solution_data.get("recommended_actions", []),
            confidence=solution_data.get("confidence", 0.8),
        )

    async def _generate_dependency_fix(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate fix for dependency errors."""
        # Find package manifest
        manifest_file = None
        ecosystem = "unknown"

        for ctx in file_contexts:
            if "package.json" in ctx.path:
                manifest_file = ctx
                ecosystem = "npm"
                break
            elif "requirements.txt" in ctx.path or "pyproject.toml" in ctx.path:
                manifest_file = ctx
                ecosystem = "pip"
                break

        if not manifest_file:
            return SolutionResult(
                category=ErrorCategory.DEPENDENCY,
                summary="Package manifest not found",
                detailed_explanation="Could not locate package.json or requirements.txt to fix.",
                confidence=0.3,
            )

        prompt = get_dependency_fix_prompt(
            error_log, manifest_file.content, manifest_file.path, ecosystem
        )
        response_text = await self._call_model(prompt)
        solution_data = json.loads(response_text)

        patches = [FilePatch(**patch) for patch in solution_data.get("patches", [])]

        return SolutionResult(
            category=ErrorCategory.DEPENDENCY,
            summary=solution_data["summary"],
            detailed_explanation=solution_data["detailed_explanation"],
            patches=patches,
            recommended_actions=solution_data.get("recommended_actions", []),
            confidence=solution_data.get("confidence", 0.7),
        )

    async def _generate_build_fix(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate fix for build script errors."""
        # Similar to config fix but for Dockerfiles, Makefiles, etc.
        build_file = None
        for ctx in file_contexts:
            if any(name in ctx.path.lower() for name in ["dockerfile", "makefile", "build"]):
                build_file = ctx
                break

        if build_file:
            prompt = get_config_fix_prompt(error_log, build_file.content, build_file.path)
            response_text = await self._call_model(prompt)
            solution_data = json.loads(response_text)

            patches = [FilePatch(**patch) for patch in solution_data.get("patches", [])]

            return SolutionResult(
                category=ErrorCategory.BUILD_SCRIPT,
                summary=solution_data["summary"],
                detailed_explanation=solution_data["detailed_explanation"],
                patches=patches,
                recommended_actions=solution_data.get("recommended_actions", []),
                confidence=solution_data.get("confidence", 0.7),
            )

        return SolutionResult(
            category=ErrorCategory.BUILD_SCRIPT,
            summary="Build script analysis",
            detailed_explanation=f"Build error detected. Review the error log:\n{error_log[:500]}",
            recommended_actions=["Review build logs", "Check build dependencies"],
            confidence=0.5,
        )

    async def _generate_deployment_fix(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate fix for deployment configuration errors."""
        # Look for deployment configs
        deployment_files = [
            ctx for ctx in file_contexts 
            if any(name in ctx.path.lower() for name in ["deploy", "k8s", "kubernetes", "helm", "docker-compose"])
        ]
        
        if deployment_files:
            # Try to fix config files
            config_file = deployment_files[0]
            prompt = get_config_fix_prompt(error_log, config_file.content, config_file.path)
            response_text = await self._call_model(prompt)
            solution_data = json.loads(response_text)
            
            patches = [FilePatch(**patch) for patch in solution_data.get("patches", [])]
            
            return SolutionResult(
                category=ErrorCategory.DEPLOYMENT,
                summary=solution_data["summary"],
                detailed_explanation=solution_data["detailed_explanation"],
                patches=patches,
                recommended_actions=solution_data.get("recommended_actions", []),
                confidence=solution_data.get("confidence", 0.6),
            )
        else:
            # No deployment config found, provide guidance
            return SolutionResult(
                category=ErrorCategory.DEPLOYMENT,
                summary="Deployment configuration issue",
                detailed_explanation=f"Deployment error detected. This may be related to infrastructure or configuration.\n\nError details:\n{error_log[:500]}",
                investigation_steps=[
                    "Check deployment configuration files",
                    "Verify infrastructure resources are available",
                    "Review deployment logs for specific error details",
                    "Check service health and connectivity",
                ],
                recommended_actions=[
                    "Review deployment YAML/JSON files for syntax errors",
                    "Verify target environment is accessible",
                    "Check resource quotas and permissions",
                    "Test deployment in staging environment first",
                ],
                external_links=[
                    "https://kubernetes.io/docs/troubleshooting/",
                    "https://docs.docker.com/config/",
                ],
                confidence=0.5,
            )

    async def _generate_lint_fix(
        self, _error_log: str, _file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate fix for linting errors."""
        return SolutionResult(
            category=ErrorCategory.LINT_ERROR,
            summary="Linting errors detected",
            detailed_explanation="Run the linter locally and fix reported issues.",
            recommended_actions=[
                "Run linter locally: npm run lint --fix or ruff check --fix",
                "Review and commit fixes",
                "Consider adding pre-commit hooks",
            ],
            confidence=0.9,
        )

    async def _generate_test_analysis(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> SolutionResult:
        """Generate analysis for test failures."""
        test_file_content = None
        for ctx in file_contexts:
            if "test" in ctx.path.lower():
                test_file_content = ctx.content
                break

        prompt = get_test_analysis_prompt(error_log, test_file_content)
        response_text = await self._call_model(prompt)
        solution_data = json.loads(response_text)

        return SolutionResult(
            category=ErrorCategory.TEST_FAILURE,
            summary=solution_data["summary"],
            detailed_explanation=solution_data["detailed_explanation"],
            investigation_steps=solution_data.get("investigation_steps", []),
            recommended_actions=solution_data.get("recommended_actions", []),
            confidence=solution_data.get("confidence", 0.7),
        )

    async def _generate_external_guide(
        self, error_log: str, category: ErrorCategory
    ) -> SolutionResult:
        """Generate investigation guide for external issues."""
        prompt = get_external_guide_prompt(error_log, category.value)
        response_text = await self._call_model(prompt)
        solution_data = json.loads(response_text)

        return SolutionResult(
            category=category,
            summary=solution_data["summary"],
            detailed_explanation=solution_data["detailed_explanation"],
            investigation_steps=solution_data.get("investigation_steps", []),
            recommended_actions=solution_data.get("recommended_actions", []),
            external_links=solution_data.get("external_links", []),
            confidence=solution_data.get("confidence", 0.6),
        )

    def _generate_unknown_guidance(
        self, _error_log: str, classification: ErrorClassification
    ) -> SolutionResult:
        """Generate guidance for unknown errors."""
        return SolutionResult(
            category=ErrorCategory.UNKNOWN,
            summary="Unable to classify error automatically",
            detailed_explanation=f"Classification reasoning: {classification.reasoning}\n\nThis error requires manual investigation by the platform team.",
            investigation_steps=[
                "Review the full error log",
                "Check recent changes to the repository",
                "Look for similar issues in the past",
                "Contact platform team via Slack",
            ],
            recommended_actions=[
                "Post in #platform-team Slack channel with workflow link",
                "Include relevant context (recent changes, environment)",
            ],
            confidence=0.5,
        )
