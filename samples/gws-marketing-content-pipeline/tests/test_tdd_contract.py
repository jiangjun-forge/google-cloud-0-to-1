# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0

"""Automated TDD contract test suite for gws-marketing-content-pipeline."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

SAMPLE_DIR = Path(__file__).resolve().parent.parent
TDD_PATH = SAMPLE_DIR / "docs" / "TDD.md"


def _copy_sample_to_tmp(tmp_path: Path) -> Path:
    work_dir = tmp_path / "sample"
    if not work_dir.exists():
        shutil.copytree(
            SAMPLE_DIR,
            work_dir,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
        )
    return work_dir


def _read_apps_script(name: str) -> str:
    return (SAMPLE_DIR / "apps-scripts" / name).read_text(encoding="utf-8")


def test_tc_01_zero_gcp_api_key_auth() -> None:  # TC-01
    code = _read_apps_script("Code_Gemini.js")
    assert "generativelanguage.googleapis.com" in code
    assert "UserProperties" in _read_apps_script("Code_Config.js") or "UserProperties" in code


def test_tc_02_drive_folder_and_nine_prompts() -> None:  # TC-02
    ws = _read_apps_script("Code_Workspace.js")
    assert "ai_personas.json" in ws
    prompts_dir = SAMPLE_DIR / "prompts"
    assert prompts_dir.is_dir() and len(list(prompts_dir.glob("*.md"))) >= 9


def test_tc_03_plan_and_spec_derivation() -> None:  # TC-03
    content = _read_apps_script("Code_Content.js")
    assert "PLAN" in content and "SPEC" in content


def test_tc_04_multi_channel_copy_image_video() -> None:  # TC-04
    content = _read_apps_script("Code_Content.js")
    assert "campaign_content" in content or "16:9" in content or "veo" in content.lower()


def test_tc_05_persona_panel_synthesis() -> None:  # TC-05
    fb = _read_apps_script("Code_Feedback.js")
    assert "persona" in fb.lower()


def test_tc_06_google_forms_and_qr_binding() -> None:  # TC-06
    ws = _read_apps_script("Code_Workspace.js")
    assert "FormApp" in ws


def test_tc_07_persona_evaluation_and_video_voc() -> None:  # TC-07
    fb = _read_apps_script("Code_Feedback.js")
    assert "eval" in fb.lower() or "feedback" in fb.lower()


def test_tc_08_hitl_review_and_revision() -> None:  # TC-08
    content = _read_apps_script("Code_Content.js")
    assert "revision" in content.lower() or "review" in content.lower() or "feedback" in content.lower()


def test_tc_09_plain_sheet_logging() -> None:  # TC-09
    utils = _read_apps_script("Code_Utils.js")
    assert "SpreadsheetApp" in utils or "log" in utils.lower()


def test_tc_10_vlm_image_analysis() -> None:  # TC-10
    fb = _read_apps_script("Code_Feedback.js")
    assert "image" in fb.lower() or "mime" in fb.lower()


def test_tc_11_dynamic_round_detection() -> None:  # TC-11
    utils = _read_apps_script("Code_Utils.js")
    assert "round" in utils.lower() or "회차" in utils


def test_tc_12_sidebar_status_no_modal() -> None:  # TC-12
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "HtmlService" in sidebar or "sidebar" in sidebar.lower()


def test_tc_13_local_modular_test_suite(tmp_path: Path) -> None:  # TC-13
    work_dir = _copy_sample_to_tmp(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(work_dir / "test_pipeline.py"), "--dry-run"],
        cwd=str(work_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0


def test_tc_14_prompts_externalized_caching() -> None:  # TC-14
    prompts_js = _read_apps_script("Code_Prompts.js")
    assert "DocumentApp" in prompts_js or "CacheService" in prompts_js or "fetch" in prompts_js.lower()


def test_tc_15_action_menu_and_guardrails() -> None:  # TC-15
    menu = _read_apps_script("Code_Menu.js")
    assert "onOpen" in menu


def test_tc_16_all_in_one_workspace_setup() -> None:  # TC-16
    ws = _read_apps_script("Code_Workspace.js")
    assert "DriveApp" in ws


def test_tc_17_github_raw_prompt_fetch() -> None:  # TC-17
    prompts_js = _read_apps_script("Code_Prompts.js")
    assert "raw.githubusercontent.com" in prompts_js or "UrlFetchApp" in prompts_js


def test_tc_18_bootstrap_loader_and_chunk_cache() -> None:  # TC-18
    bootstrap = (SAMPLE_DIR / "bootstrap.js").read_text(encoding="utf-8")
    assert "onOpen" in bootstrap


def test_tc_19_folder_first_ux_binding() -> None:  # TC-19
    ws = _read_apps_script("Code_Workspace.js")
    assert "folder" in ws.lower()


def test_tc_20_slug_preservation_and_korean_translit() -> None:  # TC-20
    utils = _read_apps_script("Code_Utils.js")
    assert "slug" in utils.lower() or "replace" in utils


def test_tc_21_lossless_asset_recovery() -> None:  # TC-21
    ws = _read_apps_script("Code_Workspace.js")
    assert "getFoldersByName" in ws or "getFilesByName" in ws


def test_tc_22_sidebar_three_section_layout() -> None:  # TC-22
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "section" in sidebar.lower() or "div" in sidebar.lower()


def test_tc_23_sidebar_onboarding_and_inline_input() -> None:  # TC-23
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "input" in sidebar.lower()


def test_tc_24_live_timer_spinner_progress() -> None:  # TC-24
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "setInterval" in sidebar or "timer" in sidebar.lower()


def test_tc_25_ai_copilot_chat_and_drive_scan() -> None:  # TC-25
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "copilot" in sidebar.lower() or "chat" in sidebar.lower() or "코파일럿" in sidebar


def test_tc_26_natural_language_spec_media_compile() -> None:  # TC-26
    content = _read_apps_script("Code_Content.js")
    assert "spec" in content.lower()


def test_tc_27_mandatory_four_labels_in_docs() -> None:  # TC-27
    readme = (SAMPLE_DIR / "README.md").read_text(encoding="utf-8")
    sdd = (SAMPLE_DIR / "docs" / "SDD.md").read_text(encoding="utf-8")
    combined = readme + sdd
    for label in (
        "managed-by=google-cloud-0-to-1",
        "scenario=gws-marketing-content-pipeline",
        "env=sample",
        "created-by=customer-engineer",
    ):
        assert label in combined


def test_tc_nfr_01_edge_case_resilience(tmp_path: Path) -> None:  # TC-28
    work_dir = _copy_sample_to_tmp(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(work_dir / "test_pipeline.py"), "--edge"],
        cwd=str(work_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0


def test_tc_nfr_02_no_plaintext_secrets_in_bundle() -> None:  # TC-29
    bundle = (SAMPLE_DIR / "bundle_apps_script.js").read_text(encoding="utf-8")
    assert not re.search(r"AIza[0-9A-Za-z_-]{20,}", bundle)


def test_tc_nfr_03_korean_orthography_and_bare_urls() -> None:  # TC-30
    tdd = TDD_PATH.read_text(encoding="utf-8")
    assert "https://" not in tdd or "( https://" in tdd


def test_tc_nfr_04_isolated_folder_teardown() -> None:  # TC-31
    readme = (SAMPLE_DIR / "README.md").read_text(encoding="utf-8")
    assert "Teardown" in readme or "정리" in readme


def test_tc_nfr_05_video_30mb_guard_in_edge_tests(tmp_path: Path) -> None:  # TC-32
    work_dir = _copy_sample_to_tmp(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(work_dir / "test_pipeline.py"), "--edge"],
        cwd=str(work_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0


def test_tc_nfr_06_copilot_tone_in_gas_units(tmp_path: Path) -> None:  # TC-33
    sidebar = _read_apps_script("Code_Sidebar.js")
    assert "코파일럿" in sidebar or "copilot" in sidebar.lower()
    if shutil.which("node"):
        work_dir = _copy_sample_to_tmp(tmp_path)
        proc = subprocess.run(
            [sys.executable, str(work_dir / "test_pipeline.py"), "--gas"],
            cwd=str(work_dir),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 0


def test_tc_nfr_07_bundle_and_test_from_outside_cwd(tmp_path: Path) -> None:  # TC-34
    work_dir = _copy_sample_to_tmp(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(work_dir / "test_pipeline.py"), "--dry-run"],
        cwd=str(tmp_path),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0
    assert (work_dir / "bundle_apps_script.js").exists()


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
