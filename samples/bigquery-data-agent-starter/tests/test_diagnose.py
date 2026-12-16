# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for bigquery-data-agent-starter."""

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
    tmp_path: Path, args: list[str], cwd_outside: bool = False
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
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return proc, work_dir


def test_tc_01_project_and_number_override(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(
        tmp_path,
        ["--dry-run", "-p", "custom-workshop-id", "--project-number", "123456789012"],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "custom-workshop-id" in combined
    assert "123456789012" in combined


def test_tc_02_cymbal_gold_four_tables_ddl_dml(tmp_path: Path) -> None:  # TC-02
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--setup-demo"])
    assert proc.returncode == 0
    for table in (
        "pos_transactions_gold",
        "gold_inventory_reconciliation_ledger",
        "pos_anomaly_alerts",
        "historical_transactional_data",
    ):
        assert table in proc.stdout


def test_tc_03_semantic_gold_view_sql(tmp_path: Path) -> None:  # TC-03
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--setup-demo"])
    assert proc.returncode == 0
    assert "v_cymbal_retail_semantic" in proc.stdout
    assert "SAFE_DIVIDE" in proc.stdout


def test_tc_04_gda_data_agents_payload(tmp_path: Path) -> None:  # TC-04
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--deploy-agent"])
    assert proc.returncode == 0
    assert "geminidataanalytics.googleapis.com" in proc.stdout
    assert "dataAgents" in proc.stdout
    assert "publishedContext" in proc.stdout or "stagingContext" in proc.stdout


def test_tc_05_a2a_agent_card_generation(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--agent-card"])
    assert proc.returncode == 0
    card_path = work_dir / "a2a_agent_card.json"
    assert card_path.exists()
    card = json.loads(card_path.read_text(encoding="utf-8"))
    assert "starter_prompts" in json.dumps(card)


def test_tc_06_register_ge_app_a2a_definition(tmp_path: Path) -> None:  # TC-06
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--register-ge-app", "--ge-app-id", "sample-ge-app"]
    )
    assert proc.returncode == 0
    assert "a2aAgentDefinition" in proc.stdout
    assert "sample-ge-app" in proc.stdout


def test_tc_07_agent_config_manual_instructions(tmp_path: Path) -> None:  # TC-07
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--agent-config"])
    assert proc.returncode == 0
    assert "Verified Query" in proc.stdout
    assert "SELECT" in proc.stdout


def test_tc_08_all_three_stage_simulation(tmp_path: Path) -> None:  # TC-08
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--all", "--ge-app-id", "sample-ge-app"]
    )
    assert proc.returncode == 0
    assert "cymbal_gold" in proc.stdout


def test_tc_09_timeline_golden_prompts_and_report(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "45" in report
    assert "SELECT" in report


def test_tc_10_teardown_simulation(tmp_path: Path) -> None:  # TC-10
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--teardown"])
    assert proc.returncode == 0
    assert "cymbal_gold" in proc.stdout


def test_tc_11_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-11
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=bigquery-data-agent-starter",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in report


def test_tc_nfr_01_dry_run_latency(tmp_path: Path) -> None:  # TC-12
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_02_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-13
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--agent-card"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    card = (work_dir / "a2a_agent_card.json").read_text(encoding="utf-8")
    assert "sample-project-id" in report
    assert "cymbal_gold" in report
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", report + card)


def test_tc_nfr_03_help_cli_options_contract(tmp_path: Path) -> None:  # TC-14
    proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "-p",
        "--agent-card",
        "--agent-config",
        "--agent-name",
        "--all",
        "-d",
        "--deploy-agent",
        "--gda-location",
        "--ge-app-id",
        "-l",
        "--project-number",
        "--query",
        "--register-ge-app",
        "--setup-demo",
        "--teardown",
    ):
        assert opt in proc.stdout


def test_tc_nfr_04_seoul_bq_and_global_gda(tmp_path: Path) -> None:  # TC-15
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "-l", "asia-northeast3", "--gda-location", "global"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "asia-northeast3" in combined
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
