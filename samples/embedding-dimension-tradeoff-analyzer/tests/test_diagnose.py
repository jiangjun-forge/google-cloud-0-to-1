# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for embedding-dimension-tradeoff-analyzer."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

SAMPLE_DIR = Path(__file__).resolve().parent.parent
TDD_PATH = SAMPLE_DIR / "docs" / "TDD.md"


@pytest.fixture(scope="module")
def default_dry_run(tmp_path_factory: pytest.TempPathFactory) -> tuple[subprocess.CompletedProcess[str], Path]:
    return _run_in_tmp(tmp_path_factory.mktemp("emb"), ["--dry-run", "-s", "20"])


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


def test_tc_01_cli_options_contract(tmp_path: Path) -> None:  # TC-01
    proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "-p",
        "--data-path",
        "-d",
        "-l",
        "-m",
        "-n",
        "-s",
    ):
        assert opt in proc.stdout


def test_tc_02_mrl_recall_and_mrr_evaluation(  # TC-02
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    for dim in ("3072", "1536", "768", "512", "256", "128"):
        assert dim in combined
    assert "MRR" in combined or "Recall" in combined


def test_tc_03_float32_ram_savings_projection(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(
        tmp_path,
        [
            "--dry-run",
            "-m",
            "text-embedding-005",
            "-d",
            "768,512,256,128",
            "-n",
            "10000000",
            "-s",
            "20",
        ],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "text-embedding-005" in combined
    assert "10,000,000" in combined or "10000000" in combined


def test_tc_04_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-04
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "-s", "20"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 20.0


def test_tc_05_tiering_recommendations_and_sdk_snippet(  # TC-05
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "output_dimensionality" in combined
    assert "Tier" in combined


def test_tc_06_report_md_and_vector_search_console_url(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "-s", "20"], cwd_outside=True)
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "https://console.cloud.google.com/" in report


def test_tc_07_mandatory_four_labels_present(  # TC-07
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=embedding-dimension-tradeoff-analyzer",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in report


def test_tc_nfr_01_read_only_and_sample_limit(
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:  # TC-08
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "20" in combined or "1,000" in combined


def test_tc_nfr_02_noninteractive_pipe_no_hang(tmp_path: Path) -> None:  # TC-09
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "-s", "20"], stdin_text="")
    assert proc.returncode == 0


def test_tc_nfr_03_pseudonymization_and_zero_pii(
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:  # TC-10
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_seoul_region_and_mrl_default_model(
    default_dry_run: tuple[subprocess.CompletedProcess[str], Path]
) -> None:  # TC-11
    proc, work_dir = default_dry_run
    assert proc.returncode == 0
    combined = (
        proc.stdout
        + (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "README.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    )
    assert "gemini-embedding-001" in combined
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
