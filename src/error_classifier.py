"""AI-powered error classification using Google Gemini."""

import json
import logging

from google import genai  # type: ignore
from google.genai import types  # type: ignore

from src.models import ErrorCategory, ErrorClassification, FileContext
from src.prompts.classifier import CLASSIFICATION_FEW_SHOT_EXAMPLES, get_classification_prompt

logger = logging.getLogger(__name__)


class ErrorClassifier:
    """Classifies CI/CD errors using Gemini AI."""

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash"):
        """Initialize classifier with Gemini API."""
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name
        self.config = types.GenerateContentConfig(
            temperature=0.1,  # Low temperature for consistent classification
            top_p=0.95,
            top_k=40,
            max_output_tokens=2048,
            response_mime_type="application/json",
        )

    async def classify_error(
        self, error_log: str, file_contexts: list[FileContext]
    ) -> ErrorClassification:
        """Classify an error using AI."""
        try:
            # Prepare context
            context_files = [f.path for f in file_contexts]
            prompt = get_classification_prompt(error_log, context_files)

            # Add few-shot examples to improve accuracy
            contents = []
            for example in CLASSIFICATION_FEW_SHOT_EXAMPLES[:3]:  # Use top 3 examples
                contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part(text=f"Error:\n{example['error']}\n\nClassify this error.")],
                    )
                )
                contents.append(
                    types.Content(
                        role="model",
                        parts=[types.Part(text=json.dumps(example["classification"]))],
                    )
                )

            # Add actual query
            contents.append(
                types.Content(
                    role="user",
                    parts=[types.Part(text=prompt)],
                )
            )

            # Make API call using async
            logger.info("Calling Gemini API for error classification")
            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=self.config,
            )

            # Parse response
            classification_data = json.loads(response.text)

            return ErrorClassification(
                category=ErrorCategory(classification_data["category"]),
                confidence=classification_data["confidence"],
                is_fixable_in_repo=classification_data["is_fixable_in_repo"],
                reasoning=classification_data["reasoning"],
                affected_files=classification_data.get("affected_files", []),
                error_pattern=classification_data.get("error_pattern", ""),
            )

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response: {e}")
            logger.error(
                f"Response text: {response.text if 'response' in locals() else 'No response'}"
            )
            # Fallback to UNKNOWN
            return ErrorClassification(
                category=ErrorCategory.UNKNOWN,
                confidence=0.5,
                is_fixable_in_repo=False,
                reasoning="Failed to parse AI classification response",
                affected_files=[],
                error_pattern="parse_error",
            )
        except Exception as e:
            logger.error(f"Error during classification: {e}")
            return ErrorClassification(
                category=ErrorCategory.UNKNOWN,
                confidence=0.3,
                is_fixable_in_repo=False,
                reasoning=f"Classification failed: {str(e)}",
                affected_files=[],
                error_pattern="classification_error",
            )

    async def quick_classify(self, error_log: str) -> ErrorCategory:
        """Quick pattern-based classification (fallback)."""
        error_lower = error_log.lower()

        # Simple pattern matching
        if any(x in error_lower for x in ["yaml", "json", "toml", "parse error", "syntax error"]) and any(
            x in error_lower for x in [".yml", ".yaml", ".json", ".toml"]
        ):
            return ErrorCategory.CONFIG_FILE

        if any(
            x in error_lower
            for x in ["npm err", "pip", "package", "module not found", "cannot find module"]
        ):
            return ErrorCategory.DEPENDENCY

        if any(x in error_lower for x in ["docker", "dockerfile", "build failed"]):
            return ErrorCategory.BUILD_SCRIPT

        if any(x in error_lower for x in ["test failed", "tests failed", "failed test", "assertion", "expected", "pytest", "failures"]):
            return ErrorCategory.TEST_FAILURE

        if any(x in error_lower for x in ["eslint", "pylint", "flake8", "ruff"]):
            return ErrorCategory.LINT_ERROR

        if any(
            x in error_lower for x in ["kubectl", "kubernetes", "k8s", "pod", "crashloopbackoff"]
        ):
            return ErrorCategory.EXTERNAL_K8S

        if any(x in error_lower for x in ["aws", "gcp", "azure", "cloud", "signature"]):
            return ErrorCategory.EXTERNAL_CLOUD

        if any(x in error_lower for x in ["401", "403", "429", "503", "api"]):
            return ErrorCategory.EXTERNAL_API

        if any(x in error_lower for x in ["permission denied", "unauthorized", "forbidden"]):
            return ErrorCategory.PERMISSIONS

        return ErrorCategory.UNKNOWN
