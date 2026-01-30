"""Data models for the AI troubleshooter."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ErrorCategory(str, Enum):
    """Error category classification."""

    CONFIG_FILE = "config_file"
    DEPENDENCY = "dependency"
    BUILD_SCRIPT = "build_script"
    TEST_FAILURE = "test_failure"
    LINT_ERROR = "lint_error"
    EXTERNAL_K8S = "external_k8s"
    EXTERNAL_CLOUD = "external_cloud"
    EXTERNAL_API = "external_api"
    DEPLOYMENT = "deployment"
    PERMISSIONS = "permissions"
    UNKNOWN = "unknown"


class ActionTaken(str, Enum):
    """Action taken by the troubleshooter."""

    PR_CREATED = "pr_created"
    GUIDANCE_PROVIDED = "guidance"
    PLATFORM_ESCALATED = "escalated"
    ANALYSIS_ONLY = "analysis_only"


class WorkflowContext(BaseModel):
    """GitHub workflow context."""

    repository: str
    workflow: str
    job: str
    run_id: str
    run_number: int
    sha: str
    ref: str
    actor: str
    event_name: str
    server_url: str = "https://github.com"

    @property
    def workflow_url(self) -> str:
        """Generate the workflow run URL."""
        return f"{self.server_url}/{self.repository}/actions/runs/{self.run_id}"


class FileContext(BaseModel):
    """Context about a relevant file."""

    path: str
    content: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    file_type: str


class ErrorClassification(BaseModel):
    """Result of error classification."""

    category: ErrorCategory
    confidence: float = Field(ge=0.0, le=1.0)
    is_fixable_in_repo: bool
    reasoning: str
    affected_files: list[str] = Field(default_factory=list)
    error_pattern: str


class FilePatch(BaseModel):
    """A patch to apply to a file."""

    file_path: str
    original_content: str | None = None
    new_content: str
    description: str


class SolutionResult(BaseModel):
    """Generated solution for an error."""

    category: ErrorCategory
    summary: str
    detailed_explanation: str
    patches: list[FilePatch] = Field(default_factory=list)
    investigation_steps: list[str] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)
    external_links: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class PRDetails(BaseModel):
    """Details about a created pull request."""

    url: str
    number: int
    branch: str
    title: str


class TroubleshooterOutput(BaseModel):
    """Final output from the troubleshooter."""

    error_category: str
    solution_summary: str
    pr_url: str | None = None
    action_taken: ActionTaken
    workflow_url: str
    classification: ErrorClassification
    solution: SolutionResult


class KnowledgeBaseEntry(BaseModel):
    """Entry in the knowledge base."""

    id: int | None = None
    error_pattern: str
    solution_summary: str
    category: ErrorCategory
    success_rate: float = Field(ge=0.0, le=1.0, default=0.0)
    times_used: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None
