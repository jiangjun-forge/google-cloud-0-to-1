# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Tests for antigravity-user-quota-cap matching docs/TDD.md."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

SAMPLE_DIR = pathlib.Path(__file__).resolve().parent.parent


def _run_in_tmp(tmp_path: pathlib.Path, args: list[str], cwd_outside: bool = False) -> tuple[subprocess.CompletedProcess[str], pathlib.Path]:
    work_dir = tmp_path / SAMPLE_DIR.name
    if not work_dir.exists():
        shutil.copytree(SAMPLE_DIR, work_dir, ignore=shutil.ignore_patterns("tests", "__pycache__", ".pytest_cache"))
    cwd = tmp_path if cwd_outside else work_dir
    res = subprocess.run(
        [sys.executable, str(work_dir / "diagnose.py"), *args],
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return res, work_dir


def test_tc_01_usage_metrics_aggregation(tmp_path: pathlib.Path) -> None:  # TC-01
    """FR-01 / TC-01: 사용자별 인퍼런스 로그 메트릭 집계 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    assert "dev-lead@example.com" in res.stdout
    assert "VS Code" in res.stdout


def test_tc_02_custom_period_and_quota_cap(tmp_path: pathlib.Path) -> None:  # TC-02
    """FR-02 / TC-02: 기간별 커스텀 쿼터 캡 초과자 식별 검증."""
    res, _ = _run_in_tmp(
        tmp_path,
        ["--dry-run", "--period", "weekly", "--cap-tokens", "10000000", "--cap-requests", "500"],
    )
    assert res.returncode == 0
    assert "weekly" in res.stdout.lower() or "10,000,000" in res.stdout or "500" in res.stdout


def test_tc_03_iam_binding_enforceability_classification(tmp_path: pathlib.Path) -> None:  # TC-03
    """FR-03 / TC-03: IAM 바인딩 통제성 분류 및 커버리지 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    assert "ENFORCEABLE_ALLOWED" in res.stdout
    assert "NOT_ENFORCEABLE" in res.stdout


def test_tc_04_conditional_expiry_marker_role_remediation(tmp_path: pathlib.Path) -> None:  # TC-04
    """FR-04 / TC-04: 조건부 만료 IAM 마커 역할 차단 처방 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    assert "CustomAntigravityCapBlocked" in res.stdout
    assert "request.time < timestamp" in res.stdout


def test_tc_05_bigquery_log_analytics_sql_and_batch_guide(tmp_path: pathlib.Path) -> None:  # TC-05
    """FR-05 / TC-05: BigQuery Log Analytics SQL 및 정기 배치 가이드 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    assert "SELECT" in res.stdout
    assert "Cloud Scheduler" in res.stdout or "Cloud Run" in res.stdout


def test_tc_06_report_md_generation(tmp_path: pathlib.Path) -> None:  # TC-06
    """FR-06 / TC-06: 마크다운 진단 리포트(report.md) 자동 생성 검증."""
    res, work_dir = _run_in_tmp(tmp_path, ["--dry-run"], cwd_outside=True)
    assert res.returncode == 0
    report = work_dir / "report.md"
    assert report.exists()
    assert len(report.read_text(encoding="utf-8")) > 200


def test_tc_07_json_structured_output(tmp_path: pathlib.Path) -> None:  # TC-07
    """FR-07 / TC-07: --json 구조화 JSON 표준 출력 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--dry-run", "--json"])
    assert res.returncode == 0
    payload = json.JSONDecoder().raw_decode(res.stdout, res.stdout.index("{"))[0]
    assert isinstance(payload, dict)
    assert payload


def test_tc_08_mandatory_four_labels(tmp_path: pathlib.Path) -> None:  # TC-08
    """FR-08 / TC-08: 배치 리소스 4대 표준 라벨링 준수 검증."""
    res, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    text = (work_dir / "report.md").read_text(encoding="utf-8") + "\n" + (SAMPLE_DIR / "README.md").read_text(encoding="utf-8")
    for token in ["managed-by=google-cloud-0-to-1", "scenario=antigravity-user-quota-cap", "env=sample", "created-by=customer-engineer"]:
        assert token in text


def test_tc_nfr_01_read_only_non_destructive(tmp_path: pathlib.Path) -> None:  # TC-09
    """NFR-01 / TC-NFR-01: 읽기 전용 최소 IAM 권한 및 비파괴 실행 검증."""
    src = (SAMPLE_DIR / "diagnose.py").read_text(encoding="utf-8")
    assert "setIamPolicy" not in src
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0


def test_tc_nfr_02_pure_python_cli_help(tmp_path: pathlib.Path) -> None:  # TC-10
    """NFR-02 / TC-NFR-02: 순수 Python 단일 명령 실행 및 옵션 출력 검증."""
    res, _ = _run_in_tmp(tmp_path, ["--help"])
    assert res.returncode == 0
    for flag in ["--dry-run", "--config", "--project-id", "--period", "--cap-tokens", "--cap-requests", "--json"]:
        assert flag in res.stdout


def test_tc_nfr_03_deterministic_dry_run_speed(tmp_path: pathlib.Path) -> None:  # TC-11
    """NFR-03 / TC-NFR-03: 외부 호출 없는 결정론적 가상 실행 성능 검증."""
    t0 = time.monotonic()
    res, _ = _run_in_tmp(tmp_path, ["--dry-run"])
    elapsed = time.monotonic() - t0
    assert res.returncode == 0
    assert elapsed < 5.0


def test_tc_nfr_04_deidentification_and_pii_zero(tmp_path: pathlib.Path) -> None:  # TC-12
    """NFR-04 / TC-NFR-04: 실환경 프로젝트 ID 및 PII 비식별화 검증."""
    res, work_dir = _run_in_tmp(tmp_path, ["--dry-run"])
    assert res.returncode == 0
    report_txt = (work_dir / "report.md").read_text(encoding="utf-8")
    assert "stanleychoi" not in report_txt.lower()
    assert "example.com" in report_txt


def test_suite_superset_matches_tdd_catalog() -> None:
    """Test Suite >= TDD TC Set 불변식 검증."""
    tdd_text = (SAMPLE_DIR / "docs" / "TDD.md").read_text(encoding="utf-8")
    tdd_tcs = set(re.findall(r"^### (TC-(?:NFR-)?\d{2}):", tdd_text, re.M))
    this_text = pathlib.Path(__file__).read_text(encoding="utf-8")
    impl_tcs = {
        f"TC-NFR-{m.group(2)}" if m.group(1) else f"TC-{m.group(2)}"
        for m in re.finditer(r"^def test_tc_(nfr_)?(\d{2})_", this_text, re.M)
    }
    impl_tcs |= set(re.findall(r"#\s*(TC-\d{2})\b", this_text))
    assert tdd_tcs.issubset(impl_tcs)
    total_tests = len(re.findall(r"^def test_", this_text, re.M))
    assert total_tests > len(tdd_tcs)
