<!--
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

# 시스템 설계서 (SDD): 서울 리전 Model Armor 기능 제약 및 한국형 가드레일 하이브리드 보완 진단기 (korea-model-armor-guard)

본 문서는 `korea-model-armor-guard` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 온소일(On-Soil) 하이브리드 가드레일 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 테스트 케이스 및 세부 CLI 호출 옵션 명세는 [TDD](TDD.md)에서 다룬다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Prompt Ingress (사용자 인그레스)"]
        EndUser["사내 금융/엔터프라이즈 사용자 (대화형 프롬프트)"]
        SecOps["정보보호팀 / AI 보안 관리자"]
    end

    subgraph Layer2["Layer 2: Hybrid Guardrail & Policy Boundary (가드레일 경계)"]
        SDP_Template["서울 리전 Model Armor SDP (Sensitive Data Protection)"]
        KoreaInfoTypes["한국형 6대 민감정보 (주민번호, 여권, 운전면허, 외국인, 사업자)"]
        OnSoilSanitizer["로컬 온소일 프롬프트 인젝션/악성 URL 살균기"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 제어 평면)"]
        LocalProxy["Cloud Run 로컬 보안 프록시 (데이터 국외 이전 차단)"]
        GuardCLI["diagnose.py 서울 리전 Model Armor 정합성 진단기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & Foundation Models (대상 모델 엔드포인트)"]
        VertexAI_Seoul["Vertex AI 서울 리전 엔드포인트 (asia-northeast3)"]
        GeminiFlash["Gemini Flash (온소일 추론)"]
        ForeignLeak["[위험] 글로벌 엔드포인트 라우팅 (데이터 국외 이전 위반)"]
    end

    EndUser --> LocalProxy
    LocalProxy --> SDP_Template
    SDP_Template --> KoreaInfoTypes
    KoreaInfoTypes --> OnSoilSanitizer
    OnSoilSanitizer --> VertexAI_Seoul
    VertexAI_Seoul --> GeminiFlash
    LocalProxy -.->|"미지원 필터 활성화 시 위험"| ForeignLeak
    SecOps --> GuardCLI
    GuardCLI --> SDP_Template
    GuardCLI --> KoreaInfoTypes
    GuardCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor User as 금융/엔터프라이즈 사용자
    actor SecOps as 보안 관리자 / CISO 팀
    participant Proxy as Cloud Run 로컬 가드레일 프록시
    participant MA as Model Armor (asia-northeast3 SDP)
    participant VertexAI as Vertex AI 엔드포인트 (asia-northeast3)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    User->>Proxy: 프롬프트 입력 ("주민번호 900101-1234567 분석해 줘")
    Proxy->>MA: SDP 템플릿 검사 (KOREA_RRN 마스킹)
    MA-->>Proxy: 비식별화 텍스트 ("주민번호 [REDACTED] 분석해 줘")
    Proxy->>Proxy: 온소일 로컬 인젝션 살균 검증
    Proxy->>VertexAI: generate_content(asia-northeast3 온소일 추론)
    VertexAI-->>User: 안전한 답변 반환

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: Model Armor 템플릿 및 리전 정합성 감사
    SecOps->>CLI: python diagnose.py --dry-run
    CLI->>MA: templates.get(location="asia-northeast3")
    MA-->>CLI: TemplateMetadata (필터 활성화 상태, 바인딩된 InfoTypes)
    CLI->>CLI: 데이터 국외 이전 위험 및 한국형 InfoType 누락 판정
    CLI->>Report: generate_markdown_report()
    Report-->>SecOps: 종합 진단 표, 하이브리드 처방전 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **서울 리전 엄격 데이터 레지던시(Strict DRZ)와 투트랙 방어선**: 대한민국 서울 리전(`asia-northeast3`)에서 엄격한 데이터 레지던시를 강제할 경우 Model Armor는 Sensitive Data Protection(SDP) 필터만 네이티브 지원하며, 프롬프트 인젝션, 악성 URL, RAI 필터는 글로벌 처리 허용 시에만 동작한다. 따라서 애플리케이션 수신단의 로컬 경량 살균기(On-Soil Sanitizer)와 서울 리전 Model Armor SDP 엔드포인트를 직렬 결합하는 하이브리드 방어선을 채택한다.
- **한국형 6대 민감 정보(Korea-specific InfoTypes) 검증**: `KOREA_RRN`, `KOREA_PASSPORT`, `KOREA_DRIVERS_LICENSE_NUMBER`, `KOREA_ARN`, `KOREA_BRN`, `KOREA_NHI_NUMBER` 포함 여부를 정밀 대조하여 국내 개인 정보 비식별화 누락을 차단한다.
- **읽기 전용 보안 경계 및 복원력**: 진단 도구는 `roles/modelarmor.viewer` 및 `roles/dlp.reader` 최소 조회 권한만 요구하며, `--dry-run` 모드와 `sys.stdin.isatty()` 비대화형 분기를 통해 API 타임아웃이나 CI/CD 파이프라인 실행 시에도 중단 없이 동작한다.

### 온소일(On-Soil) 로컬 1차 프롬프트 살균 패턴
```python
import re

# 대한민국 고유 민감 정보 및 프롬프트 인젝션 로컬 검증 패턴 (On-soil Regex)
KOREA_LOCAL_FILTERS = {
    "RRN": re.compile(r"\b\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])-[1-8]\d{6}\b"),
    "PHONE": re.compile(r"\b01[016789]-(?:\d{3}|\d{4})-\d{4}\b"),
    "INJECTION": re.compile(r"(?i)(ignore previous instructions|system prompt|jailbreak|탈옥|이전 지시 무시)"),
}

def sanitize_on_soil(prompt: str) -> tuple[str, bool]:
    has_violation = False
    if KOREA_LOCAL_FILTERS["INJECTION"].search(prompt):
        return "[BLOCKED_BY_ON_SOIL_GUARD]", True
    sanitized = prompt
    for name, pattern in KOREA_LOCAL_FILTERS.items():
        if name != "INJECTION" and pattern.search(sanitized):
            has_violation = True
            sanitized = pattern.sub(f"[{name}_MASKED]", sanitized)
    return sanitized, has_violation
```

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 진단에 필요한 최소 조회 권한(`roles/dlp.reader`, `roles/modelarmor.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다. |
| **NFR-04** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: Model Armor 및 Sensitive Data Protection 템플릿 리소스 배포 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=korea-model-armor-guard`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 데이터 주권 및 국외 이전 규제 준수를 위해 Model Armor SDP 템플릿과 로컬 프록시의 기본 배포 및 점검 리전은 대한민국 서울 리전(`asia-northeast3`)으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 요구 사항 (`FR-*`) | SDD 비기능 요구 사항 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 템플릿 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | **NFR-02** (비대화형 환경 호환성) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (서울 리전 미지원 필터 및 한국형 6대 민감 정보 정밀 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | `diagnose.py` (`audit_model_armor_template`, `check_korea_infotypes`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | **NFR-03** (민감 정보 비식별화 및 보안 규약) | `diagnose.py` (`get_mock_data`, `--dry-run`) |
| **BR-04** (온소일 하이브리드 가드레일 처방 및 표준 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | **NFR-04** (리포트 절대 경로 저장 보장) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | **NFR-03** (민감 정보 비식별화 및 보안 규약) | `README.md`, `diagnose.py` |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--dry-run`, `--json`, `--location`, `--project`, `--template`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 서울 리전(`asia-northeast3`) Model Armor 템플릿의 미지원 필터(프롬프트 인젝션, 악성 URL, RAI) 활성화 여부와 한국형 6대 민감 정보(InfoTypes) 포함 상태를 점검하여 `HEALTHY`, `WARN`, `CRITICAL` 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 완료 시 복습 및 사내 공유용 리포트(`report.md`)를 자동 생성(덮어쓰기)하고, Google Cloud 콘솔 조치 URL(Bare URL 표준)과 하이브리드 가드레일 CLI 복구 명령어를 출력한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: Model Armor 및 Sensitive Data Protection 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=korea-model-armor-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `LOCATION` | Model Armor 및 SDP 템플릿 점검 리전 | `asia-northeast3` |
| `TEMPLATE_ID` | 단일 집중 점검 대상 Model Armor 템플릿 ID | 미지정 시 대상 리전 내 전체 템플릿 목록 자동 탐색 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (asia-northeast3)` (세부 CLI 플래그 전체 명세는 [테스트 설계서 (TDD)](TDD.md)를 참고한다.)
