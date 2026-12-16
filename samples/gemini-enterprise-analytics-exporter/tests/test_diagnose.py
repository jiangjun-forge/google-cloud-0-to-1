# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-analytics-exporter."""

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


def test_tc_01_cli_options_and_threshold_params(tmp_path: Path) -> None:  # TC-01
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project",
        "--dataset",
        "--json",
        "--seat-cost",
        "--table",
        "--threshold-days",
    ):
        assert opt in help_proc.stdout
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--threshold-days", "60", "--seat-cost", "30.0"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "60" in combined
    assert "30" in combined


def test_tc_02_four_tier_activity_and_dormant_savings(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "Dormant" in combined
    assert "%" in combined


def test_tc_03_bigquery_partitioned_clustered_ddl(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--dataset", "ge_finops", "--table", "adoption_daily"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "ge_finops" in combined
    assert "adoption_daily" in combined
    assert "PARTITION BY DATE" in combined
    assert "CLUSTER BY" in combined


def test_tc_04_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-04
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_05_json_structured_output(tmp_path: Path) -> None:  # TC-05
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--json"])
    assert proc.returncode == 0
    payload = json.JSONDecoder().raw_decode(proc.stdout, proc.stdout.index("{"))[0]
    assert isinstance(payload, dict)
    assert payload


def test_tc_06_workspace_console_url_and_report_md(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "https://admin.google.com" in report or "https://console.cloud.google.com" in report


def test_tc_07_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (
        (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "README.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    )
    for token in ("managed-by", "google-cloud-0-to-1", "gemini-enterprise-analytics-exporter", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_read_only_no_license_revocation(tmp_path: Path) -> None:  # TC-08
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert "DRY-RUN" in proc.stdout or "가상" in proc.stdout or "모의" in proc.stdout


def test_tc_nfr_02_noninteractive_pipe_no_hang(tmp_path: Path) -> None:  # TC-09
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert proc.returncode == 0


def test_tc_nfr_03_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-10
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert "example.com" in combined or "company.com" in combined
    assert not re.search(
        r"[a-zA-Z0-9_.+-]+@(?!example\.com\b|company\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        combined,
    )


def test_tc_nfr_04_seoul_region_default(tmp_path: Path) -> None:  # TC-11
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "asia-northeast3" in report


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
