#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
# NOTICE: Reference/Sample implementation only. Not intended for production use.

"""Google Cloud Well-Architected Framework(WAF) 명세(*.md 전수 스캔) 정적 린터."""

import argparse
from collections.abc import Iterator, Sequence
import dataclasses
import datetime
import json
import logging
import os
import pathlib
import re
import subprocess
import sys
from typing import Any
import urllib.parse

SCENARIO_SLUG = "gcp-waf-linter"
STANDARD_LABELS = (
    f"managed-by=google-cloud-0-to-1,scenario={SCENARIO_SLUG},"
    "env=sample,created-by=customer-engineer"
)
IGNORED_MD_NAMES: frozenset[str] = frozenset({
    "report.md",
    "changelog.md",
    "license.md",
    "contributing.md",
    "code_of_conduct.md",
})
IGNORED_DIRS: frozenset[str] = frozenset({
    ".agents",
    ".git",
    ".gemini",
    ".venv",
    "_agents",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "build",
    "dist",
    "examples",
})
_REQ_FILENAME_RE = re.compile(
    r"(?:^|[_-])(?:brd|prd|req|reqs|requirement|requirements|user[_-]?stor)",
    re.IGNORECASE,
)

WAF_PILLARS: tuple[str, ...] = (
    "Operational Excellence",
    "Security, Privacy & Compliance",
    "Reliability",
    "Cost Optimization",
    "Performance Optimization",
)

_AGENT_SIGNAL_RE = re.compile(
    r"\b(?:Agent\s*Engine|Agent\s*Platform|ADK|LLM|RAG|Model\s*Armor|"
    r"prompt(?:s|\s+injection)?|agentic|multi[- ]agent|AI\s+agent|"
    r"Gemini|Vertex\s*AI|embedding|LangGraph|LangChain|CrewAI|AutoGen|"
    r"token\s*(?:cost|budget|ceiling|limit|usage))\b|"
    r"AI\s*에이전트|멀티\s*에이전트|에이전트\s*(?:플랫폼|엔진|런타임|관제)|"
    r"프롬프트|토큰\s*(?:비용|상한|예산|제한)",
    re.IGNORECASE,
)

_NEGATIVE_CONTEXT_RE = re.compile(
    r"(?:\bout\s+of\s+scope\b|\bnot\s+(?:in\s+scope|planned|implemented|"
    r"supported|applicable|required|covered)\b|\bdeferred\b|\bTBD\b|\bTBA\b|"
    r"\bN/A\b|\bTODO\b|\bFIXME\b|\bexcluded\b|\bomitted\b|"
    r"범위\s*(?:외|제외)|제외(?:함|한다|됨)|미적용|미구현|"
    r"추후\s*(?:검토|도입|적용)|향후\s*과제|해당\s*없음)",
    re.IGNORECASE,
)

_LEGACY_NAME_RE = re.compile(
    r"(?<![a-zA-Z0-9_/-])"
    r"(Agentspace|Dataplex Universal Catalog|Dataplex|GEAP|"
    r"Vertex AI Agent Builder|Cloud DLP)"
    r"(?![a-zA-Z0-9_/-]|\.[a-zA-Z])"
)
_LEGACY_EXEMPT_CONTEXT_RE = re.compile(
    r"(?:gcloud\s+dataplex|dataplex\.googleapis\.com|google-cloud-dlp|"
    r"google_dataplex_|dataplex_v1|dlp_v2|dlp\.googleapis\.com|"
    r"datacatalog\.googleapis\.com|google-cloud-datacatalog)",
    re.IGNORECASE,
)


@dataclasses.dataclass(frozen=True)
class DeprecationRule:
    """영구 종료 또는 공식 개명된 Google Cloud 스택 탐지 규칙."""

    pattern: re.Pattern[str]
    category: str
    detected_label: str
    recommended_upgrade: str


PERMANENT_RETIREMENT_RULES: tuple[DeprecationRule, ...] = (
    DeprecationRule(
        pattern=re.compile(r"\b(?:text-bison|chat-bison|code-bison|codechat-bison)\b", re.I),
        category="Retired Model",
        detected_label="PaLM 2 (*-bison)",
        recommended_upgrade="최신 GA Gemini 계열(Gemini Flash / Gemini Pro)로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bcode-gecko(?:@\d+)?\b", re.I),
        category="Retired Model",
        detected_label="Codey (code-gecko)",
        recommended_upgrade="최신 GA Gemini 계열(Gemini Flash / Gemini Pro)로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\btextembedding-gecko(?:@\d+)?\b", re.I),
        category="Retired Model",
        detected_label="textembedding-gecko",
        recommended_upgrade="최신 GA Gemini 임베딩 모델(다국어 통합 및 MRL output_dimensionality 지원)로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bgemini-1\.(?:0|5)-(?:pro|flash|ultra)(?:-\d+)?\b", re.I),
        category="Retired Model",
        detected_label="Gemini 1.0/1.5",
        recommended_upgrade="최신 GA Gemini 모델(Gemini Flash / Gemini Pro)로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bgoogle-generativeai\b|import\s+google\.generativeai\b", re.I),
        category="Retired SDK",
        detected_label="google-generativeai SDK",
        recommended_upgrade="통합 google-genai SDK(from google import genai)로 마이그레이션한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bvertexai\.generative_models\b", re.I),
        category="Retired SDK",
        detected_label="vertexai.generative_models",
        recommended_upgrade="통합 google-genai SDK(genai.Client(vertexai=True, ...))로 마이그레이션한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bCloud Functions\s+(?:Gen\s*1|1st\s*gen)\b", re.I),
        category="Superseded Service Gen",
        detected_label="Cloud Functions Gen 1",
        recommended_upgrade="Cloud Run functions 또는 Cloud Run으로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bCloud Composer\s+1(?:\.\d+)?\b", re.I),
        category="Retired Service Gen",
        detected_label="Cloud Composer 1",
        recommended_upgrade="최신 Cloud Composer(Managed Service for Apache Airflow) 세대로 업그레이드한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"#legacySQL\b|\bLegacy\s+SQL\b", re.I),
        category="Legacy Query Dialect",
        detected_label="BigQuery Legacy SQL",
        recommended_upgrade="GoogleSQL(Standard SQL)로 쿼리를 전환한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bVertex AI Matching Engine\b", re.I),
        category="Superseded Service Name",
        detected_label="Vertex AI Matching Engine",
        recommended_upgrade="Vertex AI Vector Search를 사용한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bCloud IoT Core\b", re.I),
        category="Retired Service",
        detected_label="Cloud IoT Core",
        recommended_upgrade="Cloud IoT Core는 종료되었으므로 파트너 MQTT 브로커와 Pub/Sub 조합으로 전환한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bgcr\.io/|\bContainer Registry\b", re.I),
        category="Retired Service",
        detected_label="Container Registry (gcr.io)",
        recommended_upgrade="Artifact Registry(*-docker.pkg.dev)로 컨테이너 이미지를 이전한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bgsutil\b", re.I),
        category="Legacy CLI",
        detected_label="gsutil CLI",
        recommended_upgrade="gcloud storage 명령어로 전환한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\bStackdriver\b", re.I),
        category="Legacy Product Name",
        detected_label="Stackdriver",
        recommended_upgrade="Cloud Logging, Cloud Monitoring, Cloud Trace를 사용한다.",
    ),
    DeprecationRule(
        pattern=re.compile(r"\b(?:Google\s+)?Cloud Data Catalog\b", re.I),
        category="Superseded Service Name",
        detected_label="Cloud Data Catalog",
        recommended_upgrade="Knowledge Catalog로 메타데이터 거버넌스를 이전한다.",
    ),
)

_VERSIONED_STACK_PATTERNS: tuple[tuple[str, re.Pattern[str], bool], ...] = (
    (
        "Pinned Model",
        re.compile(
            r"\b(?:gemini|imagen|veo|chirp|text-embedding|"
            r"text-multilingual-embedding|multimodalembedding|textembedding|"
            r"text-bison|chat-bison|code-bison|codechat-bison|code-gecko)"
            r"(?:-[a-z0-9.]+)+(?:@\d+)?\b",
            re.I,
        ),
        True,
    ),
    (
        "Pinned SDK",
        re.compile(
            r"\b(?:google-genai|google-generativeai|google-cloud-aiplatform|"
            r"vertexai\.generative_models|vertexai\.preview)\b",
            re.I,
        ),
        False,
    ),
    (
        "Versioned Service Gen",
        re.compile(
            r"\b(?:Cloud Functions\s+(?:Gen\s*\d+|(?:1st|2nd)\s*gen)|"
            r"Cloud Composer\s+\d+(?:\.\d+)?|Dataproc\s+\d+\.\d+|"
            r"GKE\s+\d+\.\d+|Cloud SQL\s+(?:Postgres|PostgreSQL|MySQL)\s+"
            r"\d+(?:\.\d+)?)\b",
            re.I,
        ),
        False,
    ),
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("secret-key", re.compile(r"(?<![A-Za-z0-9-])sk-[A-Za-z0-9\-_]{20,}")),
    ("oauth-token", re.compile(r"(?<![A-Za-z0-9])ya29\.[0-9A-Za-z._-]{20,}")),
    ("gcp-refresh-token", re.compile(r"(?<![A-Za-z0-9/])1//[0-9A-Za-z_-]{30,}")),
    ("jwt-token", re.compile(r"(?<![A-Za-z0-9])eyJ[A-Za-z0-9_-]{6,}\.eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{10,}")),
    ("github-token", re.compile(r"(?<![A-Za-z0-9])(?:(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("aws-access-key", re.compile(r"(?<![A-Za-z0-9])AKIA[0-9A-Z]{16}(?![A-Za-z0-9])")),
    ("private-key", re.compile(r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY-----")),
    (
        "local-path",
        re.compile(
            r"(?:(?<![A-Za-z0-9._-])(?:/usr/local/google/home/|/Users/|/home/)"
            r"|(?<![A-Za-z0-9])C:[\\/]Users[\\/])"
            r"(?!(?:<|(?:example|user|username|xxx)(?=[/\\]|[^A-Za-z0-9._-]|$)))"
            r"[A-Za-z0-9_][A-Za-z0-9._-]*(?=[/\\]|[^A-Za-z0-9._-]|$)",
            re.I,
        ),
    ),
)

_REQ_ID_RE = re.compile(r"\b(?:BR|FR|NFR|CON)-\d{2,3}\b")
_METRIC_LINE_RE = re.compile(
    r"(?:\$\s*\d+(?:\.\d+)?|\b\d+(?:\.\d+)?\s*(?:%|(?:ms|s|USD|RPS|QPS)\b))"
)
_METRIC_TAG_RE = re.compile(
    r"(?:\(Proposed\)|\(Estimated\)|\(Assumed\)|\(Target\)|\(Measured\)|"
    r"\(추정\)|\(가정\)|\(실측\)|BR-\d+|FR-\d+|NFR-\d+|CON-\d+|ASM-\d+)",
    re.IGNORECASE,
)
_WEASEL_WORD_RE = re.compile(
    r"\b(?:best[- ]effort|as needed|securely|properly|fast enough|"
    r"highly scalable|seamlessly)\b|적절히|빠르게|충분한|알아서",
    re.IGNORECASE,
)
_MD_LINK_RE = re.compile(r"!?\[[^\[\]]*\]\(")
_INLINE_CODE_RE = re.compile(r"`+[^`]*`+")
_FENCE_LINE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})(.*)$")
_MERMAID_DIAGRAM_RE = re.compile(
    r"^\s*(?:flowchart|sequenceDiagram|graph\s+(?:TD|TB|LR|RL|BT)|"
    r"stateDiagram(?:-v2)?|classDiagram|erDiagram|architecture-beta|"
    r"C4Context|C4Container|C4Component|block-beta)\b"
)
_PROHIBITION_RE = re.compile(
    r"(?:\bdo\s+not\s+(?:use|enable|allow|grant|set|permit|expose|log|"
    r"store|write|execute|configure)\b|"
    r"\bdon'?t\s+(?:use|enable|allow|grant|set|permit|expose|log|store)\b|"
    r"\bnever\s+(?:use|enable|allow|grant|set|permit|expose|log|store|"
    r"write|execute)\b|"
    r"\b(?:prohibit(?:ed|s|ing)?|forbid(?:den|s)?|disallow(?:ed|s)?|"
    r"ban(?:ned|s)?|must\s+not|shall\s+not|avoid\s+(?:using\s+)?)\b|"
    r"사용\s*금지|금지(?:함|한다|됨)?|허용하지\s*않|사용하지\s*않|"
    r"저장하지\s*않|비허용)",
    re.IGNORECASE,
)
_IGNORED_LINK_SCHEMES: tuple[str, ...] = (
    "http://",
    "https://",
    "mailto:",
    "tel:",
    "sms:",
    "ftp://",
    "ftps://",
    "javascript:",
    "data:",
    "gs://",
    "s3://",
    "#",
)


@dataclasses.dataclass(frozen=True)
class EvidenceMatch:
    """휴리스틱 패턴의 긍정 및 부정 문맥 매칭 결과."""

    positive_hits: tuple[str, ...]
    negated_hits: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class UpgradeAdvisory:
    """퇴역 또는 구형 Google Cloud 모델, SDK, 서비스 업그레이드 권고."""

    category: str
    detected: str
    recommended_upgrade: str
    locations: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class VersionedStackItem:
    """Tier-2 실시간 최신성 검증을 위해 추출한 버전 고정 스택 항목."""

    category: str
    reference: str
    locations: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class CheckResult:
    """단일 루브릭 점검 항목 채점 결과."""

    pillar: str
    suite: str
    check_id: str
    title: str
    status: str
    score: int
    max_score: int
    detail: str
    evidence: tuple[str, ...] = ()
    heuristic: bool = False


@dataclasses.dataclass(frozen=True)
class PillarSummary:
    """Google Cloud WAF 5대 기둥별 점수 집계."""

    pillar: str
    score: int
    max_score: int
    pass_count: int
    warn_count: int
    fail_count: int


@dataclasses.dataclass(frozen=True)
class BaselineDelta:
    """이전 JSON 리포트 대비 점수 및 FAIL/WARN 변화량."""

    baseline_score: int
    score_delta: int
    baseline_verdict: str
    resolved_fails: tuple[str, ...] = ()
    new_fails: tuple[str, ...] = ()
    resolved_warns: tuple[str, ...] = ()
    new_warns: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class ReadabilityMetrics:
    """가독성, 링크 무결성 및 모호어 분석 결과."""

    long_sentences: int
    weasel_word_count: int
    heading_skips: tuple[str, ...]
    long_sentence_locs: tuple[str, ...] = ()
    weasel_hits: tuple[str, ...] = ()
    heading_skip_locs: tuple[str, ...] = ()
    broken_links: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class EvaluationReport:
    """25개 항목 WAF 린터 종합 채점 리포트."""

    project_id: str
    source_desc: str
    profile: str
    is_dry_run: bool
    total_score: int
    max_score: int
    pass_count: int
    warn_count: int
    fail_count: int
    gate_verdict: str
    checks: tuple[CheckResult, ...]
    evaluated_at_utc: str
    pillar_summaries: tuple[PillarSummary, ...] = ()
    evaluated_files: tuple[str, ...] = ()
    upgrade_advisories: tuple[UpgradeAdvisory, ...] = ()
    versioned_stack_inventory: tuple[VersionedStackItem, ...] = ()
    baseline_delta: BaselineDelta | None = None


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
        description="Google Cloud Well-Architected Framework(WAF) 명세(*.md 전수 스캔) 정적 린터"
    )
    parser.add_argument(
        "-p",
        "--project",
        default=os.getenv("PROJECT_ID", ""),
        help="참고용 Google Cloud 프로젝트 ID (미입력 시 gcloud 활성 프로젝트 사용)",
    )
    parser.add_argument(
        "--path",
        default=os.getenv("SPEC_PATH", ""),
        help="평가할 마크다운 파일 또는 디렉터리 경로 (디렉터리 지정 시 하위 *.md 전수 스캔, 쉼표 복수 가능)",
    )
    parser.add_argument(
        "--profile",
        choices=["auto", "agent", "general"],
        default=os.getenv("WAF_PROFILE", "auto"),
        help="워크로드 프로파일: auto(AI/에이전트 자동 감지), agent, general",
    )
    parser.add_argument(
        "--deprecation-catalog",
        default=os.getenv("DEPRECATION_CATALOG", ""),
        help="기본 영구 종료 목록에 추가할 커스텀 퇴역 정책 JSON 파일 경로",
    )
    parser.add_argument(
        "--baseline",
        default=os.getenv("BASELINE_REPORT", ""),
        help="점수 및 FAIL/WARN 변화량을 비교할 이전 JSON 리포트 파일 경로",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="출력 형식 (markdown 또는 json)",
    )
    parser.add_argument(
        "--output",
        default="",
        help="리포트 저장 경로 (미지정 시 샘플 디렉터리의 report.md 저장)",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=80,
        help="PASS 게이트 통과 최소 점수 (0~100, 기본 80)",
    )
    parser.add_argument(
        "--fail-on-gate",
        action="store_true",
        help="게이트 판정이 HOLD일 때 종료 코드 2로 종료",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="내장 모의 아키텍처 명세(결함 포함 표본)로 루브릭 채점 시뮬레이션 실행",
    )
    parser.add_argument(
        "--config",
        action="store_true",
        default=False,
        help="사내 환경 대화형 설정 마법사 실행 및 .env 자동 저장",
    )
    return parser.parse_args()


def get_gcloud_config_value(key: str) -> str:
    """gcloud config get-value 결과를 반환한다."""
    try:
        res = subprocess.run(
            ["gcloud", "config", "get-value", key],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        val = res.stdout.strip()
        return "" if not val or "(unset)" in val else val
    except Exception:
        return ""


def resolve_project_id(cli_project: str, dry_run: bool) -> str:
    """계층형 폴백으로 프로젝트 ID를 확정한다."""
    if dry_run:
        return "sample-project-id"
    return cli_project or get_gcloud_config_value("project") or "sample-project-id"


def parse_path_list(raw_value: str) -> list[pathlib.Path]:
    """쉼표로 구분된 단일 또는 복수 파일/디렉터리 경로를 파싱한다."""
    return [pathlib.Path(os.path.expanduser(p.strip())) for p in raw_value.split(",") if p.strip()]


def _is_ignored_dir(dirname: str) -> bool:
    return dirname in IGNORED_DIRS or dirname.startswith(".")


def _safe_resolve(path: pathlib.Path) -> pathlib.Path | None:
    try:
        return path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        logging.warning("접근 불가능한 마크다운 경로 건너뜀 (%s): %s", path, exc)
        return None


def collect_markdown_files(paths: Sequence[pathlib.Path]) -> list[pathlib.Path]:
    """지정된 파일 및 디렉터리 하위 모든 마크다운(*.md) 파일을 전수 수집한다."""
    found: list[pathlib.Path] = []
    seen: set[pathlib.Path] = set()

    def _add(fp: pathlib.Path) -> None:
        resolved = _safe_resolve(fp)
        if resolved is None or not resolved.is_file():
            return
        if resolved not in seen:
            seen.add(resolved)
            found.append(fp)

    for p in paths:
        if not p.exists():
            continue
        if p.is_file():
            _add(p)
        elif p.is_dir():
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = sorted(d for d in dirnames if not _is_ignored_dir(d))
                for fname in sorted(filenames):
                    if fname.lower().endswith(".md") and fname.lower() not in IGNORED_MD_NAMES:
                        _add(pathlib.Path(dirpath) / fname)
    return found


def partition_markdown_files(
    md_files: Sequence[pathlib.Path],
) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """수집된 마크다운 파일을 요구 사항 문서(req)와 설계 명세 문서(spec)로 분류한다."""
    req_paths: list[pathlib.Path] = []
    spec_paths: list[pathlib.Path] = []
    for path in md_files:
        if _REQ_FILENAME_RE.search(path.stem):
            req_paths.append(path)
        else:
            spec_paths.append(path)
    if not spec_paths and req_paths:
        spec_paths = list(req_paths)
    return req_paths, spec_paths


def auto_detect_docs(cwd: pathlib.Path, base_dir: pathlib.Path) -> list[pathlib.Path]:
    """미지정 시 현재 디렉터리의 docs/ 또는 현재 디렉터리 하위 모든 *.md를 전수 수집한다."""
    docs_dir = cwd / "docs"
    if docs_dir.is_dir():
        found = collect_markdown_files([docs_dir])
        if found:
            return found
    found = collect_markdown_files([cwd])
    if found:
        return found
    return collect_markdown_files([base_dir / "docs"])


def run_config_mode(base_dir: pathlib.Path) -> None:
    """대화형 설정 마법사로 .env 파일을 생성한다."""
    print("=" * 72)
    print(f"[{SCENARIO_SLUG}] 대화형 환경 설정 마법사")
    print("=" * 72)
    default_proj = get_gcloud_config_value("project")
    proj_in = input(f"1. PROJECT_ID [{default_proj or '선택 사항'}]: ").strip() or default_proj

    default_dir = pathlib.Path.cwd() / "docs"
    spec_default = str(default_dir) if default_dir.is_dir() else ""
    spec_path = input(
        f"2. SPEC_PATH (평가할 파일 또는 디렉터리, 하위 *.md 전수 스캔) [{spec_default or '자동 탐색'}]: "
    ).strip() or spec_default

    env_lines = [
        f"PROJECT_ID={proj_in}",
        f"SPEC_PATH={spec_path}",
        "",
    ]
    env_path = base_dir / ".env"
    env_path.write_text("\n".join(env_lines), encoding="utf-8")
    print(f"\n[완료] 환경 설정이 저장되었다: {env_path.name}")


def detect_workload_profile(text: str, requested_profile: str = "auto") -> str:
    """워크로드 프로파일('agent' 또는 'general')을 판별한다."""
    if requested_profile in ("agent", "general"):
        return requested_profile
    if _AGENT_SIGNAL_RE.search(text):
        return "agent"
    return "general"


def get_mock_bundle() -> tuple[str, str, str]:
    """--dry-run 검증용 모의 BRD/SDD 표본을 반환한다 (일부 실무 결함 포함)."""
    mock_brd = "\n".join([
        "# Business Requirements: sample-corp AI Compliance Copilot",
        "- BR-01: Read-only agent analyzes customer claims without mutating ledgers.",
        "- BR-02: Enforce bidirectional PII masking before model inference.",
        "- BR-03: Separate deterministic payout service with HITL approval over $2,500.",
        "- BR-04: Maintain 5-year WORM audit logs and cost attribution labels.",
    ])
    mock_sdd = "\n".join([
        "# Solution Design Document: sample-corp AI Compliance Copilot",
        "## 1. Overview & Contradictions",
        "Resolves BR-01, BR-02, and BR-03 (BR-04 omitted from design trace).",
        "Contradiction C1 (Read-Only vs Auto-Refund) resolved via Split Control Plane.",
        "",
        "## 2. SLAs & Targets",
        "- End-to-end p95 latency <= 2.5s (Proposed).",
        "- Token cost under $0.12 per turn with 80% BigQuery scan reduction (Proposed).",
        "- Phase 1 MVP internal launch; Phase 2 external scale.",
        "",
        "## 3. Architecture & Guardrails",
        "```mermaid",
        "flowchart TB",
        "    User --> ModelArmor --> AgentEngine --> ExecutionService",
        "```",
        "- Agent Engine uses Read-Only identity (IAM Deny on DML); Execution Service enforces Idempotency and HITL Maker-Checker.",
        "- Bidirectional PII masking via Sensitive Data Protection and Model Armor (HTTP 403 block).",
        "- Security: CMEK (Cloud KMS), Secret Manager, VPC-SC perimeter, 5-year WORM Bucket Lock.",
        "- Reliability: Multi-region failover with RTO < 60s (Proposed), RPO = 0 (Proposed), exponential backoff.",
        "- Observability: Cloud Trace OpenTelemetry, structured JSON logging, CI/CD eval drift gate, managed-by/scenario/env/created-by label taxonomy.",
        "- Legacy reference note: Vertex AI Agent Builder using gemini-1.5-flash, google-generativeai SDK, and gcr.io/sample-corp/app:v1.",
    ])
    return mock_brd, mock_sdd, "내장 모의 명세 표본 (sample-corp)"


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")


def _strip_control_chars(text: str) -> str:
    normalized = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    cleaned = _CONTROL_CHARS_RE.sub("", normalized)
    return " ".join(cleaned.split())


def _format_loc(doc_name: str, lineno: int) -> str:
    return f"{doc_name}:{lineno}" if doc_name else f"line {lineno}"


def _format_snippet(doc_name: str, lineno: int, line: str) -> str:
    compact = _strip_control_chars(line)
    if len(compact) > 90:
        compact = f"{compact[:87]}..."
    return f"{_format_loc(doc_name, lineno)}: {compact}"


def _format_locations(locations: Sequence[str], max_items: int = 3) -> str:
    if not locations:
        return ""
    shown = list(locations[:max_items])
    extra = len(locations) - len(shown)
    if extra > 0:
        return f"{', '.join(shown)} (+{extra}건)"
    return ", ".join(shown)


def _iter_markdown_lines(content: str) -> Iterator[tuple[int, str, bool, bool, str]]:
    """CommonMark 코드 펜스 상태를 추적하며 줄 단위로 순회한다."""
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    for lineno, raw in enumerate(content.splitlines(), start=1):
        match = _FENCE_LINE_RE.match(raw)
        if match:
            marker, rest = match.group(1), match.group(2)
            char = marker[0]
            length = len(marker)
            if not fence_char:
                if char not in rest:
                    fence_char = char
                    fence_len = length
                    tokens = rest.strip().split()
                    fence_lang = tokens[0].lower() if tokens else ""
                    yield lineno, raw, True, True, fence_lang
                    continue
            else:
                if char == fence_char and length >= fence_len and not rest.strip():
                    prev_lang = fence_lang
                    fence_char = ""
                    fence_len = 0
                    fence_lang = ""
                    yield lineno, raw, True, True, prev_lang
                    continue
        yield lineno, raw, bool(fence_char), False, fence_lang


def _find_mermaid_diagram_evidence(docs: Sequence[tuple[str, str]]) -> tuple[str, ...]:
    hits: list[str] = []
    for doc_name, content in docs:
        in_mermaid = False
        has_header = False
        has_body = False
        header_snippet = ""
        for lineno, raw, in_code, is_fence, fence_lang in _iter_markdown_lines(content):
            if is_fence:
                if in_mermaid and has_header and has_body:
                    hits.append(header_snippet)
                    if len(hits) >= 2:
                        return tuple(hits)
                if in_code and fence_lang == "mermaid" and not in_mermaid:
                    in_mermaid = True
                    has_header = False
                    has_body = False
                    header_snippet = ""
                else:
                    in_mermaid = False
                continue
            if not in_mermaid:
                continue
            stripped = raw.strip()
            if not stripped or stripped.startswith("%%"):
                continue
            if not has_header:
                if _MERMAID_DIAGRAM_RE.match(stripped):
                    has_header = True
                    header_snippet = _format_snippet(doc_name, lineno, raw)
                    if "-->" in stripped or "->" in stripped or ";" in stripped:
                        has_body = True
            else:
                has_body = True
        if in_mermaid and has_header and has_body:
            hits.append(header_snippet)
            if len(hits) >= 2:
                return tuple(hits)
    return tuple(hits)


def find_evidence(
    docs: Sequence[tuple[str, str]],
    pattern: re.Pattern[str],
    skip_code: bool = False,
    max_hits: int = 2,
) -> EvidenceMatch:
    """긍정 및 부정 문맥 근거를 본문 우선으로 추출한다."""
    pos_body: list[str] = []
    pos_head: list[str] = []
    negated: list[str] = []
    for doc_name, content in docs:
        for lineno, raw, in_code, is_fence, _ in _iter_markdown_lines(content):
            if is_fence or (skip_code and in_code):
                continue
            if pattern.search(raw):
                stripped = raw.strip()
                snippet = _format_snippet(doc_name, lineno, raw)
                if _NEGATIVE_CONTEXT_RE.search(raw):
                    if len(negated) < max_hits:
                        negated.append(snippet)
                elif stripped.startswith("#"):
                    if len(pos_head) < max_hits:
                        pos_head.append(snippet)
                else:
                    if len(pos_body) < max_hits:
                        pos_body.append(snippet)
    positive = (pos_body + pos_head)[:max_hits]
    return EvidenceMatch(positive_hits=tuple(positive), negated_hits=tuple(negated))


def _find_unprohibited_loc(
    docs: Sequence[tuple[str, str]],
    pattern: re.Pattern[str],
    extra_guard_re: re.Pattern[str] | None = None,
) -> str:
    for doc_name, content in docs:
        for lineno, raw, in_code, _, _ in _iter_markdown_lines(content):
            if in_code or not pattern.search(raw):
                continue
            if _PROHIBITION_RE.search(raw):
                continue
            if extra_guard_re is not None and extra_guard_re.search(raw):
                continue
            return _format_loc(doc_name, lineno)
    return ""


def _evaluate_signal_check(
    docs: Sequence[tuple[str, str]],
    primary_re: re.Pattern[str],
    secondary_re: re.Pattern[str] | None,
    fail_status: str,
    pass_detail: str,
    negated_detail: str,
    missing_detail: str,
    skip_code: bool = True,
) -> tuple[str, str, tuple[str, ...]]:
    """부정 문맥 방어 로직을 포함한 1단계/2단계 휴리스틱 점검을 수행한다."""
    first = find_evidence(docs, primary_re, skip_code=skip_code)
    if secondary_re is None:
        if first.positive_hits:
            return "PASS", pass_detail, first.positive_hits
        if first.negated_hits:
            return "WARN", f"{negated_detail} ({first.negated_hits[0]})", first.negated_hits
        return fail_status, missing_detail, ()

    first_any = first.positive_hits or first.negated_hits
    if not first_any:
        return fail_status, missing_detail, ()

    second = find_evidence(docs, secondary_re, skip_code=skip_code)
    if first.positive_hits and second.positive_hits:
        merged: list[str] = []
        for hit in (first.positive_hits[0], second.positive_hits[0]):
            if hit not in merged:
                merged.append(hit)
        return "PASS", pass_detail, tuple(merged)

    second_any = second.positive_hits or second.negated_hits
    if second_any:
        neg_hits = tuple(dict.fromkeys([*first.negated_hits, *second.negated_hits]))
        sample = neg_hits[0] if neg_hits else first_any[0]
        return "WARN", f"{negated_detail} ({sample})", neg_hits or (sample,)
    return fail_status, missing_detail, ()


def detect_internal_contradictions(
    text: str,
    docs: Sequence[tuple[str, str]] | None = None,
) -> list[str]:
    """명세서 본문 내부의 5대 논리 모순을 교차 검출한다."""
    scan_docs = list(docs) if docs is not None else [("", text)]
    prose_lines: list[str] = []
    for _, content in scan_docs:
        for _, raw, in_code, _, _ in _iter_markdown_lines(content):
            if not in_code:
                prose_lines.append(raw)
    prose_text = "\n".join(prose_lines)
    prose_lower = prose_text.lower()
    contradictions: list[str] = []

    ro_re = re.compile(r"(?:Read-Only|읽기\s*전용|IAM Deny)", re.I)
    direct_dml_re = re.compile(
        r"(?:direct\s+(?:SQL|DML|INSERT|UPDATE|DELETE)|"
        r"agent\s+directly\s+(?:writes|executes\s+DML|updates)|"
        r"에이전트가\s*직접\s*(?:INSERT|UPDATE|DELETE|수정))",
        re.I,
    )
    split_exec_re = re.compile(r"(?:Split Control Plane|Execution Service|실행\s*서비스\s*분리|non-LLM)", re.I)
    if (
        ("read-only" in prose_lower or "읽기" in prose_lower or "iam deny" in prose_lower)
        and ro_re.search(prose_text)
        and not split_exec_re.search(prose_text)
    ):
        dml_loc = _find_unprohibited_loc(scan_docs, direct_dml_re)
        if dml_loc:
            contradictions.append(
                f"Read-Only 에이전트 경계와 직접 쓰기(DML) 동작이 실행 평면 분리 없이 충돌한다 ({dml_loc})."
            )

    pii_mask_re = re.compile(r"(?:PII\s*(?:masking|redaction|마스킹)|Sensitive Data Protection|비식별화)", re.I)
    raw_log_re = re.compile(r"(?:raw\s+prompt\s+log|unmasked\s+prompt|원문\s*프롬프트\s*저장|마스킹\s*없이\s*로깅)", re.I)
    if (
        "pii" in prose_lower or "sensitive data protection" in prose_lower or "비식별화" in prose_lower
    ) and pii_mask_re.search(prose_text):
        raw_loc = _find_unprohibited_loc(scan_docs, raw_log_re)
        if raw_loc:
            contradictions.append(f"PII 마스킹 정책과 비마스킹 원문 프롬프트 로깅이 충돌한다 ({raw_loc}).")

    sla_re = re.compile(r"(?:p95|E2E)[^\n]{0,30}?(?:<=|<|under|이내)\s*(\d+(?:\.\d+)?)\s*(?:s|초)\b", re.I)
    timeout_re = re.compile(r"(?:sync|동기)[^\n]{0,30}?timeout[^\n\d]{0,15}(\d+(?:\.\d+)?)\s*(?:s|초)\b", re.I)
    sla_match = sla_re.search(prose_text) if ("p95" in prose_lower or "e2e" in prose_lower) else None
    if sla_match:
        sla_val = float(sla_match.group(1))
        for doc_name, content in scan_docs:
            found_timeout = False
            for lineno, raw, in_code, _, _ in _iter_markdown_lines(content):
                if in_code or _PROHIBITION_RE.search(raw):
                    continue
                t_match = timeout_re.search(raw)
                if t_match and float(t_match.group(1)) > sla_val * 2:
                    t_loc = _format_loc(doc_name, lineno)
                    contradictions.append(
                        f"목표 SLA({sla_match.group(1)}s) 대비 동기 타임아웃({t_match.group(1)}s)이 2배를 초과한다 ({t_loc})."
                    )
                    found_timeout = True
                    break
            if found_timeout:
                break

    mrl_model_re = re.compile(r"text-multilingual-embedding-002", re.I)
    mrl_flag_re = re.compile(r"(?:MRL|Matryoshka|output_dimensionality)", re.I)
    mrl_warn_guard_re = re.compile(
        r"(?:does\s+not\s+support|not\s+support|unsupported|avoid|instead\s+of|"
        r"미지원|지원하지\s*않|대신|달리)",
        re.I,
    )
    if "text-multilingual-embedding-002" in prose_lower and mrl_flag_re.search(prose_text):
        unsafe_loc = _find_unprohibited_loc(scan_docs, mrl_model_re, extra_guard_re=mrl_warn_guard_re)
        if unsafe_loc:
            contradictions.append(
                f"text-multilingual-embedding-002는 MRL output_dimensionality를 지원하지 않으므로 "
                f"최신 GA Gemini 임베딩 모델로 전환해야 한다 ({unsafe_loc})."
            )

    private_net_re = re.compile(
        r"(?:VPC-SC|VPC Service Controls|\binternal[- ]only\b|\bprivate[- ]only\b|외부\s*접근\s*차단)",
        re.I,
    )
    public_access_re = re.compile(
        r"(?:\ballUsers\b|\ballAuthenticatedUsers\b|--allow-unauthenticated|\bpublic\s+anonymous\s+access\b)",
        re.I,
    )
    edge_broker_re = re.compile(
        r"(?:\bIAP\b|Identity-Aware Proxy|External\s+(?:HTTPS\s+)?Load\s+Balancer|Cloud Armor|\bDMZ\b)",
        re.I,
    )
    if (
        ("vpc-sc" in prose_lower or "vpc service controls" in prose_lower or "internal" in prose_lower or "private" in prose_lower or "외부" in prose_lower)
        and private_net_re.search(prose_text)
        and not edge_broker_re.search(prose_text)
    ):
        pub_loc = _find_unprohibited_loc(scan_docs, public_access_re)
        if pub_loc:
            contradictions.append(
                f"VPC-SC/내부 전용 네트워크 경계와 익명 공개 접근(allUsers/--allow-unauthenticated)이 "
                f"IAP/Cloud Armor 중개 없이 충돌한다 ({pub_loc})."
            )

    return contradictions


def _extract_markdown_links(cleaned: str) -> list[str]:
    if "](" not in cleaned or ")" not in cleaned:
        return []
    targets: list[str] = []
    n = len(cleaned)
    pos = 0
    for match in _MD_LINK_RE.finditer(cleaned):
        if match.start() < pos:
            continue
        i = match.end()
        while i < n and cleaned[i] in " \t":
            i += 1
        if i >= n:
            break
        if cleaned[i] == "<":
            end_angle = cleaned.find(">", i + 1)
            if end_angle != -1:
                close_paren = cleaned.find(")", end_angle + 1)
                if close_paren != -1:
                    targets.append(cleaned[i + 1 : end_angle].strip())
                    pos = close_paren + 1
            continue
        j = i
        depth = 0
        dest_end = -1
        close_idx = -1
        while j < n:
            ch = cleaned[j]
            if ch == "\\" and j + 1 < n:
                j += 2
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    dest_end = j
                    close_idx = j
                    break
                depth -= 1
            elif ch in " \t" and depth == 0:
                dest_end = j
                close_idx = cleaned.find(")", j)
                break
            j += 1
        if close_idx != -1 and dest_end > i:
            targets.append(cleaned[i:dest_end].strip())
            pos = close_idx + 1
    return targets


def _find_broken_relative_links(
    doc_name: str,
    lineno: int,
    raw_line: str,
    doc_path: pathlib.Path | None,
    target_root: pathlib.Path | None = None,
) -> list[str]:
    broken: list[str] = []
    cleaned = _INLINE_CODE_RE.sub("", raw_line)
    for target in _extract_markdown_links(cleaned):
        lower = target.lower()
        if lower.startswith("file:"):
            broken.append(f"비이식성 file:// 링크 ({_format_loc(doc_name, lineno)})")
            continue
        if (
            doc_path is None
            or not target
            or lower.startswith(_IGNORED_LINK_SCHEMES)
            or any(tok in target for tok in ("<", ">", "{", "}", "path/to/", "..."))
        ):
            continue
        clean_target = target.split("#", 1)[0].split("?", 1)[0]
        if not clean_target:
            continue
        unquoted = urllib.parse.unquote(clean_target)
        base = (target_root or doc_path.parent) if unquoted.startswith("/") else doc_path.parent
        rel = unquoted.lstrip("/") if unquoted.startswith("/") else unquoted
        if not rel:
            continue
        if not (base / rel).exists():
            broken.append(f"{clean_target} ({_format_loc(doc_name, lineno)})")
    return broken


def analyze_readability(
    sdd_text: str,
    docs: Sequence[tuple[str, str]] | None = None,
    doc_paths: dict[str, pathlib.Path] | None = None,
    target_root: pathlib.Path | None = None,
) -> ReadabilityMetrics:
    """문장 길이, 모호어, 헤딩 계층, 상대 경로 링크 무결성을 분석한다."""
    scan_docs = list(docs) if docs is not None else [("", sdd_text)]
    long_sentence_locs: list[str] = []
    weasel_hits: list[str] = []
    heading_skips: list[str] = []
    heading_skip_locs: list[str] = []
    broken_links: list[str] = []

    for doc_name, content in scan_docs:
        doc_path = doc_paths.get(doc_name) if doc_paths else None
        headings: list[tuple[int, int]] = []
        for lineno, raw, in_code, _, _ in _iter_markdown_lines(content):
            if in_code:
                continue
            stripped = raw.strip()
            if not stripped:
                continue
            broken_links.extend(
                _find_broken_relative_links(doc_name, lineno, raw, doc_path, target_root=target_root)
            )
            heading_match = re.fullmatch(r"(#{1,6})\s+.*", stripped)
            if heading_match:
                headings.append((len(heading_match.group(1)), lineno))
                continue
            if stripped.startswith("|") or stripped.startswith("<!--"):
                continue
            if len(stripped) > 200:
                long_sentence_locs.append(_format_loc(doc_name, lineno))
            for match in _WEASEL_WORD_RE.finditer(stripped):
                weasel_hits.append(f"'{match.group(0)}' ({_format_loc(doc_name, lineno)})")
        for (prev_h, _), (curr_h, curr_line) in zip(headings, headings[1:]):
            if curr_h - prev_h > 1:
                skip_tag = f"H{prev_h}->H{curr_h}"
                heading_skips.append(skip_tag)
                heading_skip_locs.append(f"{skip_tag} ({_format_loc(doc_name, curr_line)})")

    return ReadabilityMetrics(
        long_sentences=len(long_sentence_locs),
        weasel_word_count=len(weasel_hits),
        heading_skips=tuple(heading_skips),
        long_sentence_locs=tuple(long_sentence_locs),
        weasel_hits=tuple(weasel_hits),
        heading_skip_locs=tuple(heading_skip_locs),
        broken_links=tuple(broken_links),
    )


def find_pii_or_secret_locations(docs: Sequence[tuple[str, str]]) -> list[str]:
    """원문을 노출하지 않고 시크릿/토큰/개인 경로의 file:line 카테고리만 반환한다."""
    hits: list[str] = []
    for doc_name, content in docs:
        for lineno, raw in enumerate(content.splitlines(), start=1):
            for category, pattern in _SECRET_PATTERNS:
                if pattern.search(raw):
                    hits.append(f"{category} ({_format_loc(doc_name, lineno)})")
    return hits


def _strip_legacy_exempt_context(raw: str) -> str:
    lower = raw.lower()
    if "dataplex" not in lower and "dlp" not in lower and "datacatalog" not in lower:
        return raw
    return _LEGACY_EXEMPT_CONTEXT_RE.sub("", raw)


def find_legacy_product_name_locations(docs: Sequence[tuple[str, str]]) -> dict[str, list[str]]:
    """구형 Google Cloud 제품 명칭의 file:line 출현 위치를 매핑한다."""
    hits: dict[str, list[str]] = {}
    for doc_name, content in docs:
        for lineno, raw, in_code, _, _ in _iter_markdown_lines(content):
            if in_code:
                continue
            cleaned = _strip_legacy_exempt_context(raw)
            for match in _LEGACY_NAME_RE.finditer(cleaned):
                name = match.group(1)
                loc = _format_loc(doc_name, lineno)
                locs = hits.setdefault(name, [])
                if loc not in locs:
                    locs.append(loc)
    return dict(sorted(hits.items()))


def load_custom_deprecation_rules(catalog_path: pathlib.Path) -> tuple[DeprecationRule, ...]:
    """사용자 정의 JSON 퇴역 정책 카탈로그를 적재한다."""
    expanded = pathlib.Path(os.path.expanduser(str(catalog_path)))
    payload = json.loads(expanded.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, list):
        raise ValueError("커스텀 퇴역 카탈로그 JSON은 리스트 형태여야 한다.")
    rules: list[DeprecationRule] = []
    for idx, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"커스텀 퇴역 카탈로그 #{idx} 항목은 JSON 객체여야 한다.")
        raw_pattern = str(item.get("pattern", "")).strip()
        raw_label = str(item.get("detected_label", "")).strip()
        if not raw_pattern or not raw_label:
            raise ValueError(f"커스텀 퇴역 카탈로그 #{idx} 항목에 pattern 및 detected_label이 필요하다.")
        rules.append(
            DeprecationRule(
                pattern=re.compile(raw_pattern, re.I),
                category=str(item.get("category", "Custom Policy")).strip(),
                detected_label=raw_label,
                recommended_upgrade=str(
                    item.get("recommended_upgrade", "최신 공식 Google Cloud 권장 옵션으로 업그레이드한다.")
                ).strip(),
            )
        )
    return tuple(rules)


def find_deprecated_gcp_stack(
    text: str,
    docs: Sequence[tuple[str, str]] | None = None,
    extra_rules: Sequence[DeprecationRule] = (),
) -> list[UpgradeAdvisory]:
    """영구 종료 및 커스텀 퇴역 스택 참조를 탐지한다."""
    scan_docs = list(docs) if docs is not None else [("", text)]
    active_rules = (*PERMANENT_RETIREMENT_RULES, *extra_rules)
    advisories: list[UpgradeAdvisory] = []
    seen: set[str] = set()
    for rule in active_rules:
        if rule.detected_label in seen:
            continue
        locs: list[str] = []
        for doc_name, content in scan_docs:
            for lineno, raw in enumerate(content.splitlines(), start=1):
                cleaned = _strip_legacy_exempt_context(raw)
                if rule.pattern.search(cleaned):
                    loc = _format_loc(doc_name, lineno)
                    if loc not in locs:
                        locs.append(loc)
        if locs:
            seen.add(rule.detected_label)
            advisories.append(
                UpgradeAdvisory(
                    category=rule.category,
                    detected=rule.detected_label,
                    recommended_upgrade=rule.recommended_upgrade,
                    locations=tuple(locs),
                )
            )
    return advisories


def extract_versioned_gcp_stack(
    text: str,
    docs: Sequence[tuple[str, str]] | None = None,
) -> list[VersionedStackItem]:
    """문서 내 버전 고정 모델, SDK, 서비스 세대를 범용 추출한다."""
    scan_docs = list(docs) if docs is not None else [("", text)]
    buckets: dict[tuple[str, str], tuple[str, list[str]]] = {}
    for category, pattern, require_digit in _VERSIONED_STACK_PATTERNS:
        for doc_name, content in scan_docs:
            for lineno, raw in enumerate(content.splitlines(), start=1):
                for match in pattern.finditer(raw):
                    token = match.group(0).strip()
                    if require_digit and not any(ch.isdigit() for ch in token):
                        continue
                    key = (category, token.lower())
                    loc = _format_loc(doc_name, lineno)
                    if key not in buckets:
                        buckets[key] = (token, [loc])
                    elif loc not in buckets[key][1]:
                        buckets[key][1].append(loc)
    return [
        VersionedStackItem(category=cat, reference=ref, locations=tuple(locs))
        for (cat, _), (ref, locs) in sorted(buckets.items())
    ]


def _collect_req_id_locations(docs: Sequence[tuple[str, str]]) -> dict[str, list[str]]:
    locs: dict[str, list[str]] = {}
    for doc_name, content in docs:
        for lineno, raw in enumerate(content.splitlines(), start=1):
            for rid in _REQ_ID_RE.findall(raw):
                loc = _format_loc(doc_name, lineno)
                entries = locs.setdefault(rid, [])
                if loc not in entries:
                    entries.append(loc)
    return locs


def _find_untagged_metric_locations(docs: Sequence[tuple[str, str]]) -> tuple[int, list[str]]:
    total = 0
    untagged: list[str] = []
    for doc_name, content in docs:
        for lineno, raw, in_code, _, _ in _iter_markdown_lines(content):
            if in_code:
                continue
            stripped = raw.strip()
            if _METRIC_LINE_RE.search(stripped):
                total += 1
                if not _METRIC_TAG_RE.search(stripped):
                    untagged.append(_format_loc(doc_name, lineno))
    return total, untagged


def evaluate_rubric(
    brd_text: str,
    sdd_text: str,
    docs: Sequence[tuple[str, str]] | None = None,
    req_docs: Sequence[tuple[str, str]] | None = None,
    spec_docs: Sequence[tuple[str, str]] | None = None,
    profile: str = "auto",
    doc_paths: dict[str, pathlib.Path] | None = None,
    extra_deprecation_rules: Sequence[DeprecationRule] = (),
    target_root: pathlib.Path | None = None,
) -> list[CheckResult]:
    """Google Cloud WAF 5대 기둥 기준 25개 항목(100점 만점)을 채점한다."""
    results: list[CheckResult] = []
    combined = f"{brd_text}\n{sdd_text}"
    effective_profile = detect_workload_profile(combined, profile)

    eff_req_docs = list(req_docs) if req_docs is not None else ([("req", brd_text)] if brd_text.strip() else [])
    eff_spec_docs = list(spec_docs) if spec_docs is not None else ([("spec", sdd_text)] if sdd_text.strip() else [])
    scan_docs = list(docs) if docs is not None else [*eff_req_docs, *eff_spec_docs]

    def add_check(
        pillar: str,
        suite: str,
        check_id: str,
        title: str,
        status: str,
        detail: str,
        evidence: tuple[str, ...] = (),
        heuristic: bool = False,
    ) -> None:
        score = 4 if status == "PASS" else (2 if status == "WARN" else 0)
        results.append(
            CheckResult(
                pillar=pillar,
                suite=suite,
                check_id=check_id,
                title=title,
                status=status,
                score=score,
                max_score=4,
                detail=detail,
                evidence=evidence,
                heuristic=heuristic,
            )
        )

    p_ops = "Operational Excellence"
    p_sec = "Security, Privacy & Compliance"
    p_rel = "Reliability"
    p_cost = "Cost Optimization"
    p_perf = "Performance Optimization"

    # 1. 자율성 경계 및 성공 기준 (R-01 ~ R-04)
    s1 = "1. 자율성 경계 및 성공 기준"
    req_id_locs = _collect_req_id_locations(eff_req_docs)
    spec_id_locs = _collect_req_id_locations(eff_spec_docs)
    brd_ids = sorted(req_id_locs.keys())
    sdd_ids = sorted(spec_id_locs.keys())
    missing_ids = [rid for rid in brd_ids if rid not in spec_id_locs]
    req_prefixes = {rid.split("-", 1)[0] for rid in brd_ids}
    phantom_ids = (
        [rid for rid in sdd_ids if rid not in req_id_locs and rid.split("-", 1)[0] in req_prefixes]
        if brd_ids
        else []
    )
    same_req_and_spec = bool(eff_req_docs) and set(eff_req_docs) == set(eff_spec_docs)

    if same_req_and_spec and brd_ids:
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "WARN", "별도 설계 명세서가 없어 요구 사항 문서 단독으로 평가되었다.")
    elif brd_ids and not missing_ids and not phantom_ids:
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "PASS", f"전체 {len(brd_ids)}개 요구 사항 ID가 유령 ID 없이 교차 참조됨")
    elif brd_ids and missing_ids:
        missing_fmt = [f"{rid} ({req_id_locs[rid][0]})" for rid in missing_ids[:5]]
        detail = f"설계에 누락된 고아 요구 사항 ID 존재: {', '.join(missing_fmt)}"
        if phantom_ids:
            phantom_fmt = [f"{rid} ({spec_id_locs[rid][0]})" for rid in phantom_ids[:3]]
            detail += f"; 미정의 유령 ID 존재: {', '.join(phantom_fmt)}"
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "FAIL", detail)
    elif brd_ids and phantom_ids:
        phantom_fmt = [f"{rid} ({spec_id_locs[rid][0]})" for rid in phantom_ids[:5]]
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "WARN", f"요구 사항 ID는 모두 추적되었으나 미정의 유령 ID 존재: {', '.join(phantom_fmt)}")
    elif sdd_ids:
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "PASS", f"인라인 요구 사항 ID {len(sdd_ids)}건 추적 확인")
    else:
        add_check(p_ops, s1, "R-01", "요구 사항 ID 교차 참조 완전성", "WARN", "표준 요구 사항 ID(BR-01, FR-01, NFR-01, CON-01) 체계가 확인되지 않는다.")

    if effective_profile == "agent":
        r02_title = "읽기 전용 Agent와 실행 평면 분리"
        r02_re = re.compile(r"(?<![A-Za-z0-9_])(?:Read-Only|IAM Deny|Split Control Plane|Execution Service)(?![A-Za-z0-9_])|읽기\s*전용|실행\s*서비스\s*분리", re.I)
        r02_pass = "읽기 전용 에이전트 권한과 상태 변경 실행 평면 분리 확인"
        r02_neg = "읽기 전용/실행 평면 분리가 제외 또는 추후 검토 문맥으로만 언급됨"
        r02_miss = "에이전트 읽기 전용 경계 또는 실행 서비스 분리가 누락되었다."
    else:
        r02_title = "최소 권한 IAM 및 제어/데이터 평면 분리"
        r02_re = re.compile(r"(?<![A-Za-z0-9_])(?:Least[- ]Privilege|IAM Deny|Service Accounts?|Workload Identity|RBAC|Read-Only)(?![A-Za-z0-9_])|최소\s*권한|서비스\s*계정|권한\s*분리", re.I)
        r02_pass = "최소 권한 IAM 또는 제어/데이터 평면 분리 확인"
        r02_neg = "최소 권한 IAM이 제외 또는 추후 검토 문맥으로만 언급됨"
        r02_miss = "최소 권한 IAM, Workload Identity 또는 역할 경계가 누락되었다."
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r02_re, None, "FAIL", r02_pass, r02_neg, r02_miss)
    add_check(p_sec, s1, "R-02", r02_title, st, dt, evidence=ev, heuristic=True)

    r03_re = re.compile(r"(?<![A-Za-z0-9_])(?:HITL|Human-in-the-Loop|Maker-Checker|approval gates?|change\s+approval)(?![A-Za-z0-9_])|사람\s*승인|수동\s*승인|승인\s*게이트", re.I)
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r03_re, None, "WARN", "HITL / Maker-Checker 승인 게이트 명시됨", "승인 게이트가 제외 또는 추후 검토 문맥으로만 언급됨", "고위험 작업 대상 HITL 승인 경계가 명시되지 않았다.")
    add_check(p_sec, s1, "R-03", "고위험 작업 HITL 승인 게이트", st, dt, evidence=ev, heuristic=True)

    total_metrics, untagged_locs = _find_untagged_metric_locations(eff_spec_docs)
    if total_metrics == 0:
        add_check(p_ops, s1, "R-04", "SLA/비용 수치 근거 및 (Proposed) 태깅", "WARN", "측정 가능한 정량적 성공 기준이 확인되지 않는다.")
    elif not untagged_locs:
        add_check(p_ops, s1, "R-04", "SLA/비용 수치 근거 및 (Proposed) 태깅", "PASS", f"정량 수치 {total_metrics}건 모두 출처 ID 또는 (Proposed) 태깅 완료")
    else:
        add_check(p_ops, s1, "R-04", "SLA/비용 수치 근거 및 (Proposed) 태깅", "WARN", f"정량 수치 {total_metrics}건 중 {len(untagged_locs)}건 태깅 누락: {_format_locations(untagged_locs, 5)}", evidence=tuple(untagged_locs[:5]))

    # 2. Agent 토폴로지, 컴퓨트 및 계약 (R-05 ~ R-07)
    s2 = "2. 토폴로지, 컴퓨트 및 계약"
    r05_re = re.compile(r"(?<![A-Za-z0-9_])(?:Agent Engine|Agent Platform|Cloud Run|GKE|ADK|Vertex AI|BigQuery|Cloud Functions|Spanner|Compute Engine|Dataflow|Dataproc|Cloud SQL|AlloyDB|Pub/Sub)(?![A-Za-z0-9_])", re.I)
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r05_re, None, "WARN", "Google Cloud 런타임 및 토폴로지 정의됨", "호스팅 런타임이 제외/추후 검토 문맥으로만 언급됨", "호스팅 런타임 및 컴포넌트 배치가 불명확하다.")
    add_check(p_perf, s2, "R-05", "컴퓨트 런타임 및 토폴로지 명시", st, dt, evidence=ev, heuristic=True)

    if effective_profile == "agent":
        r06_title = "도구 계약(Schema) 및 상태/메모리 경계"
        r06_primary = re.compile(r"\b(?:Tools?|MCP|Function\s+Calling|RAG|Vector\s+Search|Memory|Sessions?|Checkpointer|Knowledge\s+Catalog)\b|도구|세션|메모리|체크포인터", re.I)
        r06_secondary = re.compile(r"\b(?:Schemas?|Contracts?|Interfaces?|JSON\s+Schema|Pydantic|OpenAPI|TTL|Timeout|Max\s+Turns|Boundar(?:y|ies)|Isolation|Allowlist|Error\s+(?:Code|Handling)|Rate\s+Limit|Scop(?:e|ing)|Retention)\b|스키마|규약|계약|인터페이스|경계|격리|만료|제한|오류\s*처리", re.I)
        r06_pass = "도구/메모리/RAG 컴포넌트 및 명시적 스키마, TTL, 경계 규약 확인"
        r06_miss = "도구 입출력 스키마, 오류 규약 또는 세션/메모리 TTL 경계 설계가 부족하다."
    else:
        r06_title = "API/데이터 계약 및 상태 경계"
        r06_primary = re.compile(r"\b(?:APIs?|Endpoints?|Storage|Spanner|Cloud\s+SQL|BigQuery|Pub/Sub|Firestore|AlloyDB|Knowledge\s+Catalog|gRPC|REST)\b|데이터베이스|스토리지", re.I)
        r06_secondary = re.compile(r"\b(?:Schemas?|Contracts?|Interfaces?|OpenAPI|Protobuf|Avro|DDL|Boundar(?:y|ies)|State|Isolation|SLA|Versioning|Retention|TTL)\b|스키마|규약|계약|인터페이스|경계|상태|버전", re.I)
        r06_pass = "API/데이터 인터페이스 및 명시적 스키마/상태 경계 정의됨"
        r06_miss = "명시적 API/데이터 스키마 규약 또는 상태 경계 설계가 부족하다."
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r06_primary, r06_secondary, "WARN", r06_pass, "계약/상태 경계가 제외/추후 검토 문맥으로만 언급됨", r06_miss)
    add_check(p_perf, s2, "R-06", r06_title, st, dt, evidence=ev, heuristic=True)

    mermaid_ev = _find_mermaid_diagram_evidence(eff_spec_docs)
    add_check(p_ops, s2, "R-07", "아키텍처 시각화(Mermaid 다이어그램)", "PASS" if mermaid_ev else "WARN", "Mermaid 아키텍처 또는 시퀀스 다이어그램 포함됨" if mermaid_ev else "설계 문서 내 Mermaid 다이어그램이 누락되었다.", evidence=mermaid_ev)

    # 3. SAIF 보안, 프라이버시 및 컴플라이언스 (R-08 ~ R-11)
    s3 = "3. SAIF 보안, 프라이버시 및 컴플라이언스"
    if effective_profile == "agent":
        r08_title = "양방향(Ingress+Egress) PII 마스킹"
        bi_dir = r"(?:bidirectional|양방향|ingress[^\n]{0,30}egress)"
        pii_tok = r"(?:\bPII\b|masking|redaction|Sensitive Data Protection|마스킹|비식별)"
        r08_re = re.compile(rf"(?:{bi_dir}[^\n]{{0,60}}{pii_tok}|{pii_tok}[^\n]{{0,60}}{bi_dir})", re.I)
        r08_pass = "입출력 양방향 PII 비식별화 통제 확인"
        r08_miss = "입출력 양방향 PII 마스킹 설계가 누락되었다."
    else:
        r08_title = "데이터 보호, 분류 및 PII 거버넌스"
        r08_re = re.compile(r"(?<![A-Za-z0-9_])(?:Sensitive Data Protection|PII|masking|redaction|data\s+classification|column[- ]level|row[- ]level)(?![A-Za-z0-9_])|비식별|마스킹|데이터\s*분류|개인정보", re.I)
        r08_pass = "데이터 보호, 분류 및 PII 거버넌스 통제 확인"
        r08_miss = "데이터 보호, 분류 또는 PII 거버넌스 설계가 누락되었다."
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r08_re, None, "FAIL", r08_pass, "PII/데이터 보호가 제외/추후 검토 문맥으로만 언급됨", r08_miss)
    add_check(p_sec, s3, "R-08", r08_title, st, dt, evidence=ev, heuristic=True)

    if effective_profile == "agent":
        r09_title = "적대적 입력 및 프롬프트 인젝션 방어"
        r09_re = re.compile(r"(?:Model Armor|Adversarial|Off-corpus|HTTP 403|prompt injection|프롬프트\s*인젝션)", re.I)
        r09_pass = "Model Armor 또는 범위 외 입력 차단 게이트 명시됨"
        r09_miss = "Model Armor 또는 프롬프트 인젝션 방어 통제가 부족하다."
    else:
        r09_title = "엣지, API 및 남용 방어 (Cloud Armor / IAP)"
        r09_re = re.compile(r"(?:Cloud Armor|\bIAP\b|Identity-Aware Proxy|DDoS|rate[- ]limit|API Gateway|Apigee|Model Armor|방화벽|속도\s*제한)", re.I)
        r09_pass = "엣지/API 보호(Cloud Armor, IAP, 속도 제한) 정의됨"
        r09_miss = "Cloud Armor, IAP 또는 속도 제한 방어 통제가 부족하다."
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r09_re, None, "WARN", r09_pass, "방어 통제가 제외/추후 검토 문맥으로만 언급됨", r09_miss)
    add_check(p_sec, s3, "R-09", r09_title, st, dt, evidence=ev, heuristic=True)

    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:CMEK|Cloud KMS)(?![A-Za-z0-9_])", re.I),
        re.compile(r"(?<![A-Za-z0-9_])(?:Secret Manager|VPC-SC|VPC Service Controls)(?![A-Za-z0-9_])", re.I),
        "WARN",
        "CMEK, Secret Manager 또는 VPC-SC 경계 통제 확인",
        "암호화/네트워크 경계가 제외/추후 검토 문맥으로만 언급됨",
        "CMEK(Cloud KMS), Secret Manager, VPC-SC 중 일부 보안 통제가 누락되었다.",
    )
    add_check(p_sec, s3, "R-10", "암호화(CMEK), 시크릿 및 네트워크 경계", st, dt, evidence=ev, heuristic=True)

    pii_locs = find_pii_or_secret_locations(scan_docs)
    add_check(
        p_sec,
        s3,
        "R-11",
        "설계서 내 PII 및 시크릿 미노출",
        "FAIL" if pii_locs else "PASS",
        f"시크릿 또는 로컬 경로 패턴 검출: {_format_locations(pii_locs, 5)}" if pii_locs else "민감 시크릿 및 로컬 홈 경로 노출 없음",
        evidence=tuple(pii_locs[:5]),
    )

    # 4. 신뢰성, 회복 탄력성 및 상태 무결성 (R-12 ~ R-14)
    s4 = "4. 신뢰성 및 상태 무결성"
    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:RTO|RPO|Multi[- ]region|multi[- ]zone|failover)(?![A-Za-z0-9_])|멀티\s*리전|다중\s*존", re.I),
        None,
        "WARN",
        "다중 리전/존 및 RTO/RPO 복구 기준 명시",
        "장애 조치/RTO/RPO가 제외/추후 검토 문맥으로만 언급됨",
        "RTO/RPO 또는 다중 영역 장애 조치 기준이 명시되지 않았다.",
    )
    add_check(p_rel, s4, "R-12", "다중 영역 가용성 및 RTO/RPO 기준", st, dt, evidence=ev, heuristic=True)

    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"\b(?:Idempotency|idempotent)\b|멱등성|분산\s*잠금|중복\s*(?:실행\s*)?방지", re.I),
        None,
        "WARN",
        "재시도 및 중복 실행 방어용 멱등성 잠금 명시됨",
        "멱등성이 제외/추후 검토 문맥으로만 언급됨",
        "비동기 재시도 시 중복 실행 방어용 멱등성 설계가 누락되었다.",
    )
    add_check(p_rel, s4, "R-13", "상태 변경 멱등성(Idempotency) 보장", st, dt, evidence=ev, heuristic=True)

    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"\b(?:fallback|timeout|circuit\s*breaker|backoff|retry|degrad\w*|dead[- ]letter|DLQ)\b|폴백|타임아웃|서킷\s*브레이커|백오프|재시도|장애\s*대응", re.I),
        None,
        "FAIL",
        "타임아웃, 백오프 또는 예외 폴백 경로 정의됨",
        "타임아웃/백오프/폴백이 제외/추후 검토 문맥으로만 언급됨",
        "장애 시 폴백, 백오프 또는 타임아웃 예외 처리 설계가 누락되었다.",
    )
    add_check(p_rel, s4, "R-14", "타임아웃, 백오프 및 예외 폴백 경로", st, dt, evidence=ev, heuristic=True)

    # 5. 관측성, 감사 추적 및 FinOps (R-15 ~ R-17)
    s5 = "5. 관측성, 감사 및 FinOps"
    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:OpenTelemetry|Cloud Trace|JSON logging|Cloud Logging|Cloud Monitoring)(?![A-Za-z0-9_])|구조화\s*로깅", re.I),
        re.compile(r"(?<![A-Za-z0-9_])(?:CI/CD|drift|regressions?|evals?|evaluation\s+(?:gate|pipeline|suite|harness|benchmark|dataset)|SLOs?|alert(?:s|ing)?)(?![A-Za-z0-9_])|회귀", re.I),
        "WARN",
        "트레이싱/구조화 로깅 및 평가 회귀 게이트 포함",
        "관측성/평가 게이트가 제외/추후 검토 문맥으로만 언급됨",
        "OpenTelemetry 관측성 또는 Eval 회귀 게이트가 부족하다.",
    )
    add_check(p_ops, s5, "R-15", "OpenTelemetry 관측성 및 Eval CI/CD 게이트", st, dt, evidence=ev, heuristic=True)

    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:WORM|Bucket Lock|Access Approval|immutable\s+audit)(?![A-Za-z0-9_])|불변\s*감사", re.I),
        None,
        "WARN",
        "WORM 감사 로그 보존 정책 포함",
        "불변 감사 로그가 제외/추후 검토 문맥으로만 언급됨",
        "감사 로그 불변 보존(WORM / Bucket Lock) 명시가 없다.",
    )
    add_check(p_sec, s5, "R-16", "불변 감사 로그 보존 (WORM / Bucket Lock)", st, dt, evidence=ev, heuristic=True)

    r17_keys = (
        re.compile(r"(?<![A-Za-z0-9_-])managed-by(?![A-Za-z0-9_-])", re.I),
        re.compile(r"(?<![A-Za-z0-9_-])scenario(?![A-Za-z0-9_-])", re.I),
        re.compile(r"(?<![A-Za-z0-9_-])env(?![A-Za-z0-9_-])", re.I),
        re.compile(r"(?<![A-Za-z0-9_-])created-by(?![A-Za-z0-9_-])", re.I),
    )
    r17_ev: tuple[str, ...] = ()
    has_all_keys = True
    for idx, pat in enumerate(r17_keys):
        m = find_evidence(eff_spec_docs, pat, skip_code=True)
        if not m.positive_hits:
            has_all_keys = False
            break
        if idx == 0:
            r17_ev = m.positive_hits
    if has_all_keys:
        add_check(p_cost, s5, "R-17", "FinOps 4대 표준 리소스 라벨링", "PASS", "4대 표준 리소스 라벨(managed-by, scenario, env, created-by) 명시됨", evidence=r17_ev, heuristic=True)
    else:
        st, dt, ev = _evaluate_signal_check(
            eff_spec_docs,
            re.compile(r"(?<![A-Za-z0-9_-])(?:label\s*taxonomy|cost[- ]attribution|cost[- ]center|resource\s+labels|managed-by)(?![A-Za-z0-9_-])|리소스\s*라벨(?:링)?|비용\s*(?:귀속|할당|라벨)", re.I),
            None,
            "FAIL",
            "표준 리소스 라벨링 또는 비용 할당 택소노미 명시됨",
            "FinOps 라벨링이 제외/추후 검토 문맥으로만 언급됨",
            "4대 표준 리소스 라벨(managed-by, scenario, env, created-by) 명시가 누락되었다.",
        )
        add_check(p_cost, s5, "R-17", "FinOps 4대 표준 리소스 라벨링", st, dt, evidence=ev, heuristic=True)

    # 6. 지연 시간 최적화 및 토큰/비용 경제성 (R-18 ~ R-19)
    s6 = "6. 지연 시간 최적화 및 비용 경제성"
    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:latency|TTFT|p95|p99)(?![A-Za-z0-9_])|레이턴시", re.I),
        None,
        "WARN",
        "종단간 p95 또는 TTFT 레이턴시 목표 명시됨",
        "레이턴시 목표가 제외/추후 검토 문맥으로만 언급됨",
        "p95 또는 TTFT 지연 시간 목표가 명시되지 않았다.",
    )
    add_check(p_perf, s6, "R-18", "종단간 지연(p95/TTFT) 및 스트리밍 목표", st, dt, evidence=ev, heuristic=True)

    if effective_profile == "agent":
        r19_title = "토큰/스캔 비용 상한 및 캐싱 전략"
        r19_re = re.compile(r"SELECT \*|\b(?:scan(?:ning)?|cach(?:e|ing)|TTL|budget|quota|tokens?)\b|캐시|예산|쿼터", re.I)
        r19_pass = "토큰 상한, 캐시 TTL 또는 스캔 절감 전략 명시됨"
        r19_miss = "토큰 소모 상한, 캐싱 또는 스캔 비용 제어 설계가 부족하다."
    else:
        r19_title = "컴퓨트/스캔 비용 상한 및 캐싱 전략"
        r19_re = re.compile(r"SELECT \*|\b(?:scan(?:ning)?|cach(?:e|ing)|TTL|budget|quota|autoscaling|CUD|committed\s+use|lifecycle|partition\w*|cluster(?:ing)?)\b|캐시|예산|쿼터|오토스케일링|파티셔닝", re.I)
        r19_pass = "컴퓨트/스캔 비용 상한, 파티셔닝 또는 캐싱 전략 명시됨"
        r19_miss = "컴퓨트/스캔 비용 상한 또는 캐싱 전략이 부족하다."
    st, dt, ev = _evaluate_signal_check(eff_spec_docs, r19_re, None, "WARN", r19_pass, "비용 상한/캐싱이 제외/추후 검토 문맥으로만 언급됨", r19_miss)
    add_check(p_cost, s6, "R-19", r19_title, st, dt, evidence=ev, heuristic=True)

    # 7. ADR, 논리 모순 교차 검증 및 가독성 (R-20 ~ R-25)
    s7 = "7. ADR, 모순 교차 검증 및 명세 위생"
    st, dt, ev = _evaluate_signal_check(
        scan_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:Contradictions?|Trade[- ]offs?|ADRs?|Decision\s+Gates?|C\d+|DG-\d+)(?![A-Za-z0-9_])|모순|트레이드오프", re.I),
        None,
        "WARN",
        "아키텍처 트레이드오프(ADR) 또는 모순 해소 기록 포함",
        "ADR/트레이드오프가 제외/추후 검토 문맥으로만 언급됨",
        "대안 트레이드오프(ADR) 및 원시 자료 모순 해소 기록이 누락되었다.",
    )
    add_check(p_ops, s7, "R-20", "모순 해소, ADR 및 트레이드오프 근거화", st, dt, evidence=ev, heuristic=True)

    st, dt, ev = _evaluate_signal_check(
        eff_spec_docs,
        re.compile(r"(?<![A-Za-z0-9_])(?:Phase\s*1|MVP)(?![A-Za-z0-9_])|1단계", re.I),
        re.compile(r"(?<![A-Za-z0-9_])(?:Phase\s*2|Scale|Scaling)(?![A-Za-z0-9_])|2단계", re.I),
        "WARN",
        "MVP(Phase 1)와 확장 단계(Phase 2) 범위가 명시 분리됨",
        "단계적 출시 범위가 제외/추후 검토 문맥으로만 언급됨",
        "Phase 1(MVP)과 Phase 2(확장) 범위 분리가 명시되지 않았다.",
    )
    add_check(p_ops, s7, "R-21", "단계적 출시 범위 분리 (MVP vs Scale)", st, dt, evidence=ev, heuristic=True)

    contradictions = detect_internal_contradictions(combined, docs=scan_docs)
    add_check(
        p_rel,
        s7,
        "R-22",
        "명세 내부 논리 모순 교차 검출",
        "FAIL" if contradictions else "PASS",
        " / ".join(contradictions) if contradictions else "Read-Only 경계, PII 로깅, SLA-타임아웃, MRL 및 VPC-SC 간 내부 모순 없음",
        evidence=tuple(contradictions[:5]),
    )

    readability = analyze_readability(sdd_text, docs=eff_spec_docs, doc_paths=doc_paths, target_root=target_root)
    r23_warn = readability.long_sentences > 3 or bool(readability.heading_skips) or bool(readability.broken_links)
    if r23_warn:
        r23_parts: list[str] = []
        if readability.long_sentences > 3:
            r23_parts.append(f"200자 초과 장문 {readability.long_sentences}건 ({_format_locations(readability.long_sentence_locs, 3)})")
        if readability.heading_skip_locs:
            r23_parts.append(f"헤딩 건너뛰기: {_format_locations(readability.heading_skip_locs, 3)}")
        if readability.broken_links:
            r23_parts.append(f"깨진/비이식성 링크: {_format_locations(readability.broken_links, 3)}")
        r23_detail = "; ".join(r23_parts)
        r23_ev = tuple([*readability.broken_links[:3], *readability.heading_skip_locs[:2], *readability.long_sentence_locs[:3]][:5])
    else:
        r23_detail = "문장 호흡이 간결하고 헤딩 계층(H1->H2->H3) 및 상대 링크가 일관됨"
        r23_ev = ()
    add_check(p_ops, s7, "R-23", "가독성, 헤딩 계층 및 링크 무결성", "WARN" if r23_warn else "PASS", r23_detail, evidence=r23_ev)

    add_check(
        p_ops,
        s7,
        "R-24",
        "명확성: 검증 불가 모호어(Weasel Words) 배제",
        "WARN" if readability.weasel_word_count > 0 else "PASS",
        f"모호한 표현 {readability.weasel_word_count}건 검출: {_format_locations(readability.weasel_hits, 4)}" if readability.weasel_word_count > 0 else "검증 불가능한 모호한 형용, 부사 미사용",
        evidence=readability.weasel_hits[:5],
    )

    legacy_loc_map = find_legacy_product_name_locations(scan_docs)
    upgrade_advisories = find_deprecated_gcp_stack(combined, docs=scan_docs, extra_rules=extra_deprecation_rules)
    if legacy_loc_map or upgrade_advisories:
        r25_parts: list[str] = []
        r25_ev_list: list[str] = []
        if legacy_loc_map:
            fmt_legacy = [f"{name} ({_format_locations(locs, 3)})" for name, locs in legacy_loc_map.items()]
            r25_parts.append(f"구형 제품 명칭: {', '.join(fmt_legacy)}")
            r25_ev_list.extend(fmt_legacy[:3])
        if upgrade_advisories:
            fmt_dep = [f"{adv.detected} ({_format_locations(adv.locations, 2)})" for adv in upgrade_advisories]
            r25_parts.append(f"퇴역/구형 스택: {', '.join(fmt_dep)}")
            r25_ev_list.extend(fmt_dep[:3])
        r25_status = "FAIL"
        r25_detail = "; ".join(r25_parts)
        r25_ev = tuple(r25_ev_list[:5])
    else:
        r25_status = "PASS"
        r25_detail = "최신 Google Cloud 정규 명칭, AI 모델, SDK 및 서비스 세대 기준 충족"
        r25_ev = ()
    add_check(p_ops, s7, "R-25", "Google Cloud 정규 명칭 및 최신 스택 준수", r25_status, r25_detail, evidence=r25_ev)

    return results


def summarize_pillars(checks: Sequence[CheckResult]) -> tuple[PillarSummary, ...]:
    summaries: list[PillarSummary] = []
    for pillar in WAF_PILLARS:
        group = [c for c in checks if c.pillar == pillar]
        if not group:
            continue
        summaries.append(
            PillarSummary(
                pillar=pillar,
                score=sum(c.score for c in group),
                max_score=sum(c.max_score for c in group),
                pass_count=sum(1 for c in group if c.status == "PASS"),
                warn_count=sum(1 for c in group if c.status == "WARN"),
                fail_count=sum(1 for c in group if c.status == "FAIL"),
            )
        )
    return tuple(summaries)


def compute_baseline_delta(current_score: int, checks: Sequence[CheckResult], baseline_path: pathlib.Path) -> BaselineDelta:
    payload = json.loads(pathlib.Path(os.path.expanduser(str(baseline_path))).read_text(encoding="utf-8-sig"))
    base_score = int(payload.get("total_score", 0))
    base_verdict = str(payload.get("gate_verdict", "UNKNOWN"))
    base_checks = {c["check_id"]: c["status"] for c in payload.get("checks", []) if "check_id" in c and "status" in c}
    curr_checks = {c.check_id: c.status for c in checks}
    return BaselineDelta(
        baseline_score=base_score,
        score_delta=current_score - base_score,
        baseline_verdict=base_verdict,
        resolved_fails=tuple(sorted(k for k, v in base_checks.items() if v == "FAIL" and curr_checks.get(k) != "FAIL")),
        new_fails=tuple(sorted(k for k, v in curr_checks.items() if v == "FAIL" and base_checks.get(k) != "FAIL")),
        resolved_warns=tuple(sorted(k for k, v in base_checks.items() if v == "WARN" and curr_checks.get(k) == "PASS")),
        new_warns=tuple(sorted(k for k, v in curr_checks.items() if v == "WARN" and base_checks.get(k) == "PASS")),
    )


def _escape_md_cell(text: str) -> str:
    return _strip_control_chars(text).replace("|", "&#124;")


def generate_markdown_report(report: EvaluationReport) -> str:
    """평가 결과를 표준 Markdown 리포트로 렌더링한다."""
    mode = "DRY-RUN (모의 명세 시뮬레이션)" if report.is_dry_run else "LIVE (로컬 명세 감사)"
    verdict_desc = "PASS (구현 착수 가능)" if report.gate_verdict == "PASS" else "HOLD (보완 후 재평가 권장)"
    score_line = (
        f"- **종합 점수**: **{report.total_score} / {report.max_score}점** "
        f"(`PASS` {report.pass_count}건, `WARN` {report.warn_count}건, `FAIL` {report.fail_count}건) -> **{verdict_desc}**"
    )
    if report.baseline_delta is not None:
        d = report.baseline_delta
        sign = "+" if d.score_delta >= 0 else ""
        score_line += f" (기준선 `{d.baseline_score}`점 대비 **{sign}{d.score_delta}점**)"

    lines: list[str] = [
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
        "> 본 리포트는 Google LLC 참조용 샘플 린터의 출력 결과다.",
        "",
        "# Google Cloud Well-Architected Framework(WAF) 명세 린터 리포트",
        "",
        f"- **평가 일시**: {report.evaluated_at_utc}",
        f"- **실행 모드**: `{mode}`",
        f"- **워크로드 프로파일**: `{report.profile}`",
        f"- **참고 프로젝트**: `{report.project_id}`",
        f"- **평가 대상**: {_escape_md_cell(report.source_desc)}",
        score_line,
    ]

    if report.baseline_delta is not None:
        d = report.baseline_delta
        delta_parts: list[str] = []
        if d.resolved_fails:
            delta_parts.append(f"해소된 FAIL: {', '.join(d.resolved_fails)}")
        if d.new_fails:
            delta_parts.append(f"신규 FAIL: {', '.join(d.new_fails)}")
        if d.resolved_warns:
            delta_parts.append(f"해소된 WARN: {', '.join(d.resolved_warns)}")
        if d.new_warns:
            delta_parts.append(f"신규 WARN: {', '.join(d.new_warns)}")
        if delta_parts:
            lines.append(f"- **기준선 델타**: {'; '.join(delta_parts)}")

    lines.extend([
        "",
        "---",
        "",
        "## 1. Google Cloud WAF 5대 기둥별 요약",
        "",
        "| WAF 기둥 | 점수 | PASS | WARN | FAIL |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ])
    for ps in report.pillar_summaries:
        lines.append(f"| {ps.pillar} | {ps.score}/{ps.max_score} | {ps.pass_count} | {ps.warn_count} | {ps.fail_count} |")

    lines.extend([
        "",
        "---",
        "",
        "## 2. 25개 항목 루브릭 채점 결과",
        "",
        "| WAF 기둥 | ID | 점검 항목 | 상태 | 배점 | 평가 상세 |",
        "| :--- | :---: | :--- | :---: | :---: | :--- |",
    ])
    for c in report.checks:
        lines.append(
            f"| {c.pillar} | `{c.check_id}` | {_escape_md_cell(c.title)} | `{c.status}` | {c.score}/{c.max_score} | {_escape_md_cell(c.detail)} |"
        )

    lines.extend(["", "---", "", "## 3. 우선 보완 처방 (Action Items)", ""])
    actionable = [c for c in report.checks if c.status in ("FAIL", "WARN")]
    if not actionable:
        lines.append("- 모든 실전 루브릭 항목을 충족하여 즉시 구현 단계로 이행할 수 있다.")
    else:
        for item in sorted(actionable, key=lambda c: 0 if c.status == "FAIL" else 1):
            lines.append(f"- **`[{item.status}] {item.check_id} ({item.title})`**: {_strip_control_chars(item.detail)}")

    if report.upgrade_advisories or report.versioned_stack_inventory:
        lines.extend([
            "",
            "---",
            "",
            "## 4. Google Cloud 최신화 및 버전 고정 스택 인벤토리",
            "",
            "### 4.1 확정 퇴역 및 구형 스택 (Tier-1 정적 검출)",
            "",
        ])
        if report.upgrade_advisories:
            lines.extend([
                "| 구분 | 검출 항목 | 위치 | 권장 업그레이드 |",
                "| :--- | :--- | :--- | :--- |",
            ])
            for adv in report.upgrade_advisories:
                lines.append(
                    f"| {adv.category} | `{adv.detected}` | `{_format_locations(adv.locations, 5) or '-'}` | {_escape_md_cell(adv.recommended_upgrade)} |"
                )
        else:
            lines.append("- 검출된 영구 퇴역 항목 없음.")

    if report.versioned_stack_inventory:
        lines.extend([
            "",
            "### 4.2 Extracted Versioned Stack Inventory (Tier-2 실시간 최신성 검증 대상)",
            "",
            "문서 내 버전이 고정된 모델, SDK, 서비스 세대 목록이다. 최신 Google Cloud 공식 문서 및 릴리즈 노트로 유효성을 검증한다:",
            "",
            "| 구분 | 버전 고정 참조 | 위치 |",
            "| :--- | :--- | :--- |",
        ])
        for item in report.versioned_stack_inventory:
            lines.append(f"| {item.category} | `{item.reference}` | `{_format_locations(item.locations, 5) or '-'}` |")

    heuristic_passes = [c for c in report.checks if c.heuristic and c.status == "PASS" and c.evidence]
    if heuristic_passes:
        lines.extend([
            "",
            "---",
            "",
            "## 5. Tier-2 의미 검증용 근거 줄 (Evidence Sample)",
            "",
            "휴리스틱 `PASS` 항목이 단순 언급이 아닌 실제 설계 약정인지 아래 `file:line` 근거를 검토한다:",
            "",
        ])
        for item in heuristic_passes:
            lines.append(f"- **`{item.check_id}` ({item.title})**: `{item.evidence[0].replace('`', chr(39))}`")

    lines.extend([
        "",
        "---",
        "",
        "## 6. 사내 거버넌스 4대 필수 표준 라벨링 및 참고 문서",
        "",
        f"- **표준 라벨 규약**: `--labels={STANDARD_LABELS}`",
        "- Google Cloud Architecture Framework ( https://cloud.google.com/architecture/framework )",
        "- Google Cloud Security Best Practices ( https://cloud.google.com/security/best-practices )",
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

    if not 0 <= args.min_score <= 100:
        print(f"[오류] --min-score는 0~100 사이 정수여야 한다: {args.min_score}", file=sys.stderr)
        sys.exit(1)

    project_id = resolve_project_id(args.project, args.dry_run)
    extra_rules: tuple[DeprecationRule, ...] = ()
    if args.deprecation_catalog:
        extra_rules = load_custom_deprecation_rules(pathlib.Path(args.deprecation_catalog))

    doc_paths: dict[str, pathlib.Path] | None = None
    target_root: pathlib.Path | None = None
    evaluated_files: list[str] = []

    if args.dry_run:
        print("[모의 실행] 내장 모의 아키텍처 명세(결함 포함 표본)로 루브릭 평가를 시뮬레이션한다...", flush=True)
        brd_text, sdd_text, source_desc = get_mock_bundle()
        req_units = [("sample-BRD.md", brd_text)]
        spec_units = [("sample-SDD.md", sdd_text)]
        doc_units = [*req_units, *spec_units]
        evaluated_files = ["sample-BRD.md", "sample-SDD.md"]
    else:
        md_files = (
            collect_markdown_files(parse_path_list(args.path))
            if args.path
            else auto_detect_docs(pathlib.Path.cwd(), base_dir)
        )
        if not md_files:
            print(
                "[오류] 평가할 마크다운(*.md) 문서를 찾을 수 없다. --path 파일 또는 디렉터리 경로를 지정한다.",
                file=sys.stderr,
            )
            sys.exit(1)
        target_root = pathlib.Path.cwd().resolve()
        req_files, spec_files = partition_markdown_files(md_files)
        doc_paths = {}
        req_units = []
        spec_units = []
        doc_units = []
        seen_resolved: set[pathlib.Path] = set()

        def _label(fp: pathlib.Path) -> str:
            try:
                return fp.resolve().relative_to(target_root).as_posix()
            except ValueError:
                return fp.name

        for fp in req_files:
            lbl = _label(fp)
            content = fp.read_text(encoding="utf-8-sig")
            req_units.append((lbl, content))
            doc_paths[lbl] = fp
            if fp.resolve() not in seen_resolved:
                seen_resolved.add(fp.resolve())
                doc_units.append((lbl, content))
                evaluated_files.append(lbl)
        for fp in spec_files:
            lbl = _label(fp)
            content = fp.read_text(encoding="utf-8-sig")
            spec_units.append((lbl, content))
            doc_paths[lbl] = fp
            if fp.resolve() not in seen_resolved:
                seen_resolved.add(fp.resolve())
                doc_units.append((lbl, content))
                evaluated_files.append(lbl)

        brd_text = "\n\n".join(c for _, c in req_units)
        sdd_text = "\n\n".join(c for _, c in spec_units)
        label_preview = "+".join(p.name for p in md_files[:5]) + (f"+외{len(md_files) - 5}건" if len(md_files) > 5 else "")
        source_desc = f"문서 {len(md_files)}건 ({label_preview})"

    print("[1/2] WAF 5대 기둥 25개 항목 루브릭 정적 감사 수행 중...", flush=True)
    combined_text = f"{brd_text}\n{sdd_text}"
    effective_profile = detect_workload_profile(combined_text, args.profile)
    checks = tuple(
        evaluate_rubric(
            brd_text,
            sdd_text,
            docs=doc_units,
            req_docs=req_units,
            spec_docs=spec_units,
            profile=effective_profile,
            doc_paths=doc_paths,
            extra_deprecation_rules=extra_rules,
            target_root=target_root,
        )
    )
    advisories = tuple(find_deprecated_gcp_stack(combined_text, docs=doc_units, extra_rules=extra_rules))
    versioned_inventory = tuple(extract_versioned_gcp_stack(combined_text, docs=doc_units))
    total_score = sum(c.score for c in checks)
    max_score = sum(c.max_score for c in checks)
    fail_count = sum(1 for c in checks if c.status == "FAIL")
    warn_count = sum(1 for c in checks if c.status == "WARN")
    pass_count = len(checks) - fail_count - warn_count
    gate_verdict = "PASS" if fail_count == 0 and total_score >= args.min_score else "HOLD"
    now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    delta = compute_baseline_delta(total_score, checks, pathlib.Path(args.baseline)) if args.baseline else None

    report = EvaluationReport(
        project_id=project_id,
        source_desc=source_desc,
        profile=effective_profile,
        is_dry_run=args.dry_run,
        total_score=total_score,
        max_score=max_score,
        pass_count=pass_count,
        warn_count=warn_count,
        fail_count=fail_count,
        gate_verdict=gate_verdict,
        checks=checks,
        evaluated_at_utc=now_str,
        pillar_summaries=summarize_pillars(checks),
        evaluated_files=tuple(evaluated_files),
        upgrade_advisories=advisories,
        versioned_stack_inventory=versioned_inventory,
        baseline_delta=delta,
    )

    print("[2/2] 평가 리포트 생성 및 요약 출력 중...", flush=True)
    rendered = (
        json.dumps(dataclasses.asdict(report), indent=2, allow_nan=False, ensure_ascii=False)
        if args.format == "json"
        else generate_markdown_report(report)
    )
    out_path = pathlib.Path(os.path.expanduser(args.output)) if args.output else (base_dir / "report.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")

    print("=" * 72)
    print("Google Cloud Well-Architected Framework(WAF) 명세 린터 결과")
    print("=" * 72)
    print(f"- 참고 프로젝트: {project_id}")
    print(f"- 워크로드 프로파일: {effective_profile}")
    print(f"- 평가 대상: {source_desc}")
    print(f"- 종합 점수: {total_score} / {max_score}점 (PASS {pass_count}건, WARN {warn_count}건, FAIL {fail_count}건) -> {gate_verdict}")
    print("-" * 72)
    print(f"[완료] 상세 평가 리포트가 저장되었다: {out_path}")

    if args.fail_on_gate and gate_verdict != "PASS":
        sys.exit(2)


if __name__ == "__main__":
    main()
