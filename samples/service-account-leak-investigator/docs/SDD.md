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

# 시스템 설계서 (SDD): 서비스 계정 유출 긴급 대응 및 감사 로그 역추적기 (service-account-leak-investigator)

본 문서는 `service-account-leak-investigator` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 침해 포렌식 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-06`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: External Threats & Ingress (키 유출 및 외부 침해 의심)"]
        direction TB
        LeakedKey["유출된 영구 JSON 키<br/>(GitHub, 외부 협업 채널 노출)"]
        Adversary["외부 공격자 / 비인가 호출 시도"]
        Adversary --> LeakedKey
    end

    subgraph Layer2["Layer 2: Identity & Security Boundary (서비스 계정 및 WIF 통제 경계)"]
        direction TB
        IAMControl["Cloud IAM 제어 평면"]
        WIFBridge["Workload Identity Federation (WIF)<br/>(임시 OIDC 토큰 발급)"]
        KeyPolicy["조직 정책: SA 키 발급 차단<br/>(constraints/iam.disableServiceAccountKeyCreation)"]
        IAMControl --- KeyPolicy
        IAMControl --- WIFBridge
    end

    subgraph Layer3["Layer 3: Diagnostic & Incident Response Engine (침해 감사 및 긴급 대응)"]
        direction TB
        Investigator["service-account-leak-investigator<br/>(diagnose.py)"]
        AuditLogParser["Cloud Audit Logs 역추적기<br/>(최근 7일간 권한 상승, 데이터 탈취 쿼리)"]
        KeyDisabler["긴급 키 비활성화 및 삭제기<br/>(gcloud iam service-accounts keys disable/delete)"]
        AuditLogParser --> Investigator
        Investigator --> KeyDisabler
    end

    subgraph Layer4["Layer 4: Target Backend & Critical Assets (핵심 클라우드 자산)"]
        direction TB
        StorageBucket["Cloud Storage (기밀 데이터 버킷)"]
        BQDataset["BigQuery (민감 분석 데이터)"]
        IAMAdmin["Cloud Resource Manager / IAM Roles"]
    end

    LeakedKey -.->|"비인가 API 호출 시도"| IAMControl
    IAMControl --> StorageBucket
    IAMControl --> BQDataset
    IAMControl --> IAMAdmin

    IAMControl -.->|"활동 로그 기록"| AuditLogParser
    KeyDisabler ==>|"위험 키 즉시 차단"| IAMControl
    WIFBridge ==>|"키리스(Keyless) 인증 전환"| IAMControl
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SecOps as 보안 엔지니어 / SecOps
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant IAMAPI as Cloud IAM API (키 목록 조회)
    participant AuditAPI as Cloud Logging API (감사 로그 쿼리)
    participant Analyzer as 위험 행위 분석 엔진
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 유출 의심 서비스 계정 키 상태 및 활동 감사
    SecOps->>CLI: python diagnose.py -p $PROJECT_ID -s $SA_EMAIL -d 7
    CLI->>IAMAPI: gcloud iam service-accounts keys list
    IAMAPI-->>CLI: 활성 사용자 관리 키 목록 반환
    CLI->>AuditAPI: gcloud logging read (protoPayload.authenticationInfo.principalEmail, 7일)
    AuditAPI-->>CLI: 감사 로그 이벤트 데이터 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 위험 활동 역추적 및 긴급 대응 처방 도출
    CLI->>Analyzer: evaluate_risk(keys, audit_events)
    Analyzer->>Analyzer: 고위험 API(Storage 조회, IAM 권한 변경) 필터링 및 악용 정황 판정
    Analyzer-->>CLI: 위험 등급별 활동 분석 결과
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 덮어쓰기 완료
    CLI-->>SecOps: 활성 키 목록, 위험 감사 로그 및 긴급 키 삭제/WIF 전환 명령어 브리핑
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **비파괴적 포렌식 선행 및 2단계 격리**: 유출 키를 즉시 삭제할 경우 연계된 프로덕션 서비스가 중단될 수 있으므로, 먼저 Cloud IAM 활성 사용자 관리 키 현황과 최근 N일간 Cloud Audit Logs(`SetIamPolicy`, Cloud Storage 대량 조회, BigQuery 데이터 추출 등)의 출발지 IP 및 호출 메서드를 타임라인으로 재구성한 뒤, `keys disable` 임시 차단 후 `keys delete` 영구 삭제 및 Workload Identity Federation(WIF) 전환 명령어를 제시한다.
- **최소 조회 권한 경계**: 진단 스크립트는 `roles/logging.viewer` 및 `roles/iam.securityReviewer` 읽기 전용 권한만 요구하며, 키 비활성화 및 IAM 바인딩 제거는 보안 담당자가 검증 후 직접 실행하도록 실행 경계를 분리한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 모의 침해 타임라인(HIGH 3건, MEDIUM 1건, LOW 1건)을 즉시 시뮬레이션하며, `sys.stdin.isatty()` 검증으로 CI/CD 자동화 환경에서 안전하게 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 읽기 권한(`roles/iam.securityReviewer`, `roles/logging.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID, 키 원문, 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 서비스 계정 대체 인프라 및 Workload Identity Federation(WIF) 연동 리소스 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=service-account-leak-investigator`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 침해 대응 후 신규 구성되는 WIF 연계 리소스 및 감사 로그 아카이브 버킷의 기본 배포 리전은 대한민국 서울 리전(`asia-northeast3`)을 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조사 대상 계정 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_args`, `detect_project_id`) |
| **BR-02** (활성 키 및 Cloud Audit Logs 고위험 행위 역추적) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`get_sa_keys`, `get_audit_logs`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (긴급 키 비활성화/삭제 및 WIF 전환 가이드 제공) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`print_report`, `build_markdown_report`) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`), `report.md` |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 조사 대상 계정 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (활성 키 및 Cloud Audit Logs 고위험 행위 역추적) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) |
| **BR-04** (긴급 키 비활성화/삭제 및 WIF 전환 가이드 제공) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--days`, `--dry-run`, `--project`, `--service-accounts`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 계정을 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 대상 서비스 계정의 활성 사용자 관리 키 목록과 Cloud Audit Logs 호출 이력(출발지 IP, 서비스, 메서드)을 분석해 `HIGH`, `MEDIUM`, `LOW` 위험 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 포렌식 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 URL(Bare URL 표준)과 위험 키 비활성화, 삭제 및 WIF 전환 명령어를 출력한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 실행 시 터미널 출력과 동일한 활성 키 현황, 위험 활동 타임라인 및 대응 처방을 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-06: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-06`
- **구현 상세**: 서비스 계정 대체 인프라 및 WIF 연동 리소스 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=service-account-leak-investigator`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 침해 조사 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `COMPROMISED_SA_EMAILS` | 조사 대상 서비스 계정 이메일 목록 (콤마 구분) | 미지정 시 프로젝트 내 사용자 관리 키 보유 계정 자동 탐지 |
| `LOOKBACK_DAYS` | 감사 로그 역추적 조회 기간(일) | `7` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (days=7)`
