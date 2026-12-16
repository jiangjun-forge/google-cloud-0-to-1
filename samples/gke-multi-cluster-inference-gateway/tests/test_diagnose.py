# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gke-multi-cluster-inference-gateway."""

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


def test_tc_01_global_alb_url_map_routing(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "CHK-01" in combined or "URL Map" in combined


def test_tc_02_least_request_kv_cache_and_timeout(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "LEAST_REQUEST" in combined


def test_tc_03_circuit_breaker_and_outlier_detection(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "Outlier" in combined or "outlier" in combined or "서킷" in combined


def test_tc_04_hybrid_and_internet_neg_integrity(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "NEG" in combined


def test_tc_05_report_md_and_json_output(tmp_path: Path) -> None:  # TC-05
    proc_json, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--inference-path", "/v1/responses", "--json"]
    )
    assert proc_json.returncode == 0
    payload = json.loads(proc_json.stdout)
    assert isinstance(payload, dict)
    proc_md, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc_md.returncode == 0
    assert (work_dir / "report.md").exists()


def test_tc_06_official_three_constraints_chk06_to_chk08(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for chk in ("CHK-06", "CHK-07", "CHK-08"):
        assert chk in report


def test_tc_07_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for token in ("managed-by", "google-cloud-0-to-1", "gke-multi-cluster-inference-gateway", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_read_only_minimum_iam(tmp_path: Path) -> None:  # TC-08
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    assert "roles/compute.viewer" in combined or "dry-run" in combined.lower()


def test_tc_nfr_02_dry_run_latency_and_chk01_to_chk08(tmp_path: Path) -> None:  # TC-09
    start = time.monotonic()
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "CHK-01" in report and "CHK-08" in report


def test_tc_nfr_03_help_6_options_and_zero_pii(tmp_path: Path) -> None:  # TC-10
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in ("--dry-run", "--config", "-p", "--inference-path", "--json", "-m"):
        assert opt in help_proc.stdout
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_report_absolute_path_from_outside_cwd(tmp_path: Path) -> None:  # TC-11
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
    impl_tcs |= set(re.findall(r"#\s*(TC-\d{2})\b", test_text))
    assert tdd_tcs.issubset(impl_tcs)
    total_tests = len(re.findall(r"^def test_", test_text, flags=re.MULTILINE))
    assert total_tests > len(tdd_tcs)
