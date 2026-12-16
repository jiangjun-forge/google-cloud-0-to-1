#!/usr/bin/env python3
# Copyright 2026 Google LLC. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0

"""Cloud Run 다수 서비스 TUI 운영, 카나리 가드 및 Advisor 통합 진단기."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

SCENARIO_SLUG = "cloud-run-tui-ops"
DEFAULT_REGION = "asia-northeast3"
SAMPLE_PROJECT_ID = "sample-project-id"
GCRUN_AUTHOR = "ChiYoung Choi"
GCRUN_REPO_URL = "https://github.com/zitrocy/gcrun"
GCRUN_KO_README_URL = "https://github.com/zitrocy/gcrun/blob/main/README.ko.md"
GCRUN_SIDEPANEL_URL = "https://zitrocy.github.io/gcrun-releases/"

STANDARD_LABELS: dict[str, str] = {
    "managed-by": "google-cloud-0-to-1",
    "scenario": SCENARIO_SLUG,
    "env": "sample",
    "created-by": "customer-engineer",
}

REPORT_HEADER = """<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

> [!IMPORTANT]
> **구글 (Google LLC) 참조용 샘플 고지 사항**:
> 본 프로젝트의 모든 소스 코드와 문서는 Google LLC의 소유이며, Apache-2.0 라이선스에 따라 오직 **참조용 샘플 (Sample / Reference Only)** 목적으로만 제공된다. 프로덕션 환경에 그대로 사용할 수 없으며, 사전 통지 없이 언제든 내용이 수정, 변경 또는 삭제될 수 있다.
"""


def labels_cli_flag() -> str:
    """표준 4대 리소스 라벨 CLI 플래그 문자열을 반환한다."""
    pairs = ",".join(f"{k}={v}" for k, v in STANDARD_LABELS.items())
    return f"--labels={pairs}"


def load_dotenv_file(env_path: Path) -> dict[str, str]:
    """로컬 .env 파일에서 비어 있지 않은 키-값 쌍을 읽어 반환한다."""
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val:
            values[key] = val
    return values


def _run_cmd(cmd: list[str], timeout: int = 10) -> tuple[int, str, str]:
    """외부 명령어를 타임아웃과 함께 안전하게 실행한다."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)


def _gcloud_config_value(key: str) -> str:
    """활성 gcloud config 값을 조회한다."""
    if not shutil.which("gcloud"):
        return ""
    code, out, _ = _run_cmd(["gcloud", "config", "get-value", key], timeout=5)
    if code == 0 and out and out != "(unset)":
        return out.splitlines()[0].strip()
    return ""


def _select_candidate(label: str, candidates: list[str]) -> str:
    """대화형 터미널에서는 번호 선택기를 제공하고 비대화형에서는 첫 후보를 채택한다."""
    if not candidates:
        return ""
    if len(candidates) == 1 or not sys.stdin.isatty():
        return candidates[0]
    print(f"\n[선택] 사용 가능한 {label} 목록:")
    for idx, item in enumerate(candidates, start=1):
        print(f"  [{idx}] {item}")
    try:
        choice = input(f"번호 입력 (Enter 시 1번 [{candidates[0]}] 자동 선택): ").strip()
    except EOFError:
        return candidates[0]
    if not choice:
        return candidates[0]
    if choice.isdigit() and 1 <= int(choice) <= len(candidates):
        return candidates[int(choice) - 1]
    return candidates[0]


def resolve_runtime_config(
    args: argparse.Namespace,
    env_file: Path,
) -> dict[str, str]:
    """CLI 인자 > .env/환경 변수 > gcloud config > 기본값 순으로 설정을 확정한다."""
    dotenv = load_dotenv_file(env_file)

    def pick(cli_val: str | None, env_key: str, default: str = "") -> str:
        if cli_val:
            return cli_val.strip()
        if os.environ.get(env_key):
            return os.environ[env_key].strip()
        if dotenv.get(env_key):
            return dotenv[env_key].strip()
        return default

    if args.dry_run:
        project_id = SAMPLE_PROJECT_ID
        region = pick(args.region, "REGION", DEFAULT_REGION)
        service = pick(args.service, "CLOUD_RUN_SERVICE", "orders-api")
        gcrun_bin = pick(None, "GCRUN_BIN", "gcrun")
        return {
            "project_id": project_id,
            "region": region,
            "service": service,
            "gcrun_bin": gcrun_bin,
        }

    project_id = pick(args.project, "PROJECT_ID", "")
    if not project_id:
        project_id = _gcloud_config_value("project")
    if not project_id and shutil.which("gcloud"):
        code, out, _ = _run_cmd(
            ["gcloud", "projects", "list", "--format=value(projectId)", "--limit=5"],
            timeout=8,
        )
        if code == 0 and out:
            project_id = _select_candidate("프로젝트", [line.strip() for line in out.splitlines() if line.strip()])
    if not project_id:
        project_id = SAMPLE_PROJECT_ID

    region = pick(args.region, "REGION", "")
    if not region:
        region = _gcloud_config_value("run/region") or _gcloud_config_value("compute/region") or DEFAULT_REGION

    service = pick(args.service, "CLOUD_RUN_SERVICE", "")
    gcrun_bin = pick(None, "GCRUN_BIN", "")
    return {
        "project_id": project_id,
        "region": region,
        "service": service,
        "gcrun_bin": gcrun_bin,
    }


def detect_gcrun_binary(configured_bin: str = "") -> dict[str, Any]:
    """로컬 환경의 gcrun 바이너리 존재 여부와 버전을 확인한다."""
    candidates = [
        configured_bin,
        shutil.which("gcrun") or "",
        str(Path.home() / ".local" / "bin" / "gcrun"),
        "/usr/local/bin/gcrun",
    ]
    resolved = next((path for path in candidates if path and Path(path).exists()), "")
    if not resolved and configured_bin == "gcrun" and shutil.which("gcrun"):
        resolved = shutil.which("gcrun") or ""
    if not resolved:
        return {
            "installed": False,
            "path": "",
            "version": "",
            "install_commands": [
                "brew install zitrocy/tap/gcrun",
                "curl -L -o gcrun https://github.com/zitrocy/gcrun/releases/latest/download/gcrun-linux-amd64 && chmod +x gcrun && sudo mv gcrun /usr/local/bin/",
            ],
        }
    code, out, _ = _run_cmd([resolved, "--version"], timeout=5)
    version = out if code == 0 and out else "detected"
    return {
        "installed": True,
        "path": resolved,
        "version": version,
        "install_commands": [],
    }


def run_config_wizard(env_path: Path) -> None:
    """대화형 설정 마법사를 통해 .env 파일을 생성한다."""
    detected_project = _gcloud_config_value("project") or ""
    detected_region = _gcloud_config_value("run/region") or DEFAULT_REGION
    print("=== cloud-run-tui-ops 대화형 환경 설정 마법사 ===")
    if sys.stdin.isatty():
        project_id = input(f"PROJECT_ID [{detected_project or '자동 감지'}]: ").strip() or detected_project
        region = input(f"REGION [{detected_region}]: ").strip() or detected_region
        service = input("CLOUD_RUN_SERVICE [전체 서비스 스캔 시 Enter]: ").strip()
    else:
        project_id = detected_project
        region = detected_region
        service = ""

    content = (
        "# Copyright 2026 Google LLC. All Rights Reserved.\n"
        "# SPDX-License-Identifier: Apache-2.0\n\n"
        f"PROJECT_ID={project_id}\n"
        f"REGION={region}\n"
        f"CLOUD_RUN_SERVICE={service}\n"
        "GCRUN_BIN=\n"
    )
    env_path.write_text(content, encoding="utf-8")
    print(f"[완료] 환경 설정 저장됨: {env_path}")


def simulate_dry_run_diagnostic(
    project_id: str,
    region: str,
    service: str,
    steps: str,
    max_error_rate: float,
) -> dict[str, Any]:
    """외부 API 호출 없이 Cloud Run 플릿, Advisor, Canary, Watch 모의 진단을 생성한다."""
    target_service = service or "orders-api"
    fleet = [
        {
            "service": "orders-api",
            "region": region,
            "ready": "True",
            "traffic_latest_pct": 90,
            "traffic_canary_pct": 10,
            "min_instances": 0,
            "error_rate_5xx_pct": 0.4,
            "p95_latency_ms": 142,
            "advisor_status": "WARN",
            "finding": "min-instances=0 설정으로 콜드 스타트 지연 위험 존재",
        },
        {
            "service": "checkout-worker",
            "region": region,
            "ready": "True",
            "traffic_latest_pct": 100,
            "traffic_canary_pct": 0,
            "min_instances": 2,
            "error_rate_5xx_pct": 2.8,
            "p95_latency_ms": 480,
            "advisor_status": "FAIL",
            "finding": f"5xx 오류율(2.8%)이 카나리 롤백 임계치({max_error_rate}%) 초과",
        },
        {
            "service": "catalog-gateway",
            "region": region,
            "ready": "True",
            "traffic_latest_pct": 100,
            "traffic_canary_pct": 0,
            "min_instances": 1,
            "error_rate_5xx_pct": 0.1,
            "p95_latency_ms": 85,
            "advisor_status": "PASS",
            "finding": "정상 (CPU 상시 할당 및 헬스 체크 정합)",
        },
    ]

    step_list = [s.strip() for s in steps.split(",") if s.strip()]
    canary_plan = {
        "target_service": target_service,
        "steps": step_list,
        "max_error_rate_pct": max_error_rate,
        "command": f"gcrun canary -p {project_id} -s {target_service} --steps {steps} --max-error-rate {max_error_rate} --dry-run",
        "rollback_trigger": f"각 단계에서 5xx > {max_error_rate}% 또는 Ready 상태 하락 시 직전 안정 리비전 100% 자동 복구",
    }

    watch_alerts = [
        {
            "service": row["service"],
            "metric": "5xx_error_rate",
            "value_pct": row["error_rate_5xx_pct"],
            "threshold_pct": max_error_rate,
            "alert_triggered": row["error_rate_5xx_pct"] > max_error_rate,
        }
        for row in fleet
    ]

    return {
        "mode": "dry-run",
        "project_id": project_id,
        "region": region,
        "target_service": target_service,
        "gcrun": {
            "installed": True,
            "path": "/usr/local/bin/gcrun",
            "version": "gcrun v0.x (dry-run simulation)",
            "install_commands": [],
        },
        "fleet_summary": fleet,
        "canary_plan": canary_plan,
        "watch_alerts": watch_alerts,
        "remediation_commands": [
            f"gcrun -p {project_id}",
            f"gcrun advisor -p {project_id} --all --export md -o advisor-report.md",
            canary_plan["command"],
            f"gcrun watch -p {project_id} -s {target_service} --once --json --fail-on-alert",
            f"gcloud run services update {target_service} --region={region} --project={project_id} --min-instances=1 {labels_cli_flag()}",
        ],
    }


def run_live_diagnostic(
    project_id: str,
    region: str,
    service: str,
    mode: str,
    steps: str,
    max_error_rate: float,
    gcrun_bin: str,
) -> dict[str, Any]:
    """실환경 gcloud 및 gcrun CLI 상태를 조회하여 진단 결과를 수집한다."""
    gcrun_info = detect_gcrun_binary(gcrun_bin)
    fleet: list[dict[str, Any]] = []

    if shutil.which("gcloud"):
        code, out, _ = _run_cmd(
            [
                "gcloud",
                "run",
                "services",
                "list",
                f"--project={project_id}",
                f"--region={region}",
                "--format=json",
            ],
            timeout=15,
        )
        if code == 0 and out:
            try:
                raw_services = json.loads(out)
                for item in raw_services:
                    meta = item.get("metadata", {})
                    name = meta.get("name", "unknown")
                    if service and name != service:
                        continue
                    fleet.append(
                        {
                            "service": name,
                            "region": region,
                            "ready": "Detected",
                            "traffic_latest_pct": 100,
                            "traffic_canary_pct": 0,
                            "min_instances": "-",
                            "error_rate_5xx_pct": 0.0,
                            "p95_latency_ms": 0,
                            "advisor_status": "INFO",
                            "finding": "실환경 Cloud Run 서비스 감지됨 (gcrun advisor 실행 권장)",
                        }
                    )
            except json.JSONDecodeError:
                pass

    target_service = service or (fleet[0]["service"] if fleet else "orders-api")
    advisor_output = ""
    if gcrun_info["installed"] and mode in {"all", "advisor"}:
        cmd = [gcrun_info["path"], "advisor", "-p", project_id]
        cmd.extend(["-s", target_service] if service else ["--all"])
        cmd.extend(["--export", "md"])
        code, out, _ = _run_cmd(cmd, timeout=20)
        if code == 0:
            advisor_output = out

    return {
        "mode": "live",
        "project_id": project_id,
        "region": region,
        "target_service": target_service,
        "gcrun": gcrun_info,
        "fleet_summary": fleet,
        "advisor_raw": advisor_output,
        "canary_plan": {
            "target_service": target_service,
            "steps": [s.strip() for s in steps.split(",") if s.strip()],
            "max_error_rate_pct": max_error_rate,
            "command": f"gcrun canary -p {project_id} -s {target_service} --steps {steps} --max-error-rate {max_error_rate} --dry-run",
            "rollback_trigger": f"각 단계에서 5xx > {max_error_rate}% 또는 Ready 상태 하락 시 직전 안정 리비전 100% 자동 복구",
        },
        "watch_alerts": [],
        "remediation_commands": [
            f"gcrun -p {project_id}",
            f"gcrun advisor -p {project_id} --all --export md -o advisor-report.md",
            f"gcrun canary -p {project_id} -s {target_service} --steps {steps} --max-error-rate {max_error_rate} --dry-run",
            f"gcloud run services update {target_service} --region={region} --project={project_id} --min-instances=1 {labels_cli_flag()}",
        ],
    }


def render_markdown_report(result: dict[str, Any]) -> str:
    """진단 결과를 표준 마크다운 리포트 문자열로 렌더링한다."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    gcrun_info = result["gcrun"]
    fleet = result.get("fleet_summary", [])
    canary = result["canary_plan"]
    alerts = result.get("watch_alerts", [])

    lines = [
        REPORT_HEADER.strip(),
        "",
        "# Cloud Run TUI 운영, 카나리 가드 및 Advisor 진단 리포트 (`cloud-run-tui-ops`)",
        "",
        f"- **실행 모드**: `{result['mode']}`",
        f"- **대상 프로젝트**: `{result['project_id']}`",
        f"- **기본 리전**: `{result['region']}`",
        f"- **생성 시각**: `{now_utc}`",
        f"- **원작자 및 MIT 원본 저장소**: {GCRUN_AUTHOR} (`gcrun`, {GCRUN_REPO_URL} )",
        "",
        "---",
        "",
        "## 1. 로컬 `gcrun` TUI/CLI 환경 점검",
        "",
        f"- **설치 여부**: `{'설치됨' if gcrun_info['installed'] else '미설치'}`",
        f"- **바이너리 경로**: `{gcrun_info['path'] or '미감지'}`",
        f"- **버전**: `{gcrun_info['version'] or 'N/A'}`",
    ]
    if gcrun_info.get("install_commands"):
        lines.append("- **권장 설치 명령**:")
        lines.append("```bash")
        lines.extend(gcrun_info["install_commands"])
        lines.append("```")

    lines.extend([
        "",
        "---",
        "",
        "## 2. Cloud Run 서비스 플릿 및 Advisor 진단 요약",
        "",
        "| 서비스 | 리전 | Ready | 최신 트래픽(%) | 5xx 오류율(%) | p95(ms) | 상태 | 진단 소견 |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ])
    if fleet:
        for row in fleet:
            lines.append(
                f"| `{row['service']}` | `{row['region']}` | `{row['ready']}` | "
                f"{row['traffic_latest_pct']} | {row['error_rate_5xx_pct']} | "
                f"{row['p95_latency_ms']} | **{row['advisor_status']}** | {row['finding']} |"
            )
    else:
        lines.append(f"| `{result['target_service']}` | `{result['region']}` | - | - | - | - | INFO | 조회된 서비스 없음 또는 `--dry-run` 검증 권장 |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. 가드형 카나리(`canary`) 및 실시간 감시(`watch`) 처방",
        "",
        f"- **카나리 대상 서비스**: `{canary['target_service']}`",
        f"- **트래픽 단계**: `{' -> '.join(canary['steps'])}%`",
        f"- **자동 롤백 기준**: {canary['rollback_trigger']}",
        f"- **권장 시뮬레이션 명령**: `{canary['command']}`",
    ])

    if alerts:
        lines.extend(["", "| 감시 서비스 | 지표 | 관측값(%) | 임계치(%) | 경보 발생 |", "| :--- | :--- | :---: | :---: | :---: |"])
        for alert in alerts:
            lines.append(
                f"| `{alert['service']}` | `{alert['metric']}` | {alert['value_pct']} | "
                f"{alert['threshold_pct']} | `{'TRIGGERED' if alert['alert_triggered'] else 'OK'}` |"
            )

    lines.extend([
        "",
        "---",
        "",
        "## 4. 표준 CLI 실행 및 4대 라벨 거버넌스 명령",
        "",
        "```bash",
        *result["remediation_commands"],
        "```",
        "",
        "---",
        "",
        "## 5. 참조 레퍼런스",
        "",
        f"- 원작자 MIT 오픈소스 (`gcrun`): {GCRUN_REPO_URL}",
        f"- 한국어 공식 가이드: {GCRUN_KO_README_URL}",
        f"- 선택 애드온 (`gcrun Pro` Chrome 사이드패널, 별도 비공개 제품): {GCRUN_SIDEPANEL_URL}",
        "",
    ])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """표준 및 세부 CLI 인자 파서를 생성한다."""
    parser = argparse.ArgumentParser(
        description="Cloud Run 다수 서비스 TUI(gcrun) 운영, 카나리 가드 및 Advisor 통합 진단기",
    )
    parser.add_argument("--dry-run", action="store_true", help="외부 GCP 호출 없이 모의 Cloud Run 플릿으로 1초 시뮬레이션 실행")
    parser.add_argument("--config", action="store_true", help="대화형 마법사로 .env 설정 파일 생성")
    parser.add_argument("-p", "--project", default=None, help="대상 Google Cloud 프로젝트 ID")
    parser.add_argument("-r", "--region", default=None, help=f"Cloud Run 배포 리전 (기본값: {DEFAULT_REGION})")
    parser.add_argument("-s", "--service", default=None, help="특정 Cloud Run 서비스 이름 필터")
    parser.add_argument("--mode", choices=["all", "advisor", "canary", "watch"], default="all", help="진단 실행 모드")
    parser.add_argument("--steps", default="10,30,100", help="카나리 트래픽 단계 비율 (기본값: 10,30,100)")
    parser.add_argument("--max-error-rate", type=float, default=2.0, help="카나리 자동 롤백 5xx 허용 임계치(%%)")
    parser.add_argument("--json", action="store_true", help="표준 출력으로 구조화 JSON 반환")
    parser.add_argument("--output", default=None, help="마크다운 리포트 저장 경로 (기본값: 샘플 디렉터리 report.md)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """진단기 메인 진입점."""
    parser = build_parser()
    args = parser.parse_args(argv)

    base_dir = Path(__file__).resolve().parent
    env_path = base_dir / ".env"

    if args.config:
        run_config_wizard(env_path)
        return 0

    cfg = resolve_runtime_config(args, env_path)
    if args.dry_run:
        result = simulate_dry_run_diagnostic(
            project_id=cfg["project_id"],
            region=cfg["region"],
            service=cfg["service"],
            steps=args.steps,
            max_error_rate=args.max_error_rate,
        )
    else:
        result = run_live_diagnostic(
            project_id=cfg["project_id"],
            region=cfg["region"],
            service=cfg["service"],
            mode=args.mode,
            steps=args.steps,
            max_error_rate=args.max_error_rate,
            gcrun_bin=cfg["gcrun_bin"],
        )

    report_path = Path(args.output) if args.output else (base_dir / "report.md")
    report_path.write_text(render_markdown_report(result), encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("=" * 72)
        print("Cloud Run TUI 운영 및 카나리 가드 진단 결과 (cloud-run-tui-ops)")
        print("=" * 72)
        print(f"- 실행 모드: {result['mode']} | 프로젝트: {result['project_id']} | 리전: {result['region']}")
        print(f"- gcrun 바이너리: {'설치됨' if result['gcrun']['installed'] else '미설치'} ({result['gcrun']['version'] or '안내 참조'})")
        print(f"- 점검 서비스 수: {len(result['fleet_summary'])}개 | 카나리 단계: {' -> '.join(result['canary_plan']['steps'])}%")
        print(f"- 원작자 MIT 원본: {GCRUN_AUTHOR} ( {GCRUN_REPO_URL} )")
        print(f"[완료] 상세 리포트 저장됨: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
