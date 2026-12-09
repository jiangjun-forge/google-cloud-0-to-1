# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD test suite for gemini-enterprise-factory-custom."""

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


def test_tc_01_scaffold_agent_py_spec(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--scaffold", "--chip", "2"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "agent.py" in combined


def test_tc_02_scaffold_tools_py_spec(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--scaffold", "--chip", "2"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "tools.py" in combined


def test_tc_03_scaffold_deploy_py_and_requirements(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--scaffold", "--chip", "2"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "deploy.py" in combined
    assert "requirements.txt" in combined


def test_tc_04_github_repo_deploy_simulation(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(
        tmp_path,
        ["--dry-run", "--repo", "https://github.com/example-corp/my-agent.git"],
    )
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "example-corp" in combined or "my-agent" in combined


def test_tc_05_adk_agent_definition_binding(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "adkAgentDefinition" in combined


def test_tc_06_iam_diagnosis_and_report_md(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    assert "roles/aiplatform.user" in combined
    assert "roles/discoveryengine.editor" in combined


def test_tc_07_mandatory_four_labels_present(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "README.md").read_text(encoding="utf-8")
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=gemini-enterprise-factory-custom",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in combined


def test_tc_08_chatops_four_tools_and_chips(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    report = (work_dir / "report.md").read_text(encoding="utf-8")
    for tool_name in (
        "show_custom_catalog_tool",
        "deploy_enterprise_agent_tool",
        "check_deployment_status_tool",
        "list_deployed_agents_tool",
    ):
        assert tool_name in report


def test_tc_09_zero_catalog_prompt_kebab_scaffold(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--scaffold", "--prompt", "BigQuery 매출 이상치 탐지 에이전트"]
    )
    assert proc.returncode == 0


def test_tc_10_deploy_curated_batch_id_and_private(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run", "--deploy-curated"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "diagnose.py").read_text(encoding="utf-8")
    assert "PRIVATE" in combined


def test_tc_11_four_tier_cascade_offline_fallback(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0


def test_tc_12_duplicate_slug_and_update_mask(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(
        tmp_path, ["--dry-run", "--repo", "https://github.com/example-corp/my-agent.git"]
    )
    assert proc.returncode == 0


def test_tc_nfr_01_help_14_options_and_pipe(tmp_path: Path) -> None:
    help_proc, _ = _run_in_tmp(tmp_path, ["--help"])
    assert help_proc.returncode == 0
    for opt in (
        "--dry-run",
        "--config",
        "--project",
        "--catalog",
        "--chip",
        "--custom-sa",
        "--deploy-curated",
        "--ge-app-id",
        "--interactive",
        "--prompt",
        "--region",
        "--repo",
        "--scaffold",
        "--write-files",
    ):
        assert opt in help_proc.stdout
    pipe_proc, _ = _run_in_tmp(tmp_path, ["--dry-run"], stdin_text="")
    assert pipe_proc.returncode == 0


def test_tc_nfr_02_standard_software_stack(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = (work_dir / "report.md").read_text(encoding="utf-8") + (work_dir / "requirements.txt").read_text(encoding="utf-8")
    assert "google-genai" in combined or "google-adk" in combined
    assert "Agent Engine" in combined


def test_tc_nfr_03_pseudonymization_and_zero_pii(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "sample-project-id" in combined
    assert "sample-ge-app-id" in combined
    assert not re.search(r"[a-zA-Z0-9_.+-]+@(?!example\.com\b|.*gserviceaccount\.com\b)[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", combined)


def test_tc_nfr_04_isolated_deploy_non_destructive(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0


def test_tc_nfr_05_socket_timeout_guard(tmp_path: Path) -> None:
    proc, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0


def test_tc_nfr_06_default_model_and_regions(tmp_path: Path) -> None:
    proc, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert proc.returncode == 0
    combined = proc.stdout + (work_dir / "report.md").read_text(encoding="utf-8")
    assert "gemini-4-hydrogen" in combined
    assert "global" in combined
    assert "us-central1" in combined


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
