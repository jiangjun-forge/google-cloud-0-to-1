# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for cloud-nat-port-exhaustion-guard."""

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


def test_tc_01_cli_options_and_router_nat_params(tmp_path: Path) -> None:  # TC-01
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in ("--dry-run", "--config", "-p", "-d", "--nat", "-r", "--router"):
        assert opt in help_proc.stdout
    proc, work_dir = _run_in_tmp(
        tmp_path,
        ["--dry-run", "--router", "cr-prod-seoul", "--nat", "nat-gw-prod", "-d", "14"],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "nat-gw-prod" in combined


def test_tc_02_dpa_and_drop_telemetry_severity(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "OUT_OF_RESOURCES" in combined
    assert "CRITICAL" in combined
    assert "1,420" in combined or "1420" in combined


def test_tc_03_dry_run_smoke_latency(tmp_path: Path) -> None:  # TC-03
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_04_dpa_min_ports_and_kernel_retries(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "--enable-dynamic-port-allocation" in combined
    assert "--min-ports-per-vm=256" in combined
    assert "tcp_syn_retries" in combined


def test_tc_05_report_md_and_console_url(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert len(report.strip()) > 100
    assert "https://console.cloud.google.com/" in (report + (work_dir / "README.md").read_text(encoding="utf-8"))


def test_tc_06_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=cloud-nat-port-exhaustion-guard",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in combined


def test_tc_nfr_01_read_only_no_mutation_executed(tmp_path: Path) -> None:  # TC-07
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert "DRY-RUN" in proc.stdout or "가상" in proc.stdout or "모의" in proc.stdout


def test_tc_nfr_02_noninteractive_pipe_no_hang(tmp_path: Path) -> None:  # TC-08
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert proc.returncode == 0


def test_tc_nfr_03_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_seoul_region_placement(tmp_path: Path) -> None:  # TC-10
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "-r", "asia-northeast3"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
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
