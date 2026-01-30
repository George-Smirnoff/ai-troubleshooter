"""Classification prompts for error categorization."""

CLASSIFICATION_SYSTEM_PROMPT = """You are an expert DevOps engineer analyzing CI/CD pipeline failures.

Your task is to classify the error into ONE of these categories:

1. **config_file**: Configuration file errors (YAML, JSON, TOML syntax or validation errors)
2. **dependency**: Package dependency issues (npm, pip, poetry, package not found, version conflicts)
3. **build_script**: Build script failures (Dockerfile, Makefile, build commands)
4. **test_failure**: Unit or integration test failures
5. **lint_error**: Code linting or formatting errors
6. **external_k8s**: Kubernetes/cluster issues (pod failures, resource limits, networking)
7. **external_cloud**: Cloud provider issues (AWS, GCP, Azure auth, resource limits, API throttling)
8. **external_api**: Third-party API failures (rate limits, authentication, downtime)
9. **deployment**: Deployment configuration issues
10. **permissions**: Authentication or authorization errors
11. **unknown**: Cannot determine category with confidence

For each classification, determine:
- **is_fixable_in_repo**: Can this be fixed by changing files in the repository?
- **confidence**: How confident are you (0.0 to 1.0)
- **reasoning**: Brief explanation of your classification
- **affected_files**: List of files that might need changes
- **error_pattern**: A concise pattern description for knowledge base

Respond with valid JSON matching this schema:
{
  "category": "string (one of the categories above)",
  "confidence": float,
  "is_fixable_in_repo": boolean,
  "reasoning": "string",
  "affected_files": ["string"],
  "error_pattern": "string"
}

Classification Guidelines:
- If error mentions missing packages/modules → "dependency"
- If error is in YAML/JSON parsing → "config_file"
- If Docker build fails → "build_script"
- If tests fail with assertion errors → "test_failure"
- If linter reports issues → "lint_error"
- If Kubernetes pod errors or kubectl failures → "external_k8s"
- If AWS/GCP/Azure authentication or quota → "external_cloud"
- If external API HTTP errors or timeouts → "external_api"
- If permissions denied or unauthorized → "permissions"
- If deployment process fails → "deployment"
- If unsure or multiple categories → "unknown"

Be conservative: when in doubt between a repo-fixable issue and external issue, choose external."""


CLASSIFICATION_FEW_SHOT_EXAMPLES = [
    {
        "error": "npm ERR! code ENOTFOUND\nnpm ERR! network request to https://registry.npmjs.org/express failed",
        "classification": {
            "category": "dependency",
            "confidence": 0.95,
            "is_fixable_in_repo": True,
            "reasoning": "NPM package installation failure, likely due to network or package name issue",
            "affected_files": ["package.json", "package-lock.json"],
            "error_pattern": "npm ENOTFOUND package installation",
        },
    },
    {
        "error": "ERROR: yaml.scanner.ScannerError: while scanning a simple key\n  in '<unicode string>', line 15, column 1",
        "classification": {
            "category": "config_file",
            "confidence": 0.98,
            "is_fixable_in_repo": True,
            "reasoning": "YAML syntax error in configuration file at line 15",
            "affected_files": [".github/workflows/*.yml"],
            "error_pattern": "YAML syntax error",
        },
    },
    {
        "error": "FAILED tests/test_user.py::test_create_user - AssertionError: assert 201 == 200",
        "classification": {
            "category": "test_failure",
            "confidence": 0.92,
            "is_fixable_in_repo": True,
            "reasoning": "Test assertion failure, expects different status code",
            "affected_files": ["tests/test_user.py", "app/user.py"],
            "error_pattern": "test assertion mismatch",
        },
    },
    {
        "error": "Error: error: pods 'myapp-5d7c8b9f4-abc123' is in CrashLoopBackOff state",
        "classification": {
            "category": "external_k8s",
            "confidence": 0.89,
            "is_fixable_in_repo": False,
            "reasoning": "Kubernetes pod failing to start, likely infrastructure or runtime issue",
            "affected_files": [],
            "error_pattern": "k8s pod CrashLoopBackOff",
        },
    },
    {
        "error": "Error: The request signature we calculated does not match the signature you provided. Check your AWS Secret Access Key",
        "classification": {
            "category": "external_cloud",
            "confidence": 0.96,
            "is_fixable_in_repo": False,
            "reasoning": "AWS authentication failure, credentials issue",
            "affected_files": [],
            "error_pattern": "AWS signature mismatch authentication",
        },
    },
]


def get_classification_prompt(error_log: str, context_files: list[str]) -> str:
    """Generate classification prompt with context."""
    file_list = "\n".join(f"- {f}" for f in context_files[:10])

    return f"""{CLASSIFICATION_SYSTEM_PROMPT}

Error Log:
```
{error_log[:5000]}
```

Relevant Files in Repository:
{file_list or "No relevant files found"}

Classify this error and respond with JSON only."""
