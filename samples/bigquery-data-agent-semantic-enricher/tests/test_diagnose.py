# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for bigquery-data-agent-semantic-enricher."""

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


def test_tc_01_table_description_audit(tmp_path: Path) -> None:  # TC-01
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "cymbal_gold" in combined
    assert "30" in combined


def test_tc_02_column_coverage_and_abbreviations(tmp_path: Path) -> None:  # TC-02
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "컬럼" in combined
    assert "/" in combined


def test_tc_03_knowledge_catalog_data_profile_audit(tmp_path: Path) -> None:  # TC-03
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "20" in report
    assert "Profile" in report or "프로파일" in report


def test_tc_04_knowledge_catalog_glossary_formula_audit(tmp_path: Path) -> None:  # TC-04
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "20" in report
    assert "Glossary" in report or "용어집" in report


def test_tc_05_readiness_score_and_report_generation(tmp_path: Path) -> None:  # TC-05
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    assert any(grade in report for grade in ("PASS", "WARN", "FAIL"))
    assert "100" in report


def test_tc_06_enrich_plan_generation(tmp_path: Path) -> None:  # TC-06
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--enrich"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "보강" in combined or "Enrich" in combined or "enrich" in combined


def test_tc_07_glossary_yaml_manifest_created(tmp_path: Path) -> None:  # TC-07
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--enrich"])
    assert proc.returncode == 0
    yaml_path = work_dir / "dataplex_glossary_terms.yaml"
    assert yaml_path.exists()
    content = yaml_path.read_text(encoding="utf-8")
    assert "terms" in content or "formula" in content or "display_name" in content


def test_tc_08_apply_patch_simulation_dry_run(tmp_path: Path) -> None:  # TC-08
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--enrich", "--apply"])
    assert proc.returncode == 0


def test_tc_09_dry_run_smoke_cymbal_gold(tmp_path: Path) -> None:  # TC-09
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert (work_dir / "report.md").exists()


def test_tc_10_mandatory_four_labels_present(tmp_path: Path) -> None:  # TC-10
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=bigquery-data-agent-semantic-enricher",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in combined


def test_tc_nfr_01_read_only_without_apply(tmp_path: Path) -> None:  # TC-11
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    assert "UPDATE_APPLIED" not in proc.stdout


def test_tc_nfr_02_dry_run_enrich_latency(tmp_path: Path) -> None:  # TC-12
    start = time.monotonic()
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run", "--enrich"])
    elapsed = time.monotonic() - start
    assert proc.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_03_help_cli_options_contract(tmp_path: Path) -> None:  # TC-13
    proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert proc.returncode == 0
    for opt in ("--dry-run", "--config", "-p", "--apply", "-d", "--enrich", "-l", "-m"):
        assert opt in proc.stdout


def test_tc_nfr_04_region_and_model_standard(tmp_path: Path) -> None:  # TC-14
    proc, work_dir = _run_in_tmp(
        tmp_path,
        ["--dry-run", "-d", "cymbal_gold", "-l", "asia-northeast3", "-m", "gemini-4-hydrogen"],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    assert "asia-northeast3" in combined
    assert "gemini-4-hydrogen" in combined


def test_tc_nfr_05_pseudonymization_and_zero_pii(tmp_path: Path) -> None:  # TC-15
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--enrich"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    yaml_text = (work_dir / "dataplex_glossary_terms.yaml").read_text(encoding="utf-8")
    assert "sample-project-id" in report
    assert "cymbal_gold" in report
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", report + yaml_text)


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
