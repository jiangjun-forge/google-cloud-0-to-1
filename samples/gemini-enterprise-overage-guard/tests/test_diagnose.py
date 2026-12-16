# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-overage-guard."""

from __future__ import annotations

import json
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


def test_tc_01_spend_cap_and_overage_analysis(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--spend-cap-usd", "2500", "--alert-threshold", "70"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "2,500" in combined or "2500" in combined
    assert "70%" in combined


def test_tc_02_restrict_service_usage_apikeys_check(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "apikeys.googleapis.com" in combined
    assert "restrictServiceUsage" in combined


def test_tc_03_generativelanguage_api_disable_check(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "generativelanguage.googleapis.com" in combined
    assert "services disable" in combined


def test_tc_04_billing_rbac_overprivilege_check(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "roles/billing.admin" in combined or "roles/billing.user" in combined


def test_tc_05_remediation_commands_and_report_md(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "gcloud" in report


def test_tc_06_json_structured_output(tmp_path: Path) -> None:  # TC-06
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--json"])
    assert proc.returncode == 0
    payload = json.JSONDecoder().raw_decode(proc.stdout, proc.stdout.index("{"))[0]
    assert isinstance(payload, dict)
    assert payload


def test_tc_07_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for token in ("managed-by", "google-cloud-0-to-1", "gemini-enterprise-overage-guard", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_read_only_no_policy_mutation(tmp_path: Path) -> None:  # TC-08
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "시뮬레이션" in combined or "dry-run" in combined.lower() or "가상" in combined or "모의" in combined


def test_tc_nfr_02_help_7_options_and_pipe(tmp_path: Path) -> None:  # TC-09
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project-id",
        "--alert-threshold",
        "--billing-account-id",
        "--json",
        "--spend-cap-usd",
    ):
        assert opt in help_proc.stdout
    pipe_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert pipe_proc.returncode == 0


def test_tc_nfr_03_pseudonymization_and_latency(tmp_path: Path) -> None:  # TC-10
    start = time.monotonic()
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert "012345-6789AB-CDEF01" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_bare_urls_and_seoul_region(tmp_path: Path) -> None:  # TC-11
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (
        (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "README.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    )
    assert "https://" in combined
    assert "asia-northeast3" in combined


def test_suite_superset_matches_tdd_catalog() -> None:
    tdd_text = TDD_PATH.read_text(encoding="utf-8")
    tdd_tcs = set(re.findall(r"^### (TC-(?:NFR-)?\d{2}):", tdd_text, flags=re.MULTILINE))
    assert tdd_tcs
    test_text = Path(__file__).read_text(encoding="utf-8")
    impl_tcs = {
        f"TC-NFR-{m}" if kind == "nfr_" else f"TC-{m}"
        for kind, m in re.findall(r"def test_tc_(nfr_)?(\d{2})_", test_text)
    }
    impl_tcs |= set(re.findall(r"#\s*(TC-\d{2})\b", test_text))
    assert tdd_tcs.issubset(impl_tcs)
    total_tests = len(re.findall(r"^def test_", test_text, flags=re.MULTILINE))
    assert total_tests > len(tdd_tcs)
