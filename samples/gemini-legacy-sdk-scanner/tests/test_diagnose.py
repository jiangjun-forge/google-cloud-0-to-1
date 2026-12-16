# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-legacy-sdk-scanner."""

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


def test_tc_01_cli_options_and_scan_path(tmp_path: Path) -> None:  # TC-01
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in ("--dry-run", "--config", "--project", "-p", "--path"):
        assert opt in help_proc.stdout
    scan_proc, _ = _run_in_tmp(tmp_path, ["-p", "."])
    assert scan_proc.returncode == 0


def test_tc_02_ast_regex_legacy_sdk_detection(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "google.generativeai" in combined or "vertexai.generative_models" in combined


def test_tc_03_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-03
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_04_google_genai_migration_and_report_md(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "from google import genai" in report
    assert "genai.Client" in report


def test_tc_05_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for token in ("managed-by", "google-cloud-0-to-1", "gemini-legacy-sdk-scanner", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_read_only_local_scan_no_mutation(tmp_path: Path) -> None:  # TC-06
    work_dir = tmp_path / "sample"
    shutil.copytree(
        SAMPLE_DIR,
        work_dir,
        ignore=shutil.ignore_patterns("tests", "__pycache__", ".pytest_cache"),
    )
    sample_py = work_dir / "legacy_demo.py"
    original = "import google.generativeai as genai\n"
    sample_py.write_text(original, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(work_dir / "diagnose.py"), "-p", str(work_dir)],
        cwd=str(work_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0
    assert sample_py.read_text(encoding="utf-8") == original


def test_tc_nfr_02_noninteractive_pipe_no_hang(tmp_path: Path) -> None:  # TC-07
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert proc.returncode == 0


def test_tc_nfr_03_pseudonymization_bare_urls_zero_pii(tmp_path: Path) -> None:  # TC-08
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert not re.search(r"AIza[0-9A-Za-z_-]{20,}", report)
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", report)


def test_tc_nfr_04_default_model_and_global_region(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "gemini-4-hydrogen" in combined
    assert "global" in combined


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
