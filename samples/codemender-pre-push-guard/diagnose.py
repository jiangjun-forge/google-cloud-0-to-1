#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
# NOTICE: Reference/Sample implementation only. Not intended for production use.

"""CodeMender(cm) 기반 Git 푸시 사전 보안 검수 가드레일 진단 도구."""

import argparse
import datetime
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any, Dict, List

SCENARIO_SLUG = "codemender-pre-push-guard"
STANDARD_LABELS = (
    f"managed-by=google-cloud-0-to-1,scenario={SCENARIO_SLUG},"
    "env=sample,created-by=customer-engineer"
)
DEFAULT_MODEL = "gemini-4-hydrogen"
DEFAULT_LOCATION = "global"
DEFAULT_FAIL_ON = "CRITICAL,HIGH"


def load_dotenv_file(env_path: pathlib.Path) -> None:
    """로컬 .env 파일이 존재하면 환경 변수에 적재한다."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val and key not in os.environ:
            os.environ[key] = val


def parse_args() -> argparse.Namespace:
    """명령줄 인자를 파싱한다."""
    parser = argparse.ArgumentParser(
        description="CodeMender(cm) 기반 Git 푸시 사전 보안 검수 가드레일 진단 도구"
    )
    parser.add_argument(
        "-p",
        "--project",
        default=os.getenv("PROJECT_ID", ""),
        help="Google Cloud 프로젝트 ID (미지정 시 gcloud 활성 프로젝트 자동 감지)",
    )
    parser.add_argument(
        "--location",
        default=os.getenv("LOCATION", DEFAULT_LOCATION),
        help="CodeMender 호출 리전 (기본값: global)",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("CM_MODEL", DEFAULT_MODEL),
        help=f"CodeMender 스캔 모델 ID (기본값: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--fail-on",
        default=os.getenv("CM_FAIL_ON", DEFAULT_FAIL_ON),
        help="푸시 차단 심각도 임계치 (기본값: CRITICAL,HIGH)",
    )
    parser.add_argument(
        "--path",
        default=os.getenv("CM_TARGET_PATH", "."),
        help="검수 대상 경로 또는 파일 (기본값: .)",
    )
    parser.add_argument(
        "--install-hook",
        action="store_true",
        help="현재 Git 저장소의 .git/hooks/pre-push 훅 스크립트 설치",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="실제 API 호출 없이 내장 모의 데이터로 사전 검수 파이프라인 시뮬레이션 실행",
    )
    parser.add_argument(
        "--config",
        action="store_true",
        help="대화형 환경 설정 마법사 실행 및 .env 파일 저장",
    )
    return parser.parse_args()


def run_cmd(cmd: List[str], timeout: int = 15) -> Dict[str, Any]:
    """외부 CLI 명령을 안전하게 실행하고 결과를 반환한다."""
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "returncode": res.returncode,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
        }
    except Exception as exc:
        return {"returncode": 1, "stdout": "", "stderr": str(exc)}


def get_gcloud_config_value(key: str) -> str:
    """gcloud config get-value 결과를 반환한다."""
    res = run_cmd(["gcloud", "config", "get-value", key], timeout=10)
    val = res["stdout"]
    if res["returncode"] != 0 or not val or "(unset)" in val:
        return ""
    return val


def resolve_project_id(cli_project: str, dry_run: bool) -> str:
    """계층형 폴백으로 프로젝트 ID를 확정한다."""
    if dry_run:
        return "sample-project-id"
    return cli_project or get_gcloud_config_value("project") or "sample-project-id"


def run_config_mode(base_dir: pathlib.Path) -> None:
    """대화형 설정 마법사로 .env 파일을 생성한다."""
    print("=" * 72)
    print(f"[{SCENARIO_SLUG}] 대화형 환경 설정 마법사")
    print("=" * 72)
    default_proj = get_gcloud_config_value("project")
    proj_in = input(f"1. PROJECT_ID [{default_proj or '미지정'}]: ").strip() or default_proj
    model_in = input(f"2. CM_MODEL [{DEFAULT_MODEL}]: ").strip() or DEFAULT_MODEL
    fail_in = input(f"3. CM_FAIL_ON [{DEFAULT_FAIL_ON}]: ").strip() or DEFAULT_FAIL_ON

    env_lines = [
        f"PROJECT_ID={proj_in}",
        f"LOCATION={DEFAULT_LOCATION}",
        f"CM_MODEL={model_in}",
        f"CM_FAIL_ON={fail_in}",
        "CM_TARGET_PATH=.",
        "",
    ]
    env_path = base_dir / ".env"
    env_path.write_text("\n".join(env_lines), encoding="utf-8")
    print(f"\n[완료] 환경 설정이 저장되었다: {env_path.name}")


def build_pre_push_hook_script(model: str, fail_on: str) -> str:
    """Git pre-push 훅 스크립트 본문을 생성한다."""
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise ValueError(f"유효하지 않은 모델 ID 형식이다: {model}")
    if not re.fullmatch(r"(?:CRITICAL|HIGH|MEDIUM|LOW)(?:,(?:CRITICAL|HIGH|MEDIUM|LOW))*", fail_on):
        raise ValueError(f"유효하지 않은 심각도 임계치 형식이다: {fail_on}")
    return "\n".join([
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "",
        "echo '[CodeMender] 원격 푸시 사전 보안 검수를 실행합니다...'",
        f"cm find . --diff --quick -y --plain --fail-on={shlex.quote(fail_on)} --model={shlex.quote(model)}",
        "echo '[CodeMender] 사전 보안 검수 통과 - 푸시를 계속합니다.'",
        "",
    ])


def install_git_pre_push_hook(model: str, fail_on: str) -> str:
    """현재 Git 저장소에 pre-push 훅을 설치한다."""
    git_root_res = run_cmd(["git", "rev-parse", "--show-toplevel"], timeout=5)
    if git_root_res["returncode"] != 0 or not git_root_res["stdout"]:
        return "FAIL (현재 경로가 Git 저장소가 아니다)"
    hook_path = pathlib.Path(git_root_res["stdout"]) / ".git" / "hooks" / "pre-push"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_path.write_text(build_pre_push_hook_script(model, fail_on), encoding="utf-8")
    hook_path.chmod(0o755)
    return f"PASS ({hook_path})"


def run_diagnostics(args: argparse.Namespace, project_id: str) -> List[Dict[str, str]]:
    """CodeMender CLI, 인증, 엔드포인트 및 Git 훅 구성을 점검한다."""
    checks: List[Dict[str, str]] = []

    if args.dry_run:
        checks.append({
            "step": "1. CodeMender CLI 설치",
            "status": "PASS",
            "detail": "cm version 0.23.0 (모의 시뮬레이션)",
        })
        checks.append({
            "step": "2. cm health 인증 및 인가",
            "status": "PASS",
            "detail": f"Endpoint https://aiplatform.googleapis.com ({args.location}) | Project {project_id} -> HEALTHY",
        })
        checks.append({
            "step": "3. Git pre-push 훅 구성",
            "status": "PASS",
            "detail": f"cm find . --diff --quick -y --plain --fail-on={args.fail_on} --model={args.model} (차단 정책 활성)",
        })
        checks.append({
            "step": "4. 모의 취약점 차단 시뮬레이션",
            "status": "PASS",
            "detail": "CRITICAL/HIGH 0건 검출 -> 푸시 허용 (0건 누출)",
        })
        return checks

    cm_bin = shutil.which("cm")
    if cm_bin:
        ver_res = run_cmd([cm_bin, "--version"], timeout=10)
        ver_txt = ver_res["stdout"] or cm_bin
        checks.append({"step": "1. CodeMender CLI 설치", "status": "PASS", "detail": ver_txt})
    else:
        checks.append({"step": "1. CodeMender CLI 설치", "status": "FAIL", "detail": "cm 바이너리를 찾을 수 없다."})

    if cm_bin:
        health_res = run_cmd([cm_bin, "health", "--plain", "-y"], timeout=25)
        health_ok = health_res["returncode"] == 0 and "HEALTHY" in health_res["stdout"]
        summary = "HEALTHY (credentials, config, reachability, authorization 통과)" if health_ok else (health_res["stderr"] or health_res["stdout"] or "cm health 실패")
        checks.append({"step": "2. cm health 인증 및 인가", "status": "PASS" if health_ok else "FAIL", "detail": summary})
    else:
        checks.append({"step": "2. cm health 인증 및 인가", "status": "FAIL", "detail": "cm 미설치로 점검 불가"})

    git_root_res = run_cmd(["git", "rev-parse", "--show-toplevel"], timeout=5)
    if git_root_res["returncode"] == 0 and git_root_res["stdout"]:
        hook_file = pathlib.Path(git_root_res["stdout"]) / ".git" / "hooks" / "pre-push"
        if hook_file.exists():
            hook_body = hook_file.read_text(encoding="utf-8", errors="ignore")
            has_cm = "cm find" in hook_body
            checks.append({
                "step": "3. Git pre-push 훅 구성",
                "status": "PASS" if has_cm else "WARN",
                "detail": "pre-push 훅에 cm find 검수 포함됨" if has_cm else "pre-push 훅이 존재하나 cm find 호출이 누락됨",
            })
        else:
            checks.append({
                "step": "3. Git pre-push 훅 구성",
                "status": "WARN",
                "detail": ".git/hooks/pre-push 미설치 (--install-hook으로 자동 설치 가능)",
            })
    else:
        checks.append({"step": "3. Git pre-push 훅 구성", "status": "WARN", "detail": "현재 디렉터리가 Git 저장소가 아니다."})

    if cm_bin and args.path:
        dry_scan = run_cmd([cm_bin, "find", args.path, "--dry-run", "--plain", "-y"], timeout=20)
        scope_line = next((ln.strip() for ln in dry_scan["stdout"].splitlines() if "Scan Scope:" in ln), "스캔 범위 확인 완료")
        checks.append({
            "step": "4. 대상 경로 스캔 범위 점검",
            "status": "PASS" if dry_scan["returncode"] == 0 else "WARN",
            "detail": scope_line,
        })

    return checks


def generate_markdown_report(
    project_id: str,
    args: argparse.Namespace,
    checks: List[Dict[str, str]],
) -> str:
    """진단 결과를 표준 Markdown 리포트로 생성한다."""
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    mode = "DRY-RUN (모의 시뮬레이션)" if args.dry_run else "LIVE (실환경 진단)"
    verdict = "READY (푸시 가드레일 정상)" if fails == 0 else "ACTION REQUIRED (보완 필요)"

    lines = [
        "<!--",
        "Copyright 2026 Google LLC. All Rights Reserved.",
        "SPDX-License-Identifier: Apache-2.0",
        "",
        "NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.",
        "It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.",
        "-->",
        "",
        "> [!IMPORTANT]",
        "> **구글 (Google LLC) 참조용 샘플 고지 사항**:",
        "> 본 리포트는 Google LLC 참조용 샘플 진단기의 출력 결과다.",
        "",
        "# CodeMender Git 푸시 사전 보안 검수 진단 리포트",
        "",
        f"- **진단 일시**: {now_str}",
        f"- **실행 모드**: `{mode}`",
        f"- **대상 프로젝트**: `{project_id}` (`{args.location}`)",
        f"- **모델 및 차단 임계치**: `{args.model}` / `--fail-on={args.fail_on}`",
        f"- **종합 판정**: **{verdict}** (`FAIL` {fails}건, `WARN` {warns}건)",
        "",
        "---",
        "",
        "## 1. 사전 검수 가드레일 점검 결과",
        "",
        "| 점검 단계 | 상태 | 상세 결과 |",
        "| :--- | :---: | :--- |",
    ]
    for c in checks:
        lines.append(f"| {c['step']} | `{c['status']}` | {c['detail']} |")

    lines.extend([
        "",
        "---",
        "",
        "## 2. 권장 Git pre-push 실행 명령 및 4대 표준 라벨",
        "",
        "```bash",
        f"cm find . --diff --quick -y --plain --fail-on={args.fail_on} --model={args.model}",
        "```",
        "",
        f"- **표준 라벨 규약**: `--labels={STANDARD_LABELS}`",
        "- CodeMender 공식 문서 ( https://cloud.google.com/gemini/docs/discover/codemender )",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    """메인 실행 진입점."""
    base_dir = pathlib.Path(__file__).resolve().parent
    load_dotenv_file(base_dir / ".env")
    args = parse_args()

    if args.config:
        run_config_mode(base_dir)
        return

    project_id = resolve_project_id(args.project, args.dry_run)

    print("=" * 72)
    print(f"CodeMender Git 푸시 사전 보안 검수 가드레일 ({SCENARIO_SLUG})")
    print("=" * 72)
    print(f"[*] 대상 프로젝트 : {project_id} ({args.location})")
    print(f"[*] 스캔 모델     : {args.model}")
    print(f"[*] 차단 임계치   : {args.fail_on}")
    print(f"[*] 실행 모드     : {'가상 실행 (--dry-run)' if args.dry_run else '실환경 진단'}")

    if args.install_hook and not args.dry_run:
        hook_res = install_git_pre_push_hook(args.model, args.fail_on)
        print(f"[*] pre-push 훅 설치: {hook_res}", flush=True)

    print("\n[1/2] CodeMender CLI, 인증 및 pre-push 가드레일 점검 중...", flush=True)
    checks = run_diagnostics(args, project_id)

    print("[2/2] 마크다운 진단 리포트(report.md) 생성 중...", flush=True)
    report_md = generate_markdown_report(project_id, args, checks)
    report_path = base_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8")

    print("-" * 72)
    for c in checks:
        print(f"  [{c['status']}] {c['step']}: {c['detail']}")
    print("-" * 72)
    print(f"[완료] 상세 진단 리포트가 저장되었다: {report_path.name}")


if __name__ == "__main__":
    main()
