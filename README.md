# 🤖 AI-Powered CI/CD Troubleshooter

A GitHub Actions composite action that uses Google Gemini AI to automatically diagnose CI/CD failures, classify errors, and either create automated fixes via pull requests or provide detailed investigation guidance.

## 📋 Description

This action acts as an intelligent troubleshooting assistant for your CI/CD pipelines. When a workflow step fails, it:

1. **Collects context** - Gathers error logs, workflow files, and relevant repository files
2. **Classifies the error** - Uses AI to categorize into 11 error types
3. **Generates solutions** - Creates fixes or investigation guides based on the error type
4. **Takes action** - Either creates a PR with fixes, provides guidance, or escalates to your platform team

### What Makes It Intelligent?

- **Smart Routing**: Different strategies for different error types (config fixes get PRs, infrastructure issues get investigation guides)
- **Knowledge Base**: Learns from past solutions using semantic search with embeddings
- **Context-Aware**: Analyzes actual code and config files, not just error messages
- **Platform Team Integration**: Automatically escalates unknown issues to your team via Slack

---

## 🏗️ High-Level Architecture

```
┌─────────────────────────────────────────┐
│  GitHub Workflow Failure Detection      │
│  (Uses if: failure() condition)         │
└────────────────┬────────────────────────┘
                 ▼
┌─────────────────────────────────────────┐
│  AI Troubleshooter Composite Action     │
│                                          │
│  ┌────────────────────────────────────┐ │
│  │ Context Collector                  │ │
│  │ • Parse GitHub Actions context     │ │
│  │ • Identify relevant files          │ │
│  │ • Sanitize sensitive data          │ │
│  └─────────────┬──────────────────────┘ │
│                ▼                         │
│  ┌────────────────────────────────────┐ │
│  │ Error Classifier (Gemini AI)       │ │
│  │ • Categorize: 11 error types       │ │
│  │ • Confidence scoring               │ │
│  │ • Determine if fixable in repo     │ │
│  └─────────────┬──────────────────────┘ │
│                ▼                         │
│  ┌────────────────────────────────────┐ │
│  │ Knowledge Base Lookup              │ │
│  │ • Semantic search of past fixes    │ │
│  │ • SQLite + embeddings              │ │
│  └─────────────┬──────────────────────┘ │
│                ▼                         │
│  ┌────────────────────────────────────┐ │
│  │ Solution Generator                 │ │
│  │ • Fixable: Generate patches        │ │
│  │ • External: Investigation guide    │ │
│  │ • Unknown: Escalation path         │ │
│  └─────────────┬──────────────────────┘ │
│                ▼                         │
│       ┌────────┴────────┐               │
│       ▼                 ▼               │
│  ┌──────────┐   ┌──────────────┐       │
│  │ Create PR│   │ Slack Notify │       │
│  └──────────┘   └──────────────┘       │
│       │                 │               │
│       └────────┬────────┘               │
│                ▼                         │
│  ┌────────────────────────────────────┐ │
│  │ Output Formatter                   │ │
│  │ • GitHub Job Summary (markdown)    │ │
│  │ • Action outputs                   │ │
│  │ • Workflow annotations             │ │
│  └────────────────────────────────────┘ │
└─────────────────────────────────────────┘
```

---

## 📁 Code Structure

```
ai-troubleshooter/
├── action.yml              # Composite action definition (inputs/outputs)
│
├── src/                    # Python source code (~2000 lines)
│   ├── main.py            # Entry point & orchestration logic
│   ├── models.py          # Pydantic data models for type safety
│   │
│   ├── context_collector.py    # GitHub context & file gathering
│   ├── error_classifier.py     # AI-powered error classification
│   ├── solution_generator.py   # Category-specific solution generation
│   │
│   ├── knowledge_base.py       # SQLite + semantic search
│   ├── pr_creator.py           # GitHub PR automation
│   ├── slack_notifier.py       # Slack webhook integration
│   ├── output_formatter.py     # Job summaries & outputs
│   │
│   └── prompts/                # AI prompt templates
│       ├── classifier.py       # Error categorization prompts
│       ├── config_fixer.py     # Config file fix prompts
│       ├── dependency_fixer.py # Dependency resolution prompts
│       ├── test_analyzer.py    # Test failure analysis
│       └── external_guide.py   # Infrastructure troubleshooting
│
├── tests/                      # Comprehensive test suite
│   ├── conftest.py            # Pytest fixtures
│   ├── unit/                  # Unit tests
│   └── fixtures/              # Sample error logs
│
├── examples/workflows/        # Real-world usage examples
│   ├── node-ci.yml           # Node.js CI example
│   ├── python-ci.yml         # Python CI example
│   ├── docker-build.yml      # Docker build example
│   └── kubernetes-deploy.yml # K8s deployment example
│
├── pyproject.toml            # Python packaging & tool config
├── requirements.txt          # Production dependencies
└── README.md                 # This file
```

### Core Logic Flow

1. **main.py** orchestrates the entire flow
2. **context_collector.py** gathers workflow context and identifies relevant files
3. **error_classifier.py** calls Gemini API with structured prompts to categorize the error
4. **solution_generator.py** routes to appropriate fix generator based on category
5. **pr_creator.py** or **slack_notifier.py** executes the determined action
6. **output_formatter.py** creates GitHub Job Summary and sets action outputs

---

## 🎯 Error Categories & Actions

| Category | Description | Auto-Fix | Action Taken |
|----------|-------------|----------|--------------|
| `config_file` | YAML/JSON/TOML syntax errors | ✅ Yes | Create PR with fixes |
| `dependency` | npm, pip package issues | ✅ Yes | Create PR with updates |
| `build_script` | Dockerfile, Makefile errors | ✅ Yes | Create PR with fixes |
| `lint_error` | Code linting/formatting | ✅ Yes | Create PR with fixes |
| `test_failure` | Unit/integration test failures | ❌ No | Analysis only |
| `external_k8s` | Kubernetes/cluster issues | ❌ No | Investigation guide |
| `external_cloud` | AWS/GCP/Azure issues | ❌ No | Investigation guide |
| `external_api` | Third-party API failures | ❌ No | Investigation guide |
| `deployment` | Deployment configs | ⚠️ Hybrid | May create PR |
| `permissions` | Auth/access errors | ❌ No | Guidance only |
| `unknown` | Unclassifiable errors | ❌ No | Slack escalation |

---

## 🚀 Implementation Guide

### Prerequisites

#### 1. Google Gemini API Key

Get your free API key from [Google AI Studio](https://makersuite.google.com/app/apikey):

1. Visit https://makersuite.google.com/app/apikey
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the key (format: `AIza...`)

**Cost**: Gemini 2.0 Flash is extremely cheap (~$0.10 per 1000 requests)

#### 2. GitHub Permissions

The action requires the following permissions:

**For PR Creation:**
- `contents: write` - To create branches and commit files
- `pull-requests: write` - To create PRs

**For Job Summaries:**
- `actions: read` - To read workflow context (auto-granted)

**Setup in workflow:**
```yaml
permissions:
  contents: write
  pull-requests: write
```

Or use a **Personal Access Token (PAT)** with `repo` scope for cross-repository access.

#### 3. Slack Webhook (Optional)

For platform team notifications:

1. Go to https://api.slack.com/messaging/webhooks
2. Create a new webhook for your channel (e.g., #platform-team)
3. Copy the webhook URL (format: `https://hooks.slack.com/services/...`)

---

## 📦 Installation & Setup

### Step 1: Add Action to Your Repository

Option A: **Use directly from marketplace** (when published)
```yaml
uses: your-org/ai-troubleshooter@v1
```

Option B: **Clone to your organization**
```bash
# Clone this repository to your GitHub org
git clone https://github.com/your-org/ai-troubleshooter.git
```

### Step 2: Configure Secrets

Add to your repository or organization secrets (**Settings → Secrets → Actions**):

```
GEMINI_API_KEY: AIza...your-key-here
PLATFORM_TEAM_SLACK: https://hooks.slack.com/services/...  (optional)
```

### Step 3: Update Your Workflow

**Recommended Pattern** (runs once at end, only on failures):

```yaml
name: CI Pipeline

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    permissions:
      contents: write      # Required for PR creation
      pull-requests: write # Required for PR creation
    
    steps:
      - uses: actions/checkout@v4
      
      - name: Install Dependencies
        id: install
        run: npm ci
      
      - name: Run Tests
        id: test
        if: success()  # Only if install succeeded
        run: npm test
      
      - name: Build
        id: build
        if: success()  # Only if tests succeeded
        run: npm run build
      
      # AI Troubleshooter runs ONCE at the end
      # Only on actual failures (not cancellations or successes)
      - name: AI Troubleshoot on Failure
        if: failure()
        uses: your-org/ai-troubleshooter@v1
        with:
          gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
          step-outcomes: |
            Install: ${{ steps.install.outcome }}
            Test: ${{ steps.test.outcome }}
            Build: ${{ steps.build.outcome }}
          slack-webhook-url: ${{ secrets.PLATFORM_TEAM_SLACK }}
```

---

## ⚙️ Configuration Options

### Required Inputs

| Input | Description | Example |
|-------|-------------|---------|
| `gemini-api-key` | Google Gemini API key | `${{ secrets.GEMINI_API_KEY }}` |
| `step-outcomes` | Step outcomes (e.g. `success`, `failure`). When minimal, logs are auto-retrieved. | `${{ steps.test.outcome }}` |

### Optional Inputs

| Input | Default | Description |
|-------|---------|-------------|
| `job-context` | GitHub context | Full workflow context (auto-populated) |
| `max-context-files` | `10` | Maximum files to analyze |
| `enable-pr-creation` | `true` | Allow automatic PR creation |
| `github-token` | `${{ github.token }}` | Token for PR creation |
| `slack-webhook-url` | - | Slack webhook for escalations |
| `knowledge-base-path` | - | Path to persistent SQLite DB |

### Outputs

| Output | Description |
|--------|-------------|
| `error-category` | Detected error category |
| `solution-summary` | Brief solution summary |
| `pr-url` | URL of created PR (if any) |
| `action-taken` | Action type: `pr_created`, `guidance`, `escalated`, `analysis_only` |

---

## 🔧 Advanced Configuration

### Enable Knowledge Base (Learns from Past Fixes)

```yaml
- uses: your-org/ai-troubleshooter@v1
  with:
    gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
    step-outcomes: ${{ steps.test.outcome }}
    knowledge-base-path: '.ai-troubleshooter/kb.db'
```

The knowledge base will:
- Store successful solutions with embeddings
- Search for similar past errors using semantic similarity
- Track success rates based on PR merge status
- Improve suggestions over time

### Disable PR Creation (Analysis Only)

```yaml
- uses: your-org/ai-troubleshooter@v1
  with:
    gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
    step-outcomes: ${{ steps.lint.outcome }}
    enable-pr-creation: 'false'  # Only provide analysis
```

### Custom GitHub Token (Cross-Repository PRs)

```yaml
- uses: your-org/ai-troubleshooter@v1
  with:
    gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
    step-outcomes: ${{ steps.test.outcome }}
    github-token: ${{ secrets.PAT_TOKEN }}  # PAT with repo scope
```

---

## 🧪 Running Locally (Development)

### Setup

```bash
cd ai-troubleshooter

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements-dev.txt
```

### Run Tests

```bash
# Unit tests
pytest tests/unit/ -v

# With coverage
pytest --cov=src --cov-report=html

# Integration tests (requires API key)
export GEMINI_API_KEY=your-key
pytest tests/integration/ -v
```

### Linting & Formatting

```bash
# Check code quality
ruff check src/ tests/

# Auto-fix issues
ruff check src/ tests/ --fix

# Format code
ruff format src/ tests/
```

### Type Checking

```bash
mypy src/ --strict
```

---

## 📊 What to Expect

### GitHub Job Summary

After the action runs, you'll see a rich markdown summary in the GitHub Actions UI:

```
# 🤖 AI Troubleshooting Report

## Error Classification
| Property         | Value              |
|------------------|--------------------|
| Category         | dependency         |
| Confidence       | 95%                |
| Fixable in Repo  | ✅ Yes            |
| Action Taken     | pr_created         |

### Reasoning
NPM package not found error. The package 'express' is missing from package.json.

## Solution

### Summary
Add missing express dependency to package.json

### Details
The workflow failed because the 'express' package is referenced in code but not listed
in dependencies. This is a common issue after copying code without updating package.json.

### 📝 Proposed Changes

#### package.json
Add express to dependencies

### ✅ Recommended Actions
- Review the PR created at: https://github.com/org/repo/pull/123
- Test locally before merging
- Update package-lock.json: npm install
```

### Pull Request

For fixable issues, the action creates PRs with:

```markdown
## 🤖 AI-Generated Fix

### Problem
NPM install failed because 'express' package is missing from package.json

### Changes Made
- **package.json**: Added express@^4.18.0 to dependencies

### Confidence
85% - AI confidence in this fix

### Recommended Actions
- Run `npm install` locally to regenerate package-lock.json
- Test the application to ensure express is properly integrated
- Verify no other dependencies are missing

### Related Workflow
Failed workflow run: https://github.com/org/repo/actions/runs/123456
```

---

## 🔐 Security Considerations

### Sensitive Data

The action automatically sanitizes:
- API keys and tokens from error logs
- GitHub tokens (ghp_, gho_)
- AWS keys (AKIA...)
- Generic password/secret patterns

### Permissions

- **Minimal scope**: Use `${{ github.token }}` (auto-scoped to current repo)
- **For cross-repo**: Use PAT with minimum required permissions
- **Review PRs**: Always review AI-generated changes before merging

### API Key Storage

- ✅ Store in GitHub Secrets (encrypted at rest)
- ✅ Use organization-level secrets for sharing
- ❌ Never commit API keys to repository

---

## 💡 Best Practices

### 1. Workflow Design

✅ **DO: Run once at the end**
```yaml
- name: AI Troubleshoot
  if: failure()  # Single step, only on failures
  uses: your-org/ai-troubleshooter@v1
```

❌ **DON'T: Duplicate after each step**
```yaml
- name: Test
  run: npm test
  continue-on-error: true
- name: AI Troubleshoot Test  # ❌ Duplicated
  if: steps.test.outcome == 'failure'
```

### 2. Error Log Quality

Provide comprehensive context:
```yaml
step-outcomes: |
  Failed Step: ${{ steps.test.outcome }}
  Exit Code: ${{ steps.test.outputs.exit-code }}
```

### 3. Gradual Rollout

1. Start with 1-2 pilot repositories
2. Monitor classification accuracy and PR quality
3. Gather feedback from developers
4. Refine prompts based on real errors
5. Expand to more repositories

### 4. Knowledge Base Maintenance

- Review accumulated solutions periodically
- Archive outdated solutions
- Monitor success rates to identify ineffective patterns

---

## 🐛 Troubleshooting

### Action Not Running

**Problem**: Action doesn't execute on failure

**Solution**: Ensure `if: failure()` condition is set correctly

```yaml
- name: AI Troubleshoot
  if: failure()  # Required!
  uses: your-org/ai-troubleshooter@v1
```

### Permission Denied

**Problem**: Cannot create PRs

**Solution**: Add permissions to workflow

```yaml
permissions:
  contents: write
  pull-requests: write
```

### API Rate Limits

**Problem**: Gemini API quota exceeded

**Solution**: 
- Monitor usage in Google Cloud Console
- Request quota increase if needed
- Gemini Flash has generous free tier (15 RPM)

### Low Classification Accuracy

**Problem**: Errors frequently classified as `unknown`

**Solution**:
- Provide more context files via `max-context-files`
- Check that error logs are complete
- Report patterns to improve prompts

---

## 📞 Support & Contributing

### Getting Help

- **Issues**: GitHub Issues for bugs and feature requests
- **Discussions**: GitHub Discussions for questions
- **Platform Team**: Slack notifications for unknown errors

### Contributing

Contributions welcome! To add new error categories or improve prompts:

1. Fork the repository
2. Create feature branch
3. Add tests for new functionality
4. Ensure linting passes: `ruff check src/`
5. Submit pull request

---

## 🎓 How It Works (Technical Deep Dive)

### 1. Context Collection

```python
# context_collector.py
- Parse GitHub Actions context (repo, workflow, job, run ID)
- Identify files mentioned in error logs
- Gather relevant configs (package.json, requirements.txt, etc.)
- Sanitize sensitive data (API keys, tokens)
- Limit to max_context_files to manage token usage
```

### 2. AI Classification

```python
# error_classifier.py
- Call Gemini 2.0 Flash with structured JSON output
- Use few-shot examples for accuracy
- Return: category, confidence, is_fixable_in_repo, reasoning
- Fallback: Pattern-based classification if API fails
```

### 3. Solution Generation

```python
# solution_generator.py
- Route to category-specific prompt template
- For fixable: Generate file patches
- For external: Create investigation steps
- Return: summary, explanation, patches or guidance
```

### 4. Action Execution

```python
# pr_creator.py / slack_notifier.py
- Create branch from base ref
- Apply patches to files
- Create PR with detailed description
- Or send Slack notification for escalation
```

### 5. Output Generation

```python
# output_formatter.py
- Generate markdown Job Summary
- Set GitHub Actions outputs
- Create workflow annotations
```

---

## ✅ Quick Start Checklist

- [ ] Get Gemini API key from https://makersuite.google.com/app/apikey
- [ ] Add `GEMINI_API_KEY` to GitHub secrets
- [ ] (Optional) Add `PLATFORM_TEAM_SLACK` webhook to secrets
- [ ] Add action to workflow with `if: failure()` condition
- [ ] Add `permissions: contents: write, pull-requests: write`
- [ ] Test with an intentional failure
- [ ] Review the generated Job Summary
- [ ] If PR created, review and merge if correct
- [ ] Monitor and iterate based on results

---

**Built with ❤️ for DevOps teams | Powered by Google Gemini AI 🤖**
