# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for korea-nct-compliance-checker."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent.parent
TDD_PATH = SAMPLE_DIR / "docs" / "TDD.md"


def _run_in_tmp(
    tmp_path: Path, args: list[str], cwd_outside: bool = False, stdin_text: str | None = None
) -> tuple[subprocess.CompletedProcess[str], Path]:
    work_dir = tmp_path / "sample"
    if not work_dir.exists():
        shutil.copytree(
            SAMPLE_DIR,
            work_dir,
            ignore=shutil.ignore_patterns("tests", "__pycache__", ".pytest_cache"),
        )
    cwd = tmp_path if cwd_outside else work_dir
    proc = subprocess.run(
        [sys.executable, str(work_dir / "diagnose.py"), *args],
        cwd=str(cwd),
        input=stdin_text,
        stdin=None if stdin_text is not None else subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return proc, work_dir


def test_tc_01_resource_locations_policy_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "resourceLocations" in combined
    assert "asia-northeast3" in combined


def test_tc_02_rag_iam_deny_policy_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "aiplatform" in combined


def test_tc_03_seoul_cmek_double_encryption_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "-r", "asia-northeast3"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "CMEK" in combined or "kms" in combined.lower()


def test_tc_04_vertex_ai_seoul_endpoint_isolation(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "-r", "asia-northeast3"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "asia-northeast3-aiplatform.googleapis.com" in combined


def test_tc_05_cloud_audit_logs_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "DATA_READ" in combined or "Audit" in combined


def test_tc_06_allowed_policy_member_domains_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "allowedPolicyMemberDomains" in combined


def test_tc_07_access_approval_check(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "Access Approval" in combined or "enrolledServices" in combined


def test_tc_08_mandatory_four_labels_present(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for token in ("managed-by", "google-cloud-0-to-1", "korea-nct-compliance-checker", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_read_only_non_destructive(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert "DRY-RUN" in proc.stdout or "가상" in proc.stdout or "모의" in proc.stdout


def test_tc_nfr_02_help_4_options_and_dry_run(tmp_path: Path) -> None:
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in ("--dry-run", "--config", "-p", "-r"):
        assert opt in help_proc.stdout
    dry_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert dry_proc.returncode == 0


def test_tc_nfr_03_lightweight_execution_latency(tmp_path: Path) -> None:
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_04_pseudonymization_bare_urls_zero_pii(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_05_report_absolute_path_from_outside_cwd(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report_path = work_dir / "report.md"
    assert report_path.exists()
    assert len(report_path.read_text(encoding="utf-8").strip()) > 100


def test_suite_superset_matches_tdd_catalog() -> None:
    tdd_text = TDD_PATH.read_text(encoding="utf-8")
    tdd_tcs = set(re.findall(r"^### (TC-(?:NFR-)?\d{2}):", tdd_text, flags=re.MULTILINE))
    assert tdd_tcs
    test_text = Path(__file__).read_text(encoding="utf-8")
    impl_tcs = {
        f"TC-NFR-{m}" if kind == "nfr_" else f"TC-{m}"
        for kind, m in re.findall(r"def test_tc_(nfr_)?(\d{2})_", test_text)
    }
    assert tdd_tcs.issubset(impl_tcs)
    total_tests = len(re.findall(r"^def test_", test_text, flags=re.MULTILINE))
    assert total_tests > len(tdd_tcs)
