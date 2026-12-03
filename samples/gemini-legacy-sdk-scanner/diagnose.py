#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Gemini Legacy SDK Usage Scanner.

구형 Gemini SDK(google.generativeai 또는 vertexai.generative_models) 호출 부위를
정적 분석하여 탐지하고 최신 google-genai SDK로의 마이그레이션 가이드를 제공한다.
"""

import argparse
import json
import os
from pathlib import Path
import re
import sys

# 레거시 SDK 패턴 정의
LEGACY_PATTERNS = [
    (r"import\s+google\.generativeai", "구형 AI Studio SDK 임포트 (google.generativeai)"),
    (r"from\s+google\s+import\s+generativeai", "구형 AI Studio SDK 임포트 (google.generativeai)"),
    (r"from\s+vertexai\..*import\s+generative_models", "구형 Vertex AI SDK 임포트 (generative_models)"),
    (r"from\s+vertexai\.generative_models\s+import", "구형 Vertex AI SDK 임포트 (vertexai.generative_models)"),
    (r"genai\.configure\(", "구형 AI Studio 설정 함수 (genai.configure)"),
    (r"genai\.GenerativeModel\(", "구형 모델 객체 생성자 (genai.GenerativeModel)"),
    (r"GenerativeModel\(", "구형 모델 객체 생성자 (GenerativeModel)"),
    (r"vertexai\.init\(", "구형 Vertex AI 초기화 함수 (vertexai.init)"),
]


def get_mock_findings():
  """데모 실행을 위한 가상 진단 결과를 반환한다."""
  return [
      {
          "file": "app/services/chat_bot.py",
          "matches": [
              (1, "import google.generativeai as genai", "구형 AI Studio SDK 임포트 (google.generativeai)"),
              (5, "genai.configure(api_key=os.environ['GEMINI_API_KEY'])", "구형 AI Studio 설정 함수 (genai.configure)"),
              (12, "model = genai.GenerativeModel('gemini-1.5-flash')", "구형 모델 객체 생성자 (genai.GenerativeModel)"),
          ],
      },
      {
          "file": "pipelines/evaluate.py",
          "matches": [
              (3, "from vertexai.generative_models import GenerativeModel", "구형 Vertex AI SDK 임포트 (vertexai.generative_models)"),
              (8, "model = GenerativeModel('gemini-1.5-pro')", "구형 모델 객체 생성자 (GenerativeModel)"),
          ],
      },
  ]


def scan_file(file_path: Path) -> dict | None:
  """단일 소스 코드 파일을 검사하여 구형 Gemini SDK 사용 여부를 분석한다."""
  try:
    content = file_path.read_text(encoding="utf-8", errors="ignore")
  except Exception:
    return None

  lines = []
  if file_path.suffix == ".ipynb":
    try:
      nb_data = json.loads(content)
      for cell_idx, cell in enumerate(nb_data.get("cells", [])):
        if cell.get("cell_type") == "code":
          for line_idx, raw_line in enumerate(cell.get("source", [])):
            lines.append((f"셀 {cell_idx + 1}, 라인 {line_idx + 1}", raw_line.rstrip("\n")))
    except Exception:
      return None
  else:
    for line_idx, raw_line in enumerate(content.splitlines(), start=1):
      lines.append((str(line_idx), raw_line))

  matches = []
  for line_num, line_text in lines:
    for pattern, desc in LEGACY_PATTERNS:
      if re.search(pattern, line_text):
        matches.append((line_num, line_text.strip(), desc))
        break

  if matches:
    return {"file": str(file_path), "matches": matches}
  return None


def scan_directory(scan_path: str) -> list[dict]:
  """지정한 디렉터리 내의 Python, 쉘 스크립트, Jupyter Notebook 파일을 재귀 스캔한다."""
  results = []
  target_dir = Path(scan_path)
  if not target_dir.exists() or not target_dir.is_dir():
    print(f"[오류] 지정한 경로가 디렉터리가 아니거나 존재하지 않는다: {scan_path}", file=sys.stderr)
    sys.exit(1)

  for root, _, files in os.walk(target_dir):
    parts = Path(root).parts
    if any(part.startswith(".") or part in ("venv", "node_modules", "samples") for part in parts):
      continue
    for file in sorted(files):
      if file.endswith((".ipynb", ".py", ".sh")):
        file_path = Path(root) / file
        finding = scan_file(file_path)
        if finding:
          results.append(finding)
  return results


def format_results_text(findings: list[dict], is_dry_run: bool = False) -> str:
  """진단 결과 및 마이그레이션 가이드 텍스트를 생성한다."""
  lines = []
  if is_dry_run:
    lines.append("[데모 실행] --dry-run 모드가 활성화되어 가상 분석 결과를 시뮬레이션한다.")
  lines.append("=" * 72)
  lines.append("[진단 결과] 구형 Gemini SDK 코드 정적 진단 리포트")
  lines.append("=" * 72)

  if not findings:
    lines.append("\n[안내] 대상 디렉터리에서 구형 Gemini SDK 사용 코드를 발견하지 못했다.")
    lines.append("      (대상 파일 확장자: .ipynb, .py, .sh)\n")
    return "\n".join(lines)

  total_occurrences = sum(len(f["matches"]) for f in findings)
  lines.append(f"\n검출된 구형 SDK 사용 파일: {len(findings)}건 (총 {total_occurrences}개 라인)\n")

  for f in findings:
    lines.append(f"[파일: {f['file']}]")
    for line_num, line_content, desc in f["matches"]:
      lines.append(f"  - [{line_num}행] {desc}")
      lines.append(f"    코드: {line_content}")
    lines.append("-" * 72)

  lines.append("\n" + "=" * 72)
  lines.append("[최신 google-genai SDK 마이그레이션 가이드]")
  lines.append("=" * 72)
  lines.append("""[패키지 설치 및 변경]
기존: pip install google-generativeai
      pip install google-cloud-aiplatform
신규: pip install google-genai

[코드 변환 예시 - Gemini Developer API 및 Vertex AI 단일 통일]
------------------------------------------------------------------------
# 1. 신규 통일 SDK 임포트 및 클라이언트 초기화
from google import genai
from google.genai import types

# API 키 기반 (AI Studio)
client = genai.Client(api_key="YOUR_API_KEY")

# 또는 Google Cloud 프로젝트 기반 (Vertex AI)
# client = genai.Client(vertexai=True, project="YOUR_PROJECT_ID", location="global")

# 2. 콘텐츠 생성 호출
response = client.models.generate_content(
    model="gemini-4-hydrogen",
    contents="최신 SDK 적용 테스트용 프롬프트다."
)
print(response.text)
========================================================================""")
  return "\n".join(lines)


def report_results(findings: list[dict], is_dry_run: bool = False):
  """진단 결과를 정형화된 리포트로 출력하고 신규 SDK 마이그레이션 가이드를 제시한다."""
  print(format_results_text(findings, is_dry_run=is_dry_run))


def build_markdown_report(findings: list[dict], is_dry_run: bool = False) -> str:
  """진단 결과를 Markdown 리포트 문자열로 생성한다."""
  mode_str = "모의 실행 (Dry-run)" if is_dry_run else "실제 환경 진단"
  project_id = "sample-project-id" if is_dry_run else (os.getenv("PROJECT_ID") or "sample-project-id")
  console_output = format_results_text(findings, is_dry_run=is_dry_run)
  lines = [
      "# 진단 및 분석 리포트: gemini-legacy-sdk-scanner",
      "",
      f"- **생성 모드**: {mode_str}",
      f"- **대상 프로젝트**: `{project_id}`",
      "- **산출 목적**: 사전 예습, 실습 실행 결과 기록 및 사내 공유/복습용",
      "",
      "---",
      "",
      "## 1. 진단 실행 콘솔 출력 결과",
      "",
      "```text",
      console_output,
      "```",
      "",
      "---",
      "",
      "## 2. 실습 안내 (실제 환경 실행 시 자동 덮어쓰기)",
      "",
      "실제 Google Cloud 환경에서 본 진단을 수행하려면 아래 명령어를 실행한다.",
      "실행 결과는 본 `report.md` 파일에 자동으로 갱신(덮어쓰기)된다:",
      "",
      "```bash",
      "python diagnose.py",
      "```",
      "",
      "---",
      "",
      "## 3. 사내 거버넌스 4대 필수 표준 라벨링",
      "",
      "신규 SDK 기반 클라우드 리소스 및 마이그레이션 파이프라인 생성 시 4대 표준 라벨을 반드시 적용한다:",
      "- `managed-by`: `google-cloud-0-to-1`",
      "- `scenario`: `gemini-legacy-sdk-scanner`",
      "- `env`: `sample` (또는 `poc`)",
      "- `created-by`: `customer-engineer`",
      "",
      "---",
      "",
      "## 4. 콘솔 링크 조치 가이드",
      "",
      "- **Google Gen AI SDK 공식 마이그레이션 가이드**: ( https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/python-sdk/sdk-migration )",
      "- **Google AI Studio Gemini API 마이그레이션 가이드**: ( https://ai.google.dev/gemini-api/docs/migrate )",
      "- **Vertex AI 콘솔**: ( https://console.cloud.google.com/vertex-ai )",
      "- **Google AI Studio 콘솔**: ( https://aistudio.google.com )",
      "",
      "---",
      "",
      "## 5. 자원 정리 안내 (Teardown)",
      "",
      "이 도구는 소스 코드 정적 분석기이므로 클라우드 상에 생성된 리소스가 없으며, 별도의 자원 정리 작업이 필요하지 않다.",
  ]
  return "\n".join(lines)


def save_markdown_report(content: str, filename: str = "report.md") -> None:
  current_dir = os.path.dirname(os.path.abspath(__file__))
  report_path = os.path.join(current_dir, filename)
  with open(report_path, "w", encoding="utf-8") as f:
    f.write(content)



def run_config_mode(scenario_name: str = "") -> None:
    """사내 환경 대화형 설정 마법사: .env.example을 기반으로 사내 리소스를 대화형으로 탐색하여 .env에 저장한다."""
    import subprocess

    print("\n" + "=" * 75)
    title = f"{scenario_name} - 사내 환경 대화형 설정 마법사 (--config)" if scenario_name else "사내 환경 대화형 설정 마법사 (--config)"
    print(f"  {title}")
    print("=" * 75)

    cur_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(cur_dir, ".env")
    example_path = os.path.join(cur_dir, ".env.example")

    if not os.path.exists(example_path):
        print("[-] .env.example 템플릿 파일이 존재하지 않습니다.")
        return

    # 기존 .env 로드
    existing_vars = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    existing_vars[k.strip()] = v.strip().strip("'\"")

    # gcloud 활성 설정 조회
    gcloud_project = ""
    try:
        res = subprocess.run(["gcloud", "config", "get-value", "project"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            val = res.stdout.strip()
            if val and val != "(unset)":
                gcloud_project = val
    except Exception:
        pass

    # .env.example 파싱 및 키/설명 수집
    new_values = {}
    with open(example_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    keys_to_prompt = []
    key_descriptions = {}
    last_comment = ""
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            last_comment = stripped.lstrip("#").strip()
        elif stripped and "=" in line:
            key = stripped.split("=")[0].strip()
            if key:
                keys_to_prompt.append(key)
                if last_comment:
                    key_descriptions[key] = last_comment
                last_comment = ""

    is_interactive = sys.stdin.isatty()

    for idx, key in enumerate(keys_to_prompt, 1):
        default_val = existing_vars.get(key, "")
        if not default_val:
            if "PROJECT" in key:
                default_val = gcloud_project or os.environ.get("PROJECT_ID", "")
            elif key in ("REGION", "TARGET_REGION"):
                default_val = "asia-northeast3"
            elif key in ("LOCATION", "GDA_LOCATION", "KMS_LOCATION"):
                default_val = "asia-northeast3" if ("korea" in (scenario_name or "").lower() or "kms" in (scenario_name or "").lower()) else "global"
            elif key == "SCAN_PATH":
                default_val = "."

        desc = key_descriptions.get(key, "")
        if desc and is_interactive:
            print(f"\n[{idx}] {key} ({desc})")

        if is_interactive:
            if key == "SCAN_PATH":
                prompt_str = f"  검사할 소스 코드 폴더 경로 [Enter 시 현재 폴더({default_val})]: "
            else:
                prompt_str = f"  입력 [기본값: {default_val}]: " if default_val else f"  입력: "
            try:
                user_val = input(prompt_str).strip()
                final_val = user_val if user_val else default_val
            except (EOFError, KeyboardInterrupt):
                final_val = default_val
        else:
            final_val = default_val

        new_values[key] = final_val
        if is_interactive:
            print(f"  -> 설정값: {final_val or '(비워둠 - 자동 감지 유지)'}")

    # .env 파일 생성/갱신
    out_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            k = stripped.split("=")[0].strip()
            if k in new_values and new_values[k]:
                out_lines.append(f"{k}={new_values[k]}\n")
            else:
                out_lines.append(line)
        else:
            out_lines.append(line)

    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(out_lines)
        print("\n" + "-" * 75)
        print("[*] 사내 환경 설정이 .env 파일에 성공적으로 저장되었습니다.")
        print("[*] 다음 명령어로 실행을 진행하십시오:")
        print("    - 가상 실행 검증: python diagnose.py --dry-run")
        print("    - 실제 진단 실행: python diagnose.py")
        print("=" * 75 + "\n")
    except Exception as e:
        print(f"[!] .env 파일 저장 중 오류 발생: {e}")


def main():
  parser = argparse.ArgumentParser(
      description="구형 Gemini SDK 사용처 탐지 및 신규 google-genai 마이그레이션 도구"
  )
  parser.add_argument(
      "-p",
      "--path",
      default=os.getenv("SCAN_PATH") or ".",
      help="스캔 대상 소스 코드 디렉터리 경로 (기본값: 현재 디렉터리)",
  )
  parser.add_argument(
      "--project",
      default=os.getenv("PROJECT_ID", ""),
      help="대상 Google Cloud 프로젝트 ID (옵션)",
  )
  parser.add_argument(
      "--dry-run",
      action="store_true",
      help="실제 스캔 없이 가상 모의 취약 코드를 기반으로 리포트를 시뮬레이션한다",
  )
  parser.add_argument("--config", action="store_true", default=False, help="사내 환경 대화형 설정 마법사 실행 및 .env 자동 저장")
  args = parser.parse_args()
  if getattr(args, "config", False):
      run_config_mode("gemini-legacy-sdk-scanner")
      return

  if args.dry_run:
    findings = get_mock_findings()
  else:
    print(f"\n[스캔 시작] '{args.path}' 경로 내 구형 Gemini SDK 사용처를 진단하는 중...")
    findings = scan_directory(args.path)

  report_results(findings, is_dry_run=args.dry_run)

  report_content = build_markdown_report(findings, is_dry_run=args.dry_run)
  save_markdown_report(report_content)
  print("\n[안내] 복습 및 사내 공유용 진단 리포트가 생성(덮어쓰기)되었다: report.md")


if __name__ == "__main__":
  main()
