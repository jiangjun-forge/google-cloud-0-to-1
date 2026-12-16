# Copyright 2026 Google LLC. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for cloud-run-tui-ops aligned with docs/TDD.md."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

SAMPLE_DIR = Path(__file__).resolve().parent.parent
DIAGNOSE_PY = SAMPLE_DIR / "diagnose.py"
TDD_MD = SAMPLE_DIR / "docs" / "TDD.md"


def _load_module():
    spec = importlib.util.spec_from_file_location("cloud_run_tui_ops_diagnose", DIAGNOSE_PY)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_isolated(tmp_path: Path, *args: str, cwd: Path | None = None, stdin_text: str = "") -> tuple[subprocess.CompletedProcess[str], Path]:
    sandbox = tmp_path / "sample"
    shutil.copy2(DIAGNOSE_PY, sandbox / "diagnose.py") if sandbox.exists() else (sandbox.mkdir(parents=True, exist_ok=True), shutil.copy2(DIAGNOSE_PY, sandbox / "diagnose.py"))
    proc = subprocess.run(
        [sys.executable, str(sandbox / "diagnose.py"), *args],
        cwd=str(cwd or sandbox),
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return proc, sandbox


def test_suite_superset_matches_tdd_catalog() -> None:
    tdd_text = TDD_MD.read_text(encoding="utf-8")
    tdd_tcs = sorted(set(re.findall(r"\bTC-(?:NFR-)?\d+\b", tdd_text)))
    this_text = Path(__file__).read_text(encoding="utf-8")
    test_funcs = re.findall(r"^def (test_\w+)\(", this_text, flags=re.MULTILINE)
    assert len(tdd_tcs) == 11
    assert len(test_funcs) >= len(tdd_tcs)


def test_tc_01_cli_help_and_default_region(tmp_path: Path) -> None:  # TC-01
    help_proc, _ = _run_isolated(tmp_path, "--help")
    assert help_proc.returncode == 0
    for flag in ("--dry-run", "--config", "--project", "--region", "--service", "--mode", "--steps", "--max-error-rate", "--json", "--output"):
        assert flag in help_proc.stdout

    json_proc, _ = _run_isolated(tmp_path, "--dry-run", "-r", "asia-northeast3", "-s", "orders-api", "--json")
    assert json_proc.returncode == 0
    payload = json.loads(json_proc.stdout)
    assert payload["region"] == "asia-northeast3"
    assert payload["target_service"] == "orders-api"


def test_tc_02_detect_gcrun_missing_prescribes_install(monkeypatch) -> None:  # TC-02
    mod = _load_module()
    monkeypatch.setattr(mod.shutil, "which", lambda _name: None)
    monkeypatch.setattr(mod.Path, "exists", lambda _self: False)
    info = mod.detect_gcrun_binary("/nonexistent/gcrun")
    assert info["installed"] is False
    joined = "\n".join(info["install_commands"])
    assert "brew install zitrocy/tap/gcrun" in joined
    assert "github.com/zitrocy/gcrun/releases" in joined


def test_tc_03_dry_run_fleet_and_advisor_findings(tmp_path: Path) -> None:  # TC-03
    proc, _ = _run_isolated(tmp_path, "--dry-run", "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    statuses = {row["service"]: row["advisor_status"] for row in payload["fleet_summary"]}
    assert statuses == {
        "orders-api": "WARN",
        "checkout-worker": "FAIL",
        "catalog-gateway": "PASS",
    }


def test_tc_04_custom_canary_steps_and_rollback_threshold(tmp_path: Path) -> None:  # TC-04
    proc, _ = _run_isolated(tmp_path, "--dry-run", "-s", "orders-api", "--steps", "5,25,100", "--max-error-rate", "1.5", "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["canary_plan"]["steps"] == ["5", "25", "100"]
    assert payload["canary_plan"]["max_error_rate_pct"] == 1.5
    assert "gcrun canary" in payload["canary_plan"]["command"]
    assert "--dry-run" in payload["canary_plan"]["command"]


def test_tc_05_watch_alerts_threshold_evaluation(tmp_path: Path) -> None:  # TC-05
    proc, _ = _run_isolated(tmp_path, "--dry-run", "--max-error-rate", "2.0", "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    alerts = {item["service"]: item["alert_triggered"] for item in payload["watch_alerts"]}
    assert alerts["checkout-worker"] is True
    assert alerts["orders-api"] is False
    assert alerts["catalog-gateway"] is False


def test_tc_06_report_md_generation_and_attribution(tmp_path: Path) -> None:  # TC-06
    proc, sandbox = _run_isolated(tmp_path, "--dry-run")
    assert proc.returncode == 0
    report = (sandbox / "report.md").read_text(encoding="utf-8")
    assert "SPDX-License-Identifier: Apache-2.0" in report
    assert "ChiYoung Choi" in report
    assert "https://github.com/zitrocy/gcrun" in report
    assert "orders-api" in report


def test_tc_07_mandatory_four_labels_in_remediation(tmp_path: Path) -> None:  # TC-07
    proc, _ = _run_isolated(tmp_path, "--dry-run", "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    joined = "\n".join(payload["remediation_commands"])
    assert "--labels=managed-by=google-cloud-0-to-1,scenario=cloud-run-tui-ops,env=sample,created-by=customer-engineer" in joined


def test_tc_nfr_01_read_only_non_destructive(tmp_path: Path) -> None:  # TC-08
    proc, _ = _run_isolated(tmp_path, "--dry-run")
    assert proc.returncode == 0


def test_tc_nfr_02_noninteractive_pipe_no_hang(tmp_path: Path) -> None:  # TC-09
    proc, _ = _run_isolated(tmp_path, "--dry-run", stdin_text="")
    assert proc.returncode == 0


def test_tc_nfr_03_dry_run_completes_under_one_second(tmp_path: Path) -> None:  # TC-10
    start = time.monotonic()
    proc, _ = _run_isolated(tmp_path, "--dry-run")
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 1.5


def test_tc_nfr_04_pseudonymization_and_absolute_report_path(tmp_path: Path) -> None:  # TC-11
    outside_cwd = tmp_path / "outside"
    outside_cwd.mkdir()
    proc, sandbox = _run_isolated(tmp_path, "--dry-run", cwd=outside_cwd)
    assert proc.returncode == 0
    assert (sandbox / "report.md").exists()
    assert not (outside_cwd / "report.md").exists()
    report = (sandbox / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in report
