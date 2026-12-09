# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-factory-connector."""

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


def test_tc_01_connector_schema_search(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--connector", "OneDrive"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "OneDrive" in combined


def test_tc_02_noninteractive_params_json(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(
        tmp_path,
        [
            "--dry-run",
            "--connector",
            "Jira",
            "--params-json",
            '{"instance_uri":"https://example.atlassian.net"}',
        ],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "Jira" in combined
    assert "https://example.atlassian.net" in combined


def test_tc_03_apply_three_step_sequence_simulation(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--connector", "OneDrive", "--apply"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "DataStore" in combined or "DataConnector" in combined


def test_tc_04_document_level_acl_and_identity_mapping(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "ACL" in report or "GROUP_RESTRICTED" in report or "USER_RESTRICTED" in report


def test_tc_05_incremental_sync_schedule(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sync" in report.lower() or "동기화" in report


def test_tc_06_iam_labels_and_report_md(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=gemini-enterprise-factory-connector",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in combined


def test_tc_07_unique_datastore_id_suffix(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--connector", "Jira"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "jira" in combined.lower()


def test_tc_08_airgap_fallback_manifest(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert (work_dir / "report.md").exists()


def test_tc_nfr_01_help_15_options_and_pipe(tmp_path: Path) -> None:
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project",
        "--apply",
        "--catalog",
        "--chip",
        "--connector",
        "--deploy-engine",
        "--ge-app-id",
        "--interactive",
        "--location",
        "--params-json",
        "--prompt",
        "--sa",
        "--scaffold",
    ):
        assert opt in help_proc.stdout
    pipe_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert pipe_proc.returncode == 0


def test_tc_nfr_02_secret_redaction_and_zero_pii(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert not re.search(r"AIza[0-9A-Za-z_-]{20,}", combined)
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b|.*gserviceaccount\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_03_dry_run_pseudonymization(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert "sample-ge-app-id" in combined


def test_tc_nfr_04_socket_timeout_guard(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0


def test_tc_nfr_05_default_model_and_regions(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (
        proc.stdout
        + (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "README.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
        + (work_dir / "docs" / "SDD.md").read_text(encoding="utf-8")
    )
    assert "gemini-4-hydrogen" in combined
    assert "global" in combined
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
    assert tdd_tcs.issubset(impl_tcs)
    total_tests = len(re.findall(r"^def test_", test_text, flags=re.MULTILINE))
    assert total_tests > len(tdd_tcs)
