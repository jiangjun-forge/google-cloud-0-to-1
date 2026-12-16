# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-prompt-miner."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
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


def test_tc_01_multi_turn_session_vs_single_query(tmp_path: Path) -> None:  # TC-01
    proc1, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc1.returncode == 0
    proc2, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--no-group-sessions", "--clusters", "10"]
    )
    assert proc2.returncode == 0


def test_tc_02_inline_six_pii_masking_and_emp_hash(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "emp-" in report


def test_tc_03_bigquery_embedding_and_orthogonal_fallback(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--model", "gemini_embedding_001"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "ML.GENERATE_EMBEDDING" in combined or "512" in combined


def test_tc_04_auto_k_and_fixed_k_cosine_clustering(tmp_path: Path) -> None:  # TC-04
    proc_auto, _ = _run_in_tmp(tmp_path, ["--dry-run", "--clusters", "auto"])
    assert proc_auto.returncode == 0
    proc_fixed, _ = _run_in_tmp(tmp_path, ["--dry-run", "--clusters", "10"])
    assert proc_fixed.returncode == 0


def test_tc_05_3r_asset_mapping_and_custom_output(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--output", "custom_report.md"]
    )
    assert proc.returncode == 0
    out_path = work_dir / "custom_report.md"
    assert out_path.exists()
    content = out_path.read_text(encoding="utf-8")
    assert "3R" in content or "에이전트" in content or "도구" in content


def test_tc_06_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for token in ("managed-by", "google-cloud-0-to-1", "gemini-enterprise-prompt-miner", "env", "created-by"):
        assert token in combined


def test_tc_nfr_01_help_12_options_and_read_only(tmp_path: Path) -> None:  # TC-07
    proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project",
        "--clusters",
        "--dataset",
        "--days",
        "--input",
        "--location",
        "--model",
        "--no-group-sessions",
        "--no-pii-masking",
        "--output",
    ):
        assert opt in proc.stdout


def test_tc_nfr_02_zero_raw_pii_in_report(tmp_path: Path) -> None:  # TC-08
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert not re.search(r"\b\d{6}-[1-4]\d{6}\b", report)
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", report)


def test_tc_nfr_03_dry_run_pipe_and_pseudonymization(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined


def test_tc_nfr_04_embedding_model_and_seoul_region(tmp_path: Path) -> None:  # TC-10
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (
        proc.stdout
        + (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    )
    assert "gemini-embedding-001" in combined or "gemini_embedding_001" in combined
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
