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

본 문서는 `service-account-leak-investigator` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 침해 포렌식 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, CLI 상세 옵션 및 기능 구현 명세는 [TDD](TDD.md)를 참고한다.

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

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 진단에 필요한 최소 읽기 권한(`roles/iam.securityReviewer`, `roles/logging.viewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID, 키 원문, 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다. |
| **NFR-04** | **리포트 절대 경로 저장 보장** | 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다. |

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: 서비스 계정 대체 인프라 및 Workload Identity Federation(WIF) 연동 리소스 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=service-account-leak-investigator`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 침해 대응 후 신규 구성되는 WIF 연계 리소스 및 감사 로그 아카이브 버킷의 기본 배포 리전은 대한민국 서울 리전(`asia-northeast3`)을 권장한다.
