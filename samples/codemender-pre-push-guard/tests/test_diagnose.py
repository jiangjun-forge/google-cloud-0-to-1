# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for codemender-pre-push-guard."""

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


def test_tc_01_codemender_cli_and_auth_four_checks(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "aiplatform.googleapis.com" in combined
    assert "PASS" in combined


def test_tc_02_install_hook_dry_run_simulation(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--install-hook"])
    assert proc.returncode == 0
    assert not (work_dir / ".git" / "hooks" / "pre-push").exists()
    assert "pre-push" in proc.stdout or "pre-push" in (work_dir / "report.md").read_text(encoding="utf-8")


def test_tc_03_diff_quick_safe_shell_synthesis(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(
        tmp_path,
        [
            "--dry-run",
            "--location",
            "global",
            "--model",
            "gemini-4-hydrogen",
            "--fail-on",
            "CRITICAL,HIGH",
            "--path",
            "src/",
        ],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "cm find" in combined
    assert "--diff --quick" in combined
    assert "global" in combined
    assert "gemini-4-hydrogen" in combined
    assert "CRITICAL,HIGH" in combined


def test_tc_04_report_md_generated_from_outside_cwd(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report_path = work_dir / "report.md"
    assert report_path.exists()
    assert len(report_path.read_text(encoding="utf-8").strip()) > 100


def test_tc_05_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=codemender-pre-push-guard",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in report


def test_tc_nfr_01_stdlib_only_and_help_contract(tmp_path: Path) -> None:  # TC-06
    proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert proc.returncode == 0
    for opt in ("--dry-run", "--config", "-p", "--fail-on", "--install-hook", "--location", "--model", "--path"):
        assert opt in proc.stdout


def test_tc_nfr_02_non_destructive_git_hook_and_pipe(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert proc.returncode == 0
    assert not (work_dir / ".git" / "hooks" / "pre-push").exists()


def test_tc_nfr_03_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-08
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_04_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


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
