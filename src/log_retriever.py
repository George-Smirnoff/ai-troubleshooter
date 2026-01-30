"""Automatic log retrieval from GitHub Actions API."""

import logging
import re
from typing import NamedTuple

import aiohttp
from github import Github
from github.GithubException import GithubException

logger = logging.getLogger(__name__)


class FailedStepInfo(NamedTuple):
    """Information about a failed step."""

    step_name: str
    job_name: str
    step_number: int
    conclusion: str
    logs: str


class LogRetriever:
    """Retrieves logs from GitHub Actions workflow runs."""

    def __init__(self, github_token: str):
        """Initialize with GitHub token."""
        self.github = Github(github_token)
        self.token = github_token

    async def get_failed_step_logs(
        self,
        repository: str,
        run_id: str,
        job_name: str | None = None,
    ) -> FailedStepInfo | None:
        """
        Get logs from the last failed step in the workflow run.

        Args:
            repository: Repository in format "owner/repo"
            run_id: The workflow run ID
            job_name: Optional specific job name to look for

        Returns:
            FailedStepInfo with step details and logs, or None if not found
        """
        try:
            repo = self.github.get_repo(repository)
            run = repo.get_workflow_run(int(run_id))

            # Get all jobs in this run
            jobs = run.jobs()

            failed_step = None
            target_job = None

            for job in jobs:
                # Skip if specific job requested and this isn't it
                if job_name and job.name != job_name:
                    continue

                # Check if this job has failed steps
                if job.conclusion == "failure":
                    # Find the failed step in this job
                    for step in job.steps:
                        if step.conclusion == "failure":
                            failed_step = step
                            target_job = job
                            break

                    if failed_step:
                        break

            if not failed_step or not target_job:
                logger.warning("No failed step found in workflow run")
                return None

            logger.info(
                f"Found failed step: '{failed_step.name}' in job '{target_job.name}'"
            )

            # Get the logs for this job (smart fetch)
            step_logs = await self._fetch_job_logs(repository, target_job.id, failed_step.name)

            return FailedStepInfo(
                step_name=failed_step.name,
                job_name=target_job.name,
                step_number=failed_step.number,
                conclusion=failed_step.conclusion,
                logs=step_logs,
            )

        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Error retrieving logs: {e}")
            return None

    async def _fetch_job_logs(self, repository: str, job_id: int, step_name: str | None = None) -> str:
        """
        Fetch logs for a specific job, optimized for large files.
        If step_name is provided, attempts to fetch only the relevant part.
        """
        url = f"https://api.github.com/repos/{repository}/actions/jobs/{job_id}/logs"

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        async with aiohttp.ClientSession() as session:
            # 1. Check if server supports Range requests and get size
            async with session.head(url, headers=headers, allow_redirects=True) as head_resp:
                if head_resp.status != 200:
                    logger.error(f"Failed to check log size: {head_resp.status}")
                    return ""
                
                # Check for redirection - GitHub API redirects to storage (Blob/S3)
                # The final URL is where we need to check capabilities
                final_url = str(head_resp.url)
                content_length = int(head_resp.headers.get("Content-Length", 0))
                accept_ranges = head_resp.headers.get("Accept-Ranges", "none")

            # 2. If Range supported and step_name known, scan backwards
            if accept_ranges == "bytes" and content_length > 0 and step_name:
                return await self._fetch_smart_logs(session, final_url, content_length, step_name)

            # 3. Fallback: Stream full log (for small files or no range support)
            return await self._fetch_full_stream(session, url, headers)

    async def _fetch_smart_logs(
        self, session: aiohttp.ClientSession, url: str, total_size: int, step_name: str
    ) -> str:
        """Scan logs backwards in chunks to find the failing step."""
        CHUNK_SIZE = 16 * 1024  # 16KB chunks
        MAX_SCAN_BYTES = 1 * 1024 * 1024  # Max scan 1MB
        
        current_end = total_size
        collected_chunks: list[str] = []
        found_start = False
        bytes_scanned = 0

        # Escape special characters for regex
        escaped_name = re.escape(step_name)
        # Patterns to find start of step
        # 1. ##[group]Run step-name
        # 2. ##[group]step-name
        start_pattern = re.compile(
            rf"##\[group\](?:Run )?{escaped_name}", re.IGNORECASE
        )

        while current_end > 0 and bytes_scanned < MAX_SCAN_BYTES:
            start_pos = max(0, current_end - CHUNK_SIZE)
            headers = {"Range": f"bytes={start_pos}-{current_end - 1}"}
            
            async with session.get(url, headers=headers) as resp:
                if resp.status not in [200, 206]:
                    logger.warning(f"Chunk fetch failed: {resp.status}")
                    break
                
                chunk_text = await resp.text(errors="ignore")
                collected_chunks.insert(0, chunk_text)
                
                # Check for step start in this chunk
                if start_pattern.search(chunk_text):
                    found_start = True
                    break
            
            bytes_scanned += (current_end - start_pos)
            current_end = start_pos
            
            if found_start:
                break

        full_text = "".join(collected_chunks)
        
        # We assume the step ends at the end of the log or until we stopped scanning
        # So we just need to find the START of the step in the collected text
        lines = full_text.splitlines()
        step_lines: list[str] = []
        capture = False
        
        # Find start line index
        start_idx = -1
        for i, line in enumerate(lines):
            if start_pattern.search(line):
                start_idx = i
                break
        
        if start_idx != -1:
            # Return from start of step to end of captured logs
            # Limit to last 500 lines as safety guard per user requirement
            relevant_lines = lines[start_idx:]
            if len(relevant_lines) > 500:
                # Keep the header line
                header = relevant_lines[0]
                # Keep the last 499 lines
                tail = relevant_lines[-499:]
                relevant_lines = [header, "... (truncated for brevity) ..."] + tail
            return "\n".join(relevant_lines)
            
        # If we scanned max bytes but didn't find start, return last chunk as best effort
        return "\n".join(lines[-500:])

    async def _fetch_full_stream(
        self, session: aiohttp.ClientSession, url: str, headers: dict[str, str]
    ) -> str:
        """Stream full logs line-by-line (fallback)."""
        async with session.get(url, headers=headers) as resp:
            if resp.status != 200:
                return ""
            
            # Read last 2000 lines max to prevent memory issues
            lines = []
            MAX_LINES = 2000
            
            async for line in resp.content:
                decoded = line.decode('utf-8', errors='ignore')
                lines.append(decoded)
                if len(lines) > MAX_LINES:
                    lines.pop(0) # Keep rolling window
            
            return "".join(lines)


def is_minimal_step_outcomes(step_outcomes: str) -> bool:
    """
    Check if the input is minimal (just outcomes, not actual logs).

    Returns True if we should try to auto-retrieve logs.
    """
    if not step_outcomes or len(step_outcomes.strip()) < 10:
        return True

    # Check if it only contains outcome-like values
    lines = [line.strip() for line in step_outcomes.strip().split("\n") if line.strip()]

    outcome_pattern = re.compile(
        r"^[\w\s\-]+:\s*(success|failure|cancelled|skipped)$", re.IGNORECASE
    )

    outcome_lines = sum(1 for line in lines if outcome_pattern.match(line))

    # If most lines are just outcomes, we need real logs
    if len(lines) > 0 and outcome_lines / len(lines) >= 0.5:
        return True

    # Check if there's any actual error content (stack traces, error messages)
    has_error_content = any(
        indicator in step_outcomes.lower()
        for indicator in [
            "error:",
            "exception",
            "traceback",
            "failed",
            "fatal",
            "cannot",
            "unable to",
            "not found",
            "permission denied",
            "exit code",
        ]
    )

    return not has_error_content
