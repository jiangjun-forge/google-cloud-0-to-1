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

# 시스템 설계서 (SDD): GCP 조직 정책(Organization Policy) 위반 감사 역추적 및 복구 (org-policy-resolver)

본 문서는 `org-policy-resolver` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 감사 로그 역추적 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-06`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Admin Interaction (자원 생성 및 정책 변경 요청)"]
        direction TB
        AdminUser["클라우드 관리자 / 배포 파이프라인<br/>(terraform, gcloud, console)"]
        ResourceRequest["자원 생성/변경 시도<br/>(VM External IP, SA Key, Public Bucket)"]
        AdminUser --> ResourceRequest
    end

    subgraph Layer2["Layer 2: Policy & Security Boundary (조직 정책 제약 조건 통제)"]
        direction TB
        OrgPolicyEngine["GCP Organization Policy Engine"]
        ConstraintsList["핵심 제약 조건 규칙<br/>(constraints/iam.disableServiceAccountKeyCreation<br/>constraints/compute.vmExternalIpAccess<br/>constraints/storage.publicAccessPrevention)"]
        OrgPolicyEngine --- ConstraintsList
    end

    subgraph Layer3["Layer 3: Diagnostic & Audit Runtime (감사 로그 역추적 엔진)"]
        direction TB
        CloudAuditLogs["Cloud Logging (Activity Audit Logs)<br/>(cloudaudit.googleapis.com/activity, code 9)"]
        ResolverEngine["org-policy-resolver<br/>(diagnose.py)"]
        RemediationGen["원클릭 gcloud 복구/우회 명령어 생성기"]
        CloudAuditLogs --> ResolverEngine
        ResolverEngine --> RemediationGen
    end

    subgraph Layer4["Layer 4: Target Backend & GCP Resources (대상 클라우드 인프라)"]
        direction TB
        ComputeEngine["Compute Engine (VMs)"]
        IAMEngine["Cloud IAM (Service Accounts)"]
        StorageEngine["Cloud Storage (Buckets)"]
    end

    ResourceRequest --> OrgPolicyEngine
    OrgPolicyEngine -.->|"정책 위반 차단 (Code 9)"| CloudAuditLogs
    OrgPolicyEngine -->|승인 시| ComputeEngine
    OrgPolicyEngine -->|승인 시| IAMEngine
    OrgPolicyEngine -->|승인 시| StorageEngine
    RemediationGen ==>|"예외 적용/정책 조정"| OrgPolicyEngine
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Admin as 클라우드 관리자 / 보안 엔지니어
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant CloudLogging as Cloud Logging API (Audit Logs)
    participant Parser as 로그 파서 및 제약 조건 추출기
    participant Resolver as 처방 및 gcloud 명령어 생성기
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 조직 정책 위반 감사 로그 조회 및 파싱
    Admin->>CLI: python diagnose.py -p $PROJECT_ID --days 7 --limit 5
    CLI->>CloudLogging: gcloud logging read (logName: activity, code: 9)
    CloudLogging-->>CLI: 실패 이벤트 JSON 응답
    CLI->>Parser: parse_events(events)
    Parser->>Parser: 정규표현식 기반 제약 조건 ID 추출 (constraints/...)
    Parser-->>CLI: 구조화된 위반 내역 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 복구 처방 생성 및 리포트 저장
    CLI->>Resolver: build_remediation(violations)
    Resolver->>Resolver: disable-enforce 및 예외 처리 gcloud 명령 합성
    Resolver-->>CLI: 처방 가이드 반환
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 덮어쓰기 완료
    CLI-->>Admin: 터미널 위반 내역 출력 및 콘솔 경로 안내
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **Activity Audit Logs 기반 Code 9 역추적**: Cloud Logging의 `cloudaudit.googleapis.com/activity` 스트림에서 `status.code = 9` (`FAILED_PRECONDITION`) 이벤트를 필터링하고, 정규 표현식으로 위반된 `constraints/...` 식별자를 자동 추출하여 프로젝트 단위 `disable-enforce` 복구 명령어와 대안(예: Workload Identity Federation)을 동시에 제시한다.
- **권한 분리 및 읽기 전용 진단 경계**: 진단 실행 시에는 `roles/logging.viewer` 권한만으로 감사 로그를 읽기 전용 조회하며, 실제 정책 예외 적용은 `roles/orgpolicy.policyAdmin` 권한을 가진 관리자가 출력된 명령어를 검토 후 수동 집행하도록 실행 경계를 분리한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드에서 내장 모의 위반 로그 3건을 즉시 분석하며, `sys.stdin.isatty()` 분기를 통해 CI/CD 환경에서도 입력 대기 없이 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/logging.viewer`)과 복구 시 선택 권한(`roles/orgpolicy.policyAdmin`)을 명확히 분리하며, 진단 단계에서 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 조직 정책 예외 대상 GCP 리소스 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=org-policy-resolver`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 예외 적용 후 프로비저닝되는 일반 GCP 인프라 리소스의 기본 배포 리전은 대한민국 서울 리전(`asia-northeast3`)을 권장한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (활동 감사 로그 Code 9 역추적 및 제약 조건 추출) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`fetch_violations`, `report_violations`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_violations`) |
| **BR-04** (프로젝트 예외 복구 명령 및 콘솔 조치 가이드 제공) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`report_violations`, `build_markdown_report`) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`), `report.md` |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 감사 조회 범위 확정) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (활동 감사 로그 Code 9 역추적 및 제약 조건 추출) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) |
| **BR-04** (프로젝트 예외 복구 명령 및 콘솔 조치 가이드 제공) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--config`, `--days`, `--dry-run`, `--limit`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트 및 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud Logging의 `cloudaudit.googleapis.com/activity`에서 `status.code=9` 이벤트를 조회하고 정규 표현식으로 위반 제약 조건 ID(`constraints/...`)를 추출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준)과 `gcloud resource-manager org-policies disable-enforce` 복구 명령어를 출력한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 실행 시 터미널 출력과 동일한 위반 내역 및 복구 명령어를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-06: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-06`
- **구현 상세**: 조직 정책 예외 대상 리소스 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=org-policy-resolver`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 감사 로그 조회 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `DAYS` | 최근 활동 감사 로그 역추적 기간(일) | `7` |
| `LIMIT_COUNT` | 반환할 조직 정책 위반 이벤트 최대 건수 | `5` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값 (days=7, limit=5)`
