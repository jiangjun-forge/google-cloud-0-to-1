# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for app-lifecycle-manager."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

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


def _load_diagnose_module():
    spec = importlib.util.spec_from_file_location(
        "app_lifecycle_diagnose", SAMPLE_DIR / "diagnose.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_tc_01_semantic_duplicate_gate(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--check-duplicate", "사내 휴가 규정 Q&A 챗봇"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "REHYDRATE" in combined or "REUSE" in combined or "중복" in combined


def test_tc_02_catalog_aspect_and_ttl_metadata(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "Aspect" in report
    assert "TTL" in report


def test_tc_03_cohort_classification_decisions(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for decision in ("CRYO_DISPOSAL", "PRODUCTION_GRADUATION", "ALREADY_ARCHIVED", "KEEP_ACTIVE"):
        assert decision in report


def test_tc_04_bigquery_graph_lineage_gql(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "리니지" in report
    src = (work_dir / "diagnose.py").read_text(encoding="utf-8")
    assert "CREATE OR REPLACE PROPERTY GRAPH" in src


def test_tc_05_upstream_caller_drain_and_sever(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for token in ("A2A", "--to-zero"):
        assert token in report


def test_tc_06_iam_revoke_commands(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "remove-iam-policy-binding" in report


def test_tc_07_secret_redaction_and_cryo_bucket(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "onetime-archive" in report
    mod = _load_diagnose_module()
    assert mod.CryoArchiver.sanitize_env_vars({"GEMINI_API_KEY": "raw-secret"}) == {
        "GEMINI_API_KEY": "<REDACTED_SECRET_MANAGER_REF>"
    }


def test_tc_08_rehydrate_script_generation(tmp_path: Path) -> None:  # TC-08
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "rehydrate.sh" in report


def test_tc_09_search_to_restore_cryo_lookup(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--restore-query", "법인세 판례 검색"]
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "CRYO_ARCHIVED" in combined
    assert "rehydrate.sh" in combined


def test_tc_10_production_graduation_pipeline(tmp_path: Path) -> None:  # TC-10
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "GRADUATED" in report


def test_tc_11_report_generated_from_outside_cwd(tmp_path: Path) -> None:  # TC-11
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report_path = work_dir / "report.md"
    assert report_path.exists()
    assert len(report_path.read_text(encoding="utf-8").strip()) > 100


def test_tc_12_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-12
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=app-lifecycle-manager",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in report


def test_tc_nfr_01_help_and_dry_run_performance(tmp_path: Path) -> None:  # TC-13
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for flag in ("--dry-run", "--config", "--project", "--check-duplicate", "--region", "--restore-query"):
        assert flag in help_proc.stdout
    start = time.monotonic()
    dry_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - start
    assert dry_proc.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_02_zero_plaintext_secrets_in_report(tmp_path: Path) -> None:  # TC-14
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert not re.search(r"AIza[0-9A-Za-z_-]{20,}", report)
    assert not re.search(r"sk-[0-9A-Za-z]{20,}", report)


def test_tc_nfr_03_cryo_archiver_blocks_unsafe_dispose() -> None:  # TC-15
    mod = _load_diagnose_module()
    archiver = mod.CryoArchiver(project_id="sample-project-id", region="asia-northeast3")
    with pytest.raises(ValueError):
        archiver.create_cryo_capsule(
            app=SimpleNamespace(app_id="unsafe-app"),
            lineage=SimpleNamespace(safe_to_dispose=False),
            catalog_aspect_payload={},
        )


def test_tc_nfr_04_seoul_region_placement(tmp_path: Path) -> None:  # TC-16
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--region", "asia-northeast3"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "asia-northeast3" in report


def test_tc_nfr_05_gemini_global_and_model_ids(tmp_path: Path) -> None:  # TC-17
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "gemini-embedding-001" in combined
    src = (work_dir / "diagnose.py").read_text(encoding="utf-8")
    assert "global" in src


def test_tc_nfr_06_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-18
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b|sample-project-id\.iam\.gserviceaccount\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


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
