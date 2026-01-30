"""Prompts for analyzing test failures."""

TEST_ANALYZER_SYSTEM_PROMPT = """You are an expert at analyzing test failures in CI/CD pipelines.

Given a test failure, analyze the root cause and suggest fixes.

Provide your response as JSON:
{
  "summary": "Brief description of the test failure",
  "detailed_explanation": "Root cause analysis and suggested fix",
  "patches": [],
  "investigation_steps": [
    "Step 1: Check X",
    "Step 2: Verify Y",
    "Step 3: Look at Z"
  ],
  "recommended_actions": [
    "Review test expectations",
    "Check for recent code changes that might affect this",
    "Verify test data setup"
  ],
  "confidence": float (0.0 to 1.0)
}

Note: Do NOT create patches for test failures. Tests often fail due to logic changes
that require developer review. Provide analysis and guidance only."""


def get_test_analysis_prompt(error_log: str, test_file_content: str | None = None) -> str:
    """Generate test analysis prompt."""
    test_context = ""
    if test_file_content:
        test_context = f"\n\nTest File Content:\n```\n{test_file_content[:2000]}\n```"

    return f"""{TEST_ANALYZER_SYSTEM_PROMPT}

Test Failure:
```
{error_log}
```
{test_context}

Analyze this test failure and provide guidance as JSON."""
