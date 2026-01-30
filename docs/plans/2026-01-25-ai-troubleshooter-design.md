# AI-Powered CI/CD Troubleshooter - Design Document

**Date:** 2026-01-25  
**Status:** Approved  
**Author:** Platform Engineering Team

## Overview

An intelligent GitHub Actions composite action that uses Google Gemini AI to automatically diagnose CI/CD failures, classify errors, and either create automated fixes via PRs or provide investigation guidance to developers.

## Problem Statement

CI/CD failures require manual investigation time from developers and platform engineers. Many failures fall into repeatable categories (config issues, dependency problems) that could be automatically diagnosed and fixed, while infrastructure issues require platform team expertise. This solution bridges the gap with AI-powered analysis.

## Solution Architecture

### High-Level Flow

```
GitHub Workflow Failure
        ↓
Context Collection (workflow files, logs, configs)
        ↓
AI Classification (Gemini 2.0 Flash)
        ↓
    ┌───┴───────────────────┐
    ↓                       ↓
Config/Code Issues    External Issues
    ↓                       ↓
Create PR + Update KB   Investigation Guide
    ↓                       ↓
GitHub Job Summary      Platform Team Slack
```

### Core Components

#### 1. Context Collector
- Extracts GitHub Actions context (workflow, job, step info)
- Gathers relevant files (configs, package manifests, Dockerfiles)
- Structures error information for AI analysis
- Implements intelligent file pruning (max configurable context)

#### 2. Error Classifier
- Uses Gemini 2.0 Flash with structured JSON output
- Two-stage classification: quick pattern match → deep analysis if needed
- Returns error category + confidence score + fixable flag

**Error Categories:**
- `CONFIG_FILE`: YAML, JSON, TOML configuration issues
- `DEPENDENCY`: npm, pip, poetry dependency problems
- `BUILD_SCRIPT`: Dockerfile, Makefile, build script errors
- `TEST_FAILURE`: Unit/integration test failures
- `LINT_ERROR`: Code quality/formatting issues
- `EXTERNAL_K8S`: Kubernetes cluster issues
- `EXTERNAL_CLOUD`: AWS/GCP/Azure infrastructure
- `EXTERNAL_API`: Third-party API failures
- `DEPLOYMENT`: Deployment configuration issues
- `PERMISSIONS`: Authentication/authorization problems
- `UNKNOWN`: Requires manual platform team review

#### 3. Solution Generator
- Uses specialized prompts per error category
- For config/code issues: generates patches/fixes
- For external issues: creates investigation runbooks
- Updates knowledge base with solutions

#### 4. PR Creator
- Creates well-formatted PRs with AI-generated fixes
- Includes detailed description: problem → solution → verification
- Links to failed workflow run
- Adds appropriate labels (`ai-generated`, `auto-fix`)

#### 5. Knowledge Base
- SQLite database storing successful solutions
- Schema: `(error_pattern, solution, category, success_rate, metadata)`
- Semantic search using Gemini embeddings
- Auto-updates when AI-created PRs are merged

#### 6. Output Formatter
- Rich GitHub Job Summary (markdown)
- Workflow annotations for file/line-specific errors
- Structured JSON outputs for downstream automation

#### 7. Slack Notifier
- Posts to platform team channel for `UNKNOWN` errors
- Includes error details + workflow link
- Optional for all error types (configurable)

## Routing Logic

| Category | Action | Rationale |
|----------|--------|-----------|
| `CONFIG_FILE`, `DEPENDENCY`, `BUILD_SCRIPT`, `LINT_ERROR` | Create PR with fixes | Safe, reversible, high success rate |
| `TEST_FAILURE` | Analysis + suggested changes only | Logic changes need human review |
| `EXTERNAL_K8S`, `EXTERNAL_CLOUD`, `EXTERNAL_API` | Investigation guidance | Outside repo control |
| `DEPLOYMENT` | Hybrid: config PR / infrastructure guidance | Mix of fixable and external |
| `PERMISSIONS` | Guidance + security checklist | Sensitive area |
| `UNKNOWN` | Slack platform team + guidance | Escalation needed |

## Technology Stack

### Core Runtime
- **Language:** Python 3.11+ (performance, modern type hints)
- **Async:** `asyncio` for concurrent operations
- **Package Manager:** `pip` with `requirements.txt` + `pyproject.toml`

### Key Dependencies
- `google-generativeai` (>=0.8.0): Gemini API SDK
- `PyGithub` (>=2.1.1): GitHub API integration
- `aiosqlite` (>=0.20.0): Async SQLite for knowledge base
- `aiohttp` (>=3.9.0): Async HTTP for webhooks
- `pydantic` (>=2.5.0): Data validation and structured outputs

### Development Tools
- **Linting:** `ruff` (modern, fast, replaces flake8/black/isort)
- **Type Checking:** `mypy` with strict mode
- **Testing:** `pytest` + `pytest-asyncio` + `pytest-cov`
- **Mocking:** `responses` for HTTP, `unittest.mock` for objects
- **Security:** `bandit` + `safety`
- **Local Testing:** `act` for running GitHub Actions locally

## Composite Action Interface

### Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `gemini-api-key` | ✅ | - | Google Gemini API key |
| `step-outcomes` | ✅ | - | Step outcomes (enables auto-log retrieval) |
| `job-context` | ❌ | `${{ toJSON(github) }}` | Full GitHub context |
| `max-context-files` | ❌ | `10` | Max files to analyze |
| `enable-pr-creation` | ❌ | `true` | Allow automatic PRs |
| `github-token` | ❌ | `${{ github.token }}` | Token for PR creation |
| `slack-webhook-url` | ❌ | - | Platform team Slack webhook |
| `knowledge-base-path` | ❌ | - | Path for persistent KB |

### Outputs

| Output | Description |
|--------|-------------|
| `error-category` | Detected error category |
| `solution-summary` | Brief solution summary |
| `pr-url` | URL of created PR (if applicable) |
| `action-taken` | Action type: `pr_created`, `guidance`, `escalated` |

### Example Usage

```yaml
name: CI Pipeline

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Run Tests
        id: test
        run: npm test
        continue-on-error: true
      
      - name: AI Troubleshoot on Failure
        if: steps.test.outcome == 'failure'
        uses: your-org/ai-troubleshooter@v1
        with:
          gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
          step-outcomes: ${{ steps.test.outcome }}
          slack-webhook-url: ${{ secrets.PLATFORM_TEAM_SLACK }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
```

## Project Structure

```
ai-troubleshooter/
├── action.yml                      # Composite action definition
├── src/
│   ├── __init__.py
│   ├── main.py                     # Entry point
│   ├── models.py                   # Pydantic models
│   ├── context_collector.py       # Workflow context gathering
│   ├── error_classifier.py        # AI classification
│   ├── solution_generator.py      # Fix generation
│   ├── pr_creator.py              # GitHub PR automation
│   ├── knowledge_base.py          # SQLite + embeddings
│   ├── output_formatter.py        # Job summary generation
│   ├── slack_notifier.py          # Slack integration
│   └── prompts/
│       ├── __init__.py
│       ├── classifier.py          # Classification prompts
│       ├── config_fixer.py        # Config-specific prompts
│       ├── dependency_fixer.py    # Dependency prompts
│       ├── test_analyzer.py       # Test failure analysis
│       └── external_guide.py      # Investigation guidance
├── tests/
│   ├── __init__.py
│   ├── conftest.py                # Pytest fixtures
│   ├── unit/
│   │   ├── test_classifier.py
│   │   ├── test_solution_generator.py
│   │   ├── test_pr_creator.py
│   │   ├── test_knowledge_base.py
│   │   └── test_output_formatter.py
│   ├── integration/
│   │   ├── test_full_workflow.py
│   │   ├── test_pr_creation.py
│   │   └── test_gemini_integration.py
│   └── fixtures/
│       ├── sample_errors/
│       │   ├── npm_error.txt
│       │   ├── pytest_error.txt
│       │   ├── docker_error.txt
│       │   └── k8s_error.txt
│       └── mock_workflows/
│           ├── node-ci.yml
│           └── python-ci.yml
├── examples/
│   └── workflows/
│       ├── node-ci.yml            # Node.js CI example
│       ├── python-ci.yml          # Python CI example
│       ├── docker-build.yml       # Docker build example
│       └── kubernetes-deploy.yml  # K8s deployment example
├── docs/
│   ├── plans/
│   │   └── 2026-01-25-ai-troubleshooter-design.md
│   ├── CONFIGURATION.md           # Configuration guide
│   └── PROMPTS.md                 # Prompt engineering docs
├── pyproject.toml                  # Modern Python packaging
├── requirements.txt                # Production dependencies
├── requirements-dev.txt            # Development dependencies
├── ruff.toml                       # Linting configuration
├── mypy.ini                        # Type checking configuration
├── pytest.ini                      # Test configuration
├── .github/
│   └── workflows/
│       ├── ci.yml                 # CI for the action itself
│       └── release.yml            # Release automation
├── LICENSE
└── README.md
```

## Key Technical Decisions

### 1. Async/Await Architecture
**Decision:** Use `asyncio` throughout  
**Rationale:** Concurrent API calls when analyzing multiple files, non-blocking I/O for better performance in CI/CD environments

### 2. Token Management
**Decision:** Intelligent context window management with prioritization  
**Rationale:** Gemini 2.0 Flash supports 1M tokens, but we prioritize:
1. Error logs (most critical)
2. Failed workflow file
3. Related configuration files
4. Package manifests
5. Recent commits

### 3. Rate Limiting & Retries
**Decision:** Exponential backoff with jitter, max 3 retries  
**Rationale:** Handle API rate limits gracefully, don't fail workflows due to transient issues

### 4. Caching Strategy
**Decision:** In-memory cache with 24hr TTL for classification results  
**Rationale:** Similar errors in different repos/runs get instant responses

### 5. Security Considerations
- Never log API keys or tokens
- Sanitize sensitive data from error logs (credentials, tokens)
- Use GitHub's secret scanning prevention patterns
- Validate all inputs with Pydantic
- PR permissions: use minimum required scope

### 6. Error Handling
**Decision:** Fail gracefully with informative messages  
**Rationale:** If AI fails, still provide basic error context. Never fail the workflow.

## Testing Strategy

### Coverage Target
- **Overall:** >90%
- **Unit Tests:** >95%
- **Critical Paths:** 100% (classifier, PR creator)

### Test Layers

#### 1. Unit Tests (pytest)
```python
# Example test structure
def test_classify_npm_dependency_error():
    """Test classification of npm ENOTFOUND error"""
    
def test_pr_creation_formatting():
    """Verify PR body formatting and metadata"""
    
def test_knowledge_base_semantic_search():
    """Test embedding-based similarity search"""
```

**Coverage:**
- Each error category classification
- Prompt construction
- PR creation logic (mocked GitHub API)
- Knowledge base CRUD
- Output formatting
- Slack notifications

#### 2. Integration Tests
```python
@pytest.mark.integration
async def test_end_to_end_config_fix():
    """Real Gemini API call for config error → PR creation"""
```

**Coverage:**
- Real Gemini API calls (test API key)
- File I/O operations
- Classification → solution generation flow
- Webhook delivery

#### 3. Composite Action E2E Tests
```bash
# Using act to run locally
act -j test-node-failure -s GEMINI_API_KEY=$TEST_KEY
```

**Coverage:**
- Full GitHub Actions execution
- Input/output validation
- Job summary generation
- Multiple workflow scenarios

#### 4. Linting & Type Checking
```bash
# Continuous checks
ruff check src/ tests/           # Style, complexity, bugs
ruff format src/ tests/ --check  # Formatting
mypy src/ --strict               # Type safety
```

#### 5. Security Scanning
```bash
bandit -r src/                   # Security vulnerabilities
safety check                     # Dependency CVEs
pip-audit                        # Additional dependency scanning
```

### Verification Checklist

After implementation:
- ✅ Full test suite passes with >90% coverage
- ✅ All linting passes (ruff, mypy)
- ✅ Security scans clean
- ✅ Local testing with `act` successful
- ✅ Each error category tested with real examples
- ✅ PR creation validated in test repository
- ✅ Slack notifications working
- ✅ Performance: <30 second average response time
- ✅ Documentation complete and reviewed

## Performance Requirements

- **Response Time:** <30 seconds for 90% of cases
- **API Costs:** <$0.10 per invocation (Gemini Flash is cheap)
- **Token Efficiency:** Compress context intelligently
- **Concurrent Requests:** Support via async architecture

## Monitoring & Observability

**Metrics to Track:**
- Classification accuracy by category
- PR merge rate (success indicator)
- Average response time
- API error rate
- Knowledge base hit rate

**Logging:**
- Structured JSON logs
- Sanitized error contexts
- Classification decisions
- API response times

## Future Enhancements (Out of Scope for v1)

1. **Multi-model Support:** Fallback to Claude/GPT-4 if Gemini fails
2. **Advanced PR Features:** Auto-merge for low-risk fixes
3. **Learning Feedback Loop:** Track merged PRs to improve prompts
4. **Dashboard:** Analytics on common failure patterns
5. **Integration Tests:** AI-generated integration tests for fixes
6. **Cost Optimization:** Fine-tuned model for classification

## Success Criteria

1. **Accuracy:** >80% correct classification
2. **Usefulness:** >60% of created PRs merged
3. **Adoption:** Integrated in >5 repositories within 1 month
4. **Time Savings:** Reduce average debug time by >40%
5. **Developer Satisfaction:** Positive feedback from survey

## Security Considerations

- API keys stored as GitHub secrets
- Minimum required permissions for GitHub token
- No sensitive data in logs or summaries
- PR reviews required (no auto-merge in v1)
- Rate limiting to prevent abuse
- Input validation on all external data

## Rollout Plan

**Phase 1:** Internal testing (1-2 repos, platform team)  
**Phase 2:** Beta (5-10 repos, volunteers)  
**Phase 3:** General availability (all repos)  
**Phase 4:** Knowledge base sharing across org

---

**Approved by:** User  
**Next Steps:** Implementation planning
