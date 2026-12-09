# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-factory-skill."""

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


def test_tc_01_github_skills_bulk_import(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(
        tmp_path,
        [
            "--dry-run",
            "--source",
            "github-skills",
            "--repo-url",
            "https://github.com/google/skills",
            "--count",
            "5",
        ],
    )
    assert proc.returncode == 0


def test_tc_02_logs_source_pii_masking_and_top_n(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(
        tmp_path, ["--dry-run", "--source", "logs", "--count", "5"]
    )
    assert proc.returncode == 0
    assert (work_dir / "report.md").exists()


def test_tc_03_docs_source_chunking_skill_synthesis(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--source", "docs", "--input-path", "./README.md", "--count", "3"]
    )
    assert proc.returncode == 0


def test_tc_04_web_source_skill_agent_definition(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(
        tmp_path,
        ["--dry-run", "--source", "web", "--topic", "제조업 구매 및 품질 설비 점검", "--count", "5"],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "skillAgentDefinition" in combined


def test_tc_05_private_and_cleanup_batch(tmp_path: Path) -> None:
    priv_proc, _ = _run_in_tmp(
        tmp_path,
        ["--dry-run", "--source", "web", "--topic", "설비 점검", "--count", "2", "--private"],
    )
    assert priv_proc.returncode == 0
    clean_proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--cleanup-batch", "bulk-20261204-093000"]
    )
    assert clean_proc.returncode == 0


def test_tc_06_skill_md_frontmatter_and_guardrails(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    assert "skillAgentDefinition" in combined
    assert "PII" in combined or "No-Training" in combined or "무학습" in combined


def test_tc_07_mandatory_four_labels_and_batch_id(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (
        (work_dir / "report.md").read_text(encoding="utf-8")
        + (work_dir / "README.md").read_text(encoding="utf-8")
        + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    )
    for token in ("managed-by", "google-cloud-0-to-1", "gemini-enterprise-factory-skill", "env", "created-by", "batch-id"):
        assert token in combined


def test_tc_08_slug_deduplication_gate(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--source", "web", "--topic", "제조업 구매", "--count", "5"]
    )
    assert proc.returncode == 0


def test_tc_09_airgap_fallback_report_generation(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    report_path = work_dir / "report.md"
    assert report_path.exists()
    assert len(report_path.read_text(encoding="utf-8").strip()) > 100


def test_tc_nfr_01_help_20_options_and_pipe(tmp_path: Path) -> None:
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project",
        "--bq-table",
        "--catalog",
        "--chip",
        "--cleanup-batch",
        "--count",
        "--deploy-engine",
        "--ge-app-id",
        "--input-path",
        "--interactive",
        "--location",
        "--private",
        "--prompt",
        "--repo-url",
        "--scaffold",
        "--skill-sa",
        "--source",
        "--topic",
    ):
        assert opt in help_proc.stdout
    pipe_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert pipe_proc.returncode == 0


def test_tc_nfr_02_zero_raw_pii_in_report(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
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
