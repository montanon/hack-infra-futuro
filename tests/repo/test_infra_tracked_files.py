"""Terraform inputs that CI needs must be tracked, not swallowed by `*.tfvars` in .gitignore (HIF-232 follow-up)."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_extra_dns_records_file_is_not_git_ignored() -> None:
    """The Resend DNS records live in infra/extra_dns_records.auto.tfvars. When .gitignore swallowed it, the records
    existed in Route 53 only because of a local apply, and the next apply from the repository planned to destroy them."""
    path = "infra/extra_dns_records.auto.tfvars"
    ignored = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT, check=False)
    assert ignored.returncode == 1, f"{path} is git-ignored: `git add` skips it and CI never sees the records"
    assert (ROOT / path).exists()
