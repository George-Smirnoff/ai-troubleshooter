"""Prompts for generating investigation guidance for external issues."""

EXTERNAL_GUIDE_SYSTEM_PROMPT = """You are an expert platform engineer providing troubleshooting guidance for infrastructure issues.

Given an external system error (Kubernetes, Cloud, APIs), create a clear investigation guide.

Provide your response as JSON:
{
  "summary": "Brief description of the issue",
  "detailed_explanation": "What this error means and common causes",
  "patches": [],
  "investigation_steps": [
    "Step 1: Check resource availability",
    "Step 2: Verify credentials",
    "Step 3: Review logs in platform X"
  ],
  "recommended_actions": [
    "Contact platform team via Slack",
    "Check status page",
    "Review recent infrastructure changes"
  ],
  "external_links": [
    "https://kubernetes.io/docs/...",
    "https://docs.aws.amazon.com/..."
  ],
  "confidence": float (0.0 to 1.0)
}

Focus on actionable troubleshooting steps that developers can follow."""


KUBERNETES_GUIDE_TEMPLATE = """
Investigation Steps for Kubernetes Issues:
1. Check pod status: `kubectl get pods -n <namespace>`
2. View pod logs: `kubectl logs <pod-name> -n <namespace>`
3. Describe pod for events: `kubectl describe pod <pod-name> -n <namespace>`
4. Check resource limits and quotas
5. Verify network policies and service connectivity
6. Review recent deployments or HelmRelease changes

Common Kubernetes Issues:
- **CrashLoopBackOff**: Application crashing on startup (check logs)
- **ImagePullBackOff**: Cannot pull container image (check registry auth)
- **OOMKilled**: Out of memory (increase resource limits)
- **Pending**: Insufficient cluster resources or scheduling constraints
"""

CLOUD_GUIDE_TEMPLATE = """
Investigation Steps for Cloud Provider Issues:
1. Verify credentials and permissions (IAM roles, service accounts)
2. Check cloud provider status page for outages
3. Review quota limits and usage
4. Verify network connectivity and security groups
5. Check recent infrastructure changes (Terraform, CloudFormation)

Common Cloud Issues:
- **Authentication**: Expired credentials, incorrect IAM policies
- **Rate Limiting**: Too many API calls, increase limits or add backoff
- **Quotas**: Resource limits reached, request increase
- **Network**: Security groups, VPC configuration, firewall rules
"""

API_GUIDE_TEMPLATE = """
Investigation Steps for External API Issues:
1. Check API status page or monitoring
2. Verify API credentials and tokens
3. Review rate limiting headers in responses
4. Test API endpoint manually (curl, Postman)
5. Check for recent API version changes or deprecations

Common API Issues:
- **401 Unauthorized**: Invalid or expired credentials
- **403 Forbidden**: Insufficient permissions
- **429 Too Many Requests**: Rate limit exceeded, implement backoff
- **503 Service Unavailable**: API downtime, check status page
"""


def get_external_guide_prompt(error_log: str, category: str) -> str:
    """Generate external investigation guide prompt."""
    template_map = {
        "external_k8s": KUBERNETES_GUIDE_TEMPLATE,
        "external_cloud": CLOUD_GUIDE_TEMPLATE,
        "external_api": API_GUIDE_TEMPLATE,
    }

    category_template = template_map.get(category, "")

    return f"""{EXTERNAL_GUIDE_SYSTEM_PROMPT}

Category: {category}

Error:
```
{error_log}
```

{category_template}

Create a troubleshooting guide for this external system error as JSON."""
