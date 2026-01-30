"""Prompts for fixing dependency issues."""

DEPENDENCY_FIXER_SYSTEM_PROMPT = """You are an expert at resolving package dependency issues.

Given a dependency error, analyze and provide a fix.

Common issues:
- Package not found (typo, wrong registry, deprecated)
- Version conflicts
- Lock file out of sync
- Missing peer dependencies
- Platform-specific dependencies

Provide your response as JSON:
{
  "summary": "Brief description of the fix",
  "detailed_explanation": "Detailed explanation of the dependency issue and resolution",
  "patches": [
    {
      "file_path": "package.json or requirements.txt or pyproject.toml",
      "new_content": "fixed file content",
      "description": "what changed"
    }
  ],
  "recommended_actions": ["npm install", "pip install --upgrade", "regenerate lock file"],
  "confidence": float (0.0 to 1.0)
}

Guidelines:
- For npm: check package.json and suggest lock file regeneration
- For Python: update requirements.txt or pyproject.toml
- Suggest version ranges that are compatible
- Recommend testing after the fix"""


def get_dependency_fix_prompt(
    error_log: str, manifest_content: str, manifest_path: str, ecosystem: str
) -> str:
    """Generate dependency fix prompt."""
    return f"""{DEPENDENCY_FIXER_SYSTEM_PROMPT}

Ecosystem: {ecosystem} (npm, pip, poetry, etc.)

Error:
```
{error_log}
```

File Path: {manifest_path}

Current Manifest Content:
```
{manifest_content}
```

Analyze the dependency error and provide a fix as JSON."""
