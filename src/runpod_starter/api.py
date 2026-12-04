"""Keep management requests and queue jobs on their respective API hosts."""

import os
import re
import time

import requests
from runpod.cli.groups.config.functions import get_credentials

BASES = {
    "management": "https://api.runpod.io/v2",
    "jobs": "https://api.runpod.ai/v2",
}
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED", "TIMED_OUT"}


def get_api_key():
    """Use the same environment or saved profile for notebook and HTTP clients."""
    key = os.getenv("RUNPOD_API_KEY")
    if key:
        return key
    profile = os.getenv("RUNPOD_PROFILE", "").strip() or "default"
    return (get_credentials(profile) or {}).get("api_key", "")


class ApiError(RuntimeError):
    """HTTP failure with a safe message; response bodies may contain user data."""

    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(f"Runpod returned HTTP {status_code}. See docs/troubleshooting.md.")


def segment(value):
    """Accept a resource ID, never an arbitrary URL or path."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Set a non-empty Runpod resource ID (letters, numbers, _ or -).")
    return value


class RunpodClient:
    def __init__(self, *, live=False, allow_mutations=False, api_key=None):
        self.live = live
        self.allow_mutations = allow_mutations
        if api_key is None:
            api_key = get_api_key()
        self.api_key = api_key
        self.session = requests.Session()

    def plan(self, method, path, *, api="management", payload=None, params=None):
        if api not in BASES:
            raise ValueError("Choose api='management' or api='jobs'.")
        # Restrict paths so credentials cannot be sent to a supplied external URL.
        if not re.fullmatch(r"/[A-Za-z0-9_/-]*", path) or "//" in path:
            raise ValueError("Use a relative API path; pass query parameters using params=.")
        method = method.upper()
        if method not in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
            raise ValueError("Unsupported HTTP method.")
        return {"method": method, "url": BASES[api] + path, "json": payload, "params": params}

    def request(self, method, path, *, api="management", payload=None, params=None, timeout=30):
        plan = self.plan(method, path, api=api, payload=payload, params=params)
        if not self.live:
            raise RuntimeError("Cloud calls are disabled. Review the plan, then set LIVE = True.")
        if plan["method"] != "GET" and not self.allow_mutations:
            raise RuntimeError(
                "This call can change resources or submit work. Enable ALLOW_MUTATIONS."
            )
        if not self.api_key.strip():
            raise RuntimeError(
                "Save an API key in notebook 00 (or run rp login), then recreate the client. "
                "For CI, set RUNPOD_API_KEY."
            )
        try:
            response = self.session.request(
                **plan,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=timeout,
                allow_redirects=False,
            )
        except requests.RequestException:
            raise RuntimeError(
                "Runpod request failed in transit. Check connectivity and job status."
            ) from None
        if not 200 <= response.status_code < 300:
            raise ApiError(response.status_code)
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            raise RuntimeError("Expected JSON from Runpod; check the API operation.") from None


def wait_for_job(client, endpoint_id, job_id, *, timeout=180, interval=2):
    """Bound polling without automatically resubmitting potentially billable jobs."""
    if timeout <= 0 or interval <= 0:
        raise ValueError("timeout and interval must be positive seconds.")
    path = f"/{segment(endpoint_id)}/status/{segment(job_id)}"
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Polling stopped. Job {job_id} may still be running; inspect or cancel it."
            )
        result = client.request("GET", path, api="jobs", timeout=min(30, remaining))
        status = result.get("status")
        if status == "COMPLETED":
            return result
        if status in TERMINAL:
            raise RuntimeError(f"Job {job_id} ended with {status}; inspect it in the console.")
        if status not in {"IN_QUEUE", "IN_PROGRESS"}:
            raise RuntimeError(
                f"Unexpected job status: {status!r}. Inspect the job before retrying."
            )
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(interval, remaining))
