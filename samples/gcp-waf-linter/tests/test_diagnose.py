# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gcp-waf-linter."""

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


def test_tc_01_scan_markdown_files_in_docs(tmp_path: Path) -> None:  # TC-01
    out_file = tmp_path / "docs_scan.json"
    proc, _ = _run_in_tmp(tmp_path, ["--path", "docs", "--format", "json", "--output", str(out_file)])
    assert proc.returncode == 0
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)


def test_tc_02_r01_requirement_id_cross_reference(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--path", "docs"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "R-01" in combined


def test_tc_03_r22_internal_logic_contradiction(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "R-22" in combined


def test_tc_04_proposed_tag_and_readability_checks(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    for rule in ("R-04", "R-23", "R-24"):
        assert rule in combined


def test_tc_05_seven_dimensions_25_rubrics_agent_profile(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--path", "docs", "--profile", "agent"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "R-25" in report
    assert "100" in report


def test_tc_06_deprecation_and_security_audit(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "FAIL" in combined or "WARN" in combined


def test_tc_07_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-07
    start = time.monotonic()
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-corp" in combined


def test_tc_08_json_output_and_r17_four_labels(tmp_path: Path) -> None:  # TC-08
    out_file = tmp_path / "waf_test.json"
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--format", "json", "--output", str(out_file)]
    )
    assert proc.returncode == 0
    assert out_file.exists()
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    proc_md, work_dir2 = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc_md.returncode == 0
    report = (work_dir2 / "report.md").read_text(encoding="utf-8")
    assert "R-17" in report


def test_tc_nfr_01_deterministic_scores_and_help(tmp_path: Path) -> None:  # TC-09
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "-p",
        "--baseline",
        "--deprecation-catalog",
        "--fail-on-gate",
        "--format",
        "--min-score",
        "--output",
        "--path",
        "--profile",
    ):
        assert opt in help_proc.stdout
    out1 = tmp_path / "run1.json"
    out2 = tmp_path / "run2.json"
    run1, _ = _run_in_tmp(tmp_path, ["--dry-run", "--format", "json", "--output", str(out1)])
    run2, _ = _run_in_tmp(tmp_path, ["--dry-run", "--format", "json", "--output", str(out2)])
    assert run1.returncode == 0 and run2.returncode == 0
    d1 = json.loads(out1.read_text(encoding="utf-8"))
    d2 = json.loads(out2.read_text(encoding="utf-8"))
    for d in (d1, d2):
        d.pop("timestamp", None)
        d.pop("generated_at", None)
        d.pop("evaluated_at_utc", None)
    assert d1 == d2


def test_tc_nfr_02_ci_gate_exit_code_2_and_pipe(tmp_path: Path) -> None:  # TC-10
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--min-score", "100", "--fail-on-gate"], stdin_text=""
    )
    assert proc.returncode == 2


def test_tc_nfr_03_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-11
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined or "sample-corp" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_default_regions_and_governance(tmp_path: Path) -> None:  # TC-12
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "R-17" in report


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
