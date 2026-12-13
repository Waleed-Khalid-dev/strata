"""S3 artifact upload and CloudFront static-site publishing tools."""

import mimetypes
from pathlib import Path
from typing import Any, Callable
import boto3

from strands import tool

from agent.tools.budget import TaskBudget
from agent.tools.code_tools import _safe_path

PRESIGN_EXPIRY_SECONDS = 86400


def _guess_content_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".html":
        return "text/html; charset=utf-8"
    if ext == ".css":
        return "text/css; charset=utf-8"
    if ext == ".js":
        return "application/javascript; charset=utf-8"
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def make_artifact_tools(
    workdir: Path,
    task_id: str,
    bucket: str,
    site_base_url: str,
    budget: TaskBudget,
    artifacts_out: list[dict[str, str]],
    s3_client: Any = None,
    region: str = "us-west-2",
) -> list[Callable]:
    """Create save_artifact and publish_site Strands tools backed by S3 + CloudFront."""
    client = s3_client or boto3.client("s3", region_name=region)
    base_url = site_base_url.rstrip("/")

    @tool
    @budget.enforce
    def save_artifact(sandbox_path: str) -> str:
        """Upload a workspace file to S3 and return a 24-hour presigned download link.

        Args:
            sandbox_path: Relative path of the file inside the task workspace.
        """
        target = _safe_path(workdir, sandbox_path)
        if not target.is_file():
            return f"File not found: {sandbox_path}"
        key = f"artifacts/{task_id}/{target.name}"
        client.upload_file(
            str(target),
            bucket,
            key,
            ExtraArgs={"ContentType": _guess_content_type(target)},
        )
        url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=PRESIGN_EXPIRY_SECONDS,
        )
        artifacts_out.append({"type": "file", "name": target.name, "url": url})
        return url

    @tool
    @budget.enforce
    def publish_site(sandbox_dir: str) -> str:
        """Upload all files in a workspace directory to S3 sites/ and return the public CloudFront URL.

        Args:
            sandbox_dir: Relative directory path containing index.html and static assets.
        """
        root = _safe_path(workdir, sandbox_dir)
        if not root.is_dir():
            return f"Directory not found: {sandbox_dir}"

        files = sorted(p for p in root.rglob("*") if p.is_file())
        if not files:
            return f"No files found in directory: {sandbox_dir}"

        for file_path in files:
            rel = str(file_path.relative_to(root)).replace("\\", "/")
            key = f"sites/{task_id}/{rel}"
            client.upload_file(
                str(file_path),
                bucket,
                key,
                ExtraArgs={"ContentType": _guess_content_type(file_path)},
            )

        url = f"{base_url}/{task_id}/index.html"
        artifacts_out.append({"type": "site", "name": "index.html", "url": url})
        return url

    return [save_artifact, publish_site]
