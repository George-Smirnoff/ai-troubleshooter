"""Context collector for gathering relevant information from GitHub Actions."""

import json
import os
import re
from pathlib import Path

from src.models import FileContext, WorkflowContext


def sanitize_sensitive_data(text: str) -> str:
    """Remove sensitive data from text."""
    # Remove potential API keys, tokens, passwords
    patterns = [
        (
            r"(api[_-]?key|token|password|secret)\s*[:=]\s*['\"]?([a-zA-Z0-9_\-]+)['\"]?",
            r"\1: <REDACTED>",
        ),
        (r"Bearer\s+[a-zA-Z0-9_\-\.]+", "Bearer <REDACTED>"),
        (r"ghp_[a-zA-Z0-9]{36}", "ghp_<REDACTED>"),
        (r"gho_[a-zA-Z0-9]{36}", "gho_<REDACTED>"),
        (r"sk-[a-zA-Z0-9]{48}", "sk-<REDACTED>"),
    ]

    sanitized = text
    for pattern, replacement in patterns:
        sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)

    return sanitized


def parse_github_context(context_json: str) -> WorkflowContext:
    """Parse GitHub Actions context from JSON."""
    try:
        context = json.loads(context_json)

        return WorkflowContext(
            repository=context.get("repository", "unknown/unknown"),
            workflow=context.get("workflow", "unknown"),
            job=context.get("job", "unknown"),
            run_id=str(context.get("run_id", "0")),
            run_number=context.get("run_number", 0),
            sha=context.get("sha", "unknown"),
            ref=context.get("ref", "unknown"),
            actor=context.get("actor", "unknown"),
            event_name=context.get("event_name", "unknown"),
            server_url=context.get("server_url", "https://github.com"),
        )
    except json.JSONDecodeError:
        # Fallback to minimal context
        return WorkflowContext(
            repository="unknown/unknown",
            workflow="unknown",
            job="unknown",
            run_id="0",
            run_number=0,
            sha="unknown",
            ref="unknown",
            actor="unknown",
            event_name="unknown",
        )


def identify_relevant_files(error_log: str) -> list[str]:
    """Identify files mentioned in error logs."""
    # Match common file path patterns
    file_patterns = [
        r'File "([^"]+)"',  # Python tracebacks
        r"at ([a-zA-Z0-9_/.-]+\.(?:js|ts|py|go|java|rb|rs))",  # File.ext references
        r"(?:in|from) ([a-zA-Z0-9_/.-]+\.(?:yml|yaml|json|toml))",  # Config files
        r"File: ([^\s]+)",
        r"([a-zA-Z0-9_/.-]+):(\d+):(\d+)",  # file:line:col
    ]

    files = set()
    for pattern in file_patterns:
        matches = re.findall(pattern, error_log)
        for match in matches:
            if isinstance(match, tuple):
                match = match[0]
            files.add(match)

    return list(files)


def gather_relevant_files(
    workspace_path: Path, error_log: str, max_files: int = 10
) -> list[FileContext]:
    """Gather relevant files from the workspace."""
    relevant_files: list[FileContext] = []

    # Files mentioned in error
    mentioned_files = identify_relevant_files(error_log)

    # Common important files
    important_files = [
        "package.json",
        "package-lock.json",
        "requirements.txt",
        "pyproject.toml",
        "Dockerfile",
        "docker-compose.yml",
        ".github/workflows/*.yml",
        ".github/workflows/*.yaml",
        "Makefile",
        "pom.xml",
        "build.gradle",
    ]

    # Combine and prioritize
    all_candidates = mentioned_files + important_files

    for file_pattern in all_candidates[: max_files * 2]:  # Check more than needed
        if len(relevant_files) >= max_files:
            break

        # Handle glob patterns
        if "*" in file_pattern:
            base_dir = workspace_path / file_pattern.split("*")[0].rstrip("/")
            if base_dir.exists() and base_dir.is_dir():
                pattern = file_pattern.split("/")[-1]
                for file_path in base_dir.glob(pattern):
                    if file_path.is_file():
                        content = read_file_safe(file_path)
                        if content:
                            relevant_files.append(
                                FileContext(
                                    path=str(file_path.relative_to(workspace_path)),
                                    content=content,
                                    relevance_score=0.9 if file_pattern in mentioned_files else 0.5,
                                    file_type=file_path.suffix.lstrip("."),
                                )
                            )
                            if len(relevant_files) >= max_files:
                                break
        else:
            file_path = workspace_path / file_pattern
            if file_path.exists() and file_path.is_file():
                content = read_file_safe(file_path)
                if content:
                    relevant_files.append(
                        FileContext(
                            path=str(file_path.relative_to(workspace_path)),
                            content=content,
                            relevance_score=1.0 if file_pattern in mentioned_files else 0.6,
                            file_type=file_path.suffix.lstrip("."),
                        )
                    )

    # Sort by relevance
    relevant_files.sort(key=lambda f: f.relevance_score, reverse=True)
    return relevant_files[:max_files]


def read_file_safe(file_path: Path, max_size: int = 50000) -> str | None:
    """Safely read a file with size limit."""
    try:
        if file_path.stat().st_size > max_size:
            # Read only first part for large files
            with file_path.open("r", encoding="utf-8", errors="ignore") as f:
                return f.read(max_size) + "\n... (truncated)"
        else:
            with file_path.open("r", encoding="utf-8", errors="ignore") as f:
                return f.read()
    except Exception:
        return None


def collect_context(
    job_context: str, error_log: str, max_files: int = 10
) -> tuple[WorkflowContext, list[FileContext], str]:
    """Collect all relevant context for analysis."""
    # Parse workflow context
    workflow_context = parse_github_context(job_context)

    # Get workspace path
    workspace_path = Path(os.environ.get("GITHUB_WORKSPACE", "."))

    # Gather relevant files
    file_contexts = gather_relevant_files(workspace_path, error_log, max_files)

    # Sanitize error log
    sanitized_error = sanitize_sensitive_data(error_log)

    return workflow_context, file_contexts, sanitized_error
