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

# 시스템 설계서 (SDD): Gemini API 비용 및 쿼터 임계치 실시간 경보 자동화 (`gemini-quota-cost-alert`)

본 문서는 `gemini-quota-cost-alert`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 상세 CLI 옵션과 구현 명세는 [TDD](TDD.md)를 참조한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

Cloud Billing 예산 임계치 도달 시 Cloud Pub/Sub과 Cloud Functions를 통해 Gemini API 쿼터를 자동으로 0으로 차단하는 4계층 서킷 브레이커 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["1. 트래픽 및 진단 계층 (Traffic & Operation Layer)"]
        User["애플리케이션 / API 클라이언트"] -->|"Gemini API 호출"| Endpoint["Vertex AI / Gemini API 엔드포인트"]
        FinOps["FinOps 엔지니어 / 운영자"] -->|"1. 자동 차단 파이프라인 검증"| CLI["진단 컨트롤러<br/>(diagnose.py)"]
    end

    subgraph Layer2["2. 이벤트 감지 및 메시징 경계 (Event & Messaging Boundary)"]
        BudgetAlert["Cloud Billing Budget Alert<br/>(지출 90% / 100% 임계치 도달)"]
        PubSub["Cloud Pub/Sub 주제<br/>(gemini-cost-alerts)"]
        BudgetAlert -->|"비용 초과 이벤트 발행"| PubSub
    end

    subgraph Layer3["3. 자동 복원 및 차단 런타임 (Automated Remediation Runtime)"]
        Function["Cloud Functions (2nd Gen)<br/>(quota-auto-disable 서킷 브레이커)"]
        PubSub -->|"이벤트 푸시 트리거"| Function
    end

    subgraph Layer4["4. 대상 백엔드 서비스 계층 (Target Backend Services)"]
        ServiceUsage["Service Usage API<br/>(Gemini RPM/TPM 쿼터 한도 0 강제)"]
        Slack["Slack / 이메일 알림 채널<br/>(긴급 통보 웹훅)"]
    end

    Function -->|"쿼터 0으로 축소 (서킷 오픈)"| ServiceUsage
    Function -->|"긴급 장애/차단 알림"| Slack
    ServiceUsage -.->|"추가 호출 즉각 429 차단"| Endpoint

    CLI -->|"2. 아키텍처 설정 상태 실사"| Layer2
    CLI -->|"3. 차단 함수 무결성 검증"| Layer3
    CLI -->|"4. 시뮬레이션 이벤트 발송"| PubSub

    classDef portal fill:#e8f0fe,stroke:#4285f4,stroke-width:2px;
    classDef security fill:#fef7e0,stroke:#f9ab00,stroke-width:2px;
    classDef runtime fill:#e6f4ea,stroke:#34a853,stroke-width:2px;
    classDef backend fill:#fce8e6,stroke:#ea4335,stroke-width:2px;

    class User,FinOps,CLI portal;
    class Endpoint,BudgetAlert,PubSub security;
    class Function runtime;
    class ServiceUsage,Slack backend;
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

Cloud Billing 예산 임계치 도달 이벤트가 발행되면 Cloud Pub/Sub 및 Cloud Functions가 비동기 수신하여 Service Usage API로 Gemini 호출 쿼터를 0으로 강제 축소하고 운영팀에 알림을 전달한다.

```mermaid
sequenceDiagram
    actor FinOps as FinOps 엔지니어 / 인프라 관리자
    participant Billing as Cloud Billing (예산 모니터링)
    participant PubSub as Cloud Pub/Sub (gemini-cost-alerts)
    participant Function as Cloud Functions (2nd Gen)
    participant SvcUsage as Service Usage API (쿼터 제어)
    participant Slack as Slack / 이메일 알림 채널
    participant CLI as 진단 CLI (diagnose.py)

    FinOps->>CLI: python diagnose.py --dry-run

    rect rgb(240, 245, 255)
    note right of Billing: 1단계: 예산 임계치 도달 및 이벤트 발행
    Billing->>Billing: 월간 지출 90% 임계치 초과 감지
    Billing->>PubSub: publish(BudgetNotificationEvent JSON)
    end

    rect rgb(245, 240, 255)
    note right of Function: 2단계: 자동 복원 서버리스 함수 트리거
    PubSub->>Function: Eventarc 푸시 트리거
    Function->>Function: JSON 페이로드 파싱 (costAmount >= budgetAmount)
    end

    rect rgb(255, 245, 240)
    note right of SvcUsage: 3단계: Gemini API 쿼터 한도 0 강제 (서킷 오픈)
    Function->>SvcUsage: consumerQuotaMetrics.update(limit=0, metric="generate_content_requests")
    SvcUsage-->>Function: 200 OK (쿼터 즉각 차단 완료)
    Function->>Slack: send_emergency_alert("Gemini 비용 한도 도달: 쿼터 자동 차단 집행")
    end

    CLI->>CLI: 파이프라인 구성 요소(Budget, Pub/Sub, Function) 무결성 판정
    CLI-->>FinOps: 서킷 브레이커 상태 표 및 report.md 생성
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- 이메일 기반 수동 예산 알림의 대응 지연(야간, 주말 골든타임 유실)을 해소하기 위해 Cloud Billing Budget Alert를 Cloud Pub/Sub과 Cloud Functions 2세대에 직결한 이벤트 기반 서킷 브레이커를 구성한다.
- 결제 계정의 전체 프로젝트 연동 해제(Unlink Billing)는 타 핵심 서비스까지 동반 중단시키므로, Service Usage API를 통해 Gemini API 쿼터 한도만 선별적으로 0으로 축소하여 피해 범위를 격리한다.
- 진단 CLI는 실제 과금이나 서비스 중단 없이 표준 예산 초과 JSON 페이로드(`billingAccountId`, `costAmount`, `budgetAmount`, `alertThresholdExceeded`)를 시뮬레이션하여 파이프라인 정합성을 사전 검증한다.

### 보안 경계 및 복원력 설계
- **IAM 최소 권한 격리**: 조회 및 점검 시 `roles/billing.viewer`, 파이프라인 프로비저닝 시 `roles/billing.costsManager`, `roles/pubsub.admin`, `roles/cloudfunctions.developer`만 요구한다.
- **비대화형 폴백 및 타임아웃 방어**: `sys.stdin.isatty()`를 검증하여 CI/CD 및 백그라운드 실행 시 입력 대기를 우회하고, `--dry-run` 모드에서 외부 API 호출을 전면 차단해 1초 이내 스모크 테스트를 보장한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 요구 사항 명칭 | 상세 기준 |
| :--- | :--- | :--- |
| **NFR-01** | **최소 IAM 권한 준수** | 진단에 필요한 최소 권한(`roles/billing.costsManager`, `roles/billing.viewer`, `roles/cloudfunctions.developer`, `roles/pubsub.admin`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다. |
| **NFR-02** | **비대화형 환경 호환성 (CI/CD Ready)** | `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다. |
| **NFR-03** | **민감 정보 비식별화 및 보안 규약** | 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다. |
| **NFR-04** | **사내 거버넌스 4대 필수 표준 라벨링 준수** | 사내 거버넌스, FinOps 비용 배분 및 자원 추적성을 위해 모든 생성 매니페스트 및 리소스에 4대 표준 라벨을 필수로 주입한다. |

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: `managed-by=google-cloud-0-to-1`, `scenario=gemini-quota-cost-alert`, `env=sample`, `created-by=customer-engineer`
- **기본 배포 리전**: Cloud Functions 등 일반 인프라 리소스는 `asia-northeast3`, Gemini API 호출 리전은 `global`을 기본값으로 적용한다.
- **비식별화 기준**: 모의 실행 및 문서 표본에서는 `sample-project-id` 및 표준 가명 결제 계정 ID(`012345-6789AB-CDEF01`)만 사용한다.
