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

# 시스템 설계서 (SDD): 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기

본 문서는 `app-lifecycle-manager`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 아키텍처 설계 원리, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, CLI 호출 옵션 및 기능 구현 명세는 [TDD](TDD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph L1["Layer 1: User Interaction"]
        A["플랫폼/FinOps 관리자 및 시민 개발자 CLI (python diagnose.py)"]
        B["FinOps/SecOps 폐기 영수증 (report.md) 및 60초 부활 스크립트 (rehydrate.sh)"]
    end

    subgraph L2["Layer 2: Security & IAM Boundary"]
        C["평문 시크릿 자동 살균 (<REDACTED_SECRET_MANAGER_REF>) 및 최소 권한 IAM 회수"]
        D["비인간 서비스 계정 (NHI) 동결 및 좀비 트리거 (Scheduler / Eventarc / A2A) 선행 차단"]
    end

    subgraph L3["Layer 3: Hosting Runtime & Sandbox"]
        E["5단계 생애 주기 엔진 (1. 시맨틱 게이트 -> 2. Hit/TTL 판별 -> 3. GQL 리니지 -> 4. 냉동/승격 -> 5. 자연어 복원)"]
        F["Cloud Monitoring 호출 텔레메트리 분석기 및 상위 4% SDLC 프로덕션 승격 빌더"]
    end

    subgraph L4["Layer 4: Target Backend & Data"]
        G["BigQuery Vector Search (Gemini Embedding) & BigQuery Property Graph (GQL)"]
        H["Knowledge Catalog (Aspect) & Cloud Storage Coldline 타임캡슐 볼트 (asia-northeast3)"]
    end

    A --> E
    E --> C
    C --> D
    D --> F
    E --> G
    F --> H
    H --> B
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    autonumber
    actor Admin as 플랫폼/FinOps 관리자
    participant CLI as diagnose.py (5-Stage Engine)
    participant Cat as BigQuery Vector Search & Knowledge Catalog
    participant Mon as Cloud Monitoring / Logging (Hit-Count & TTL)
    participant Graph as BigQuery Property Graph (GQL Engine)
    participant Cryo as Cloud Storage Coldline (Cryo-Archiver)
    participant Out as report.md (FinOps & SecOps 영수증)

    Admin->>CLI: python diagnose.py [--dry-run | --check-duplicate | --restore-query]
    CLI->>CLI: 프로젝트 ID 및 리전(asia-northeast3) 캐스케이드 해석
    CLI->>Cat: [1/5] 개발 착수 전 시맨틱 중복 생성 방지 게이트 (gemini-embedding-001 코사인 유사도)
    Cat-->>CLI: 유사 활성/냉동 앱 매칭 (tax-precedent-spa-001, 유사도 0.98 -> REHYDRATE_CRYO)
    CLI->>Mon: [2/5] 전사 AI 앱 호출 수(Hit-Count) 및 보존 기한(TTL 14일) 스캔
    Mon-->>CLI: 96% 냉동 후보(Hit<=1, 4건) 대 4% 프로덕션 승격 후보(Hit>=50, 1건) 분류
    loop 각 냉동 보관 후보 앱 (96% 코호트)
        CLI->>Graph: [3/5] GQL 멀티홉 호출 리니지 조회 (UpstreamCaller -> OneTimeApp -> GCPResource)
        Graph-->>CLI: 업스트림 트리거(Scheduler/Eventarc/Workflows/PubSub/A2A) 차단 및 NHI IAM 회수 명령어 반환
        CLI->>Cryo: [4/5] 시크릿 살균(<REDACTED_SECRET_MANAGER_REF>) 후 Coldline 타임캡슐 및 rehydrate.sh 생성
        Cryo-->>CLI: 캡슐 URI (gs://<project>-onetime-archive/<app_id>/) 및 Knowledge Catalog CRYO_ARCHIVED 갱신
    end
    CLI->>Cat: [5/5] 자연어 시맨틱 복원 검색(Search-to-Restore) 검증 및 FinOps/SecOps 순 절감액 집계
    CLI->>Out: 마크다운 생애 주기 관리 영수증(report.md) 자동 생성 및 덮어쓰기
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **단순 삭제 대신 임베딩 색인 및 콜드라인 타임캡슐**: 바이브 코딩으로 생성된 96%의 1회성 앱을 단순 삭제하면 시스템 프롬프트, 스키마, 컨테이너 다이제스트 같은 지식 자산이 영구 소멸되어 타 부서가 동일한 앱을 다시 개발하게 된다. 컴퓨트(`min-instances`)와 서비스 계정 권한만 회수하고 아티팩트를 월 `$0.02`의 `Cloud Storage Coldline` 타임캡슐로 동결한 뒤 `BigQuery Vector Search`(Gemini 임베딩 모델)와 `Knowledge Catalog`에 색인하면, 유휴 비용과 공격 표면을 0으로 수렴시키면서 자연어 검색으로 60초 만에 복원할 수 있다.
- **BigQuery Graph (GQL) 기반 블라스트 반경 검증**: `(UpstreamCaller)-[INVOKES]->(OneTimeApp)-[DEPENDS_ON]->(GCPResource)` 프로퍼티 그래프를 통해 인바운드 호출 경로(`Cloud Scheduler`, `Eventarc`, `Workflows`, `Pub/Sub`, `A2A`)를 역추적하고 결정론적 차단 명령어를 먼저 생성하여 폐기 시 운영 장애를 원천 차단한다.

### 보안 경계 및 복원력 설계
- **시크릿 제로 유출 및 최소 권한 회수**: 콜드라인 캡슐 패키징 단계에서 `KEY|SECRET|TOKEN|PASSWORD|BEARER` 패턴을 `<REDACTED_SECRET_MANAGER_REF>`로 자동 마스킹하고, 비인간 서비스 계정(NHI) 권한을 회수하여 유휴 계정의 침해 표면을 제거한다.
- **블라스트 반경 안전 게이트 및 가상 실행 복원력**: 활성 자동화 호출자에 대한 결정론적 차단 명령어가 확보되지 않으면 냉동 아카이빙을 즉시 거부(`ValueError`)한다. `--dry-run` 모드에서는 외부 API 호출 없이 내장 7개 앱 인벤토리로 5초 내 전체 파이프라인을 결정론적으로 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 구분 | 상세 기준 |
| :---: | :--- | :--- |
| **NFR-01** | 무과금 결정론적 가상 실행 (`--dry-run`) | GCP API 호출이나 비용 발생 없이 내장된 7개 엔터프라이즈 앱 인벤토리와 멀티홉 리니지 시드 데이터로 5초 이내에 전체 5단계 파이프라인을 완주하고 `report.md`를 생성한다. |
| **NFR-02** | 시크릿 제로 유출 (Zero Secret Leakage) | 콜드라인 버킷이나 마크다운 리포트에 평문 API 키, 비밀번호, 베어러 토큰이 절대 기록되지 않도록 정규식 기반 자동 마스킹을 강제한다. |
| **NFR-03** | 블라스트 반경 안전 게이트 (Blast-Radius Gate) | 활성 자동화 호출자(`is_active=True` 및 비브라우저 호출)에 대해 결정론적 차단 명령어가 확보되지 않으면(`safe_to_dispose=False`) 냉동 아카이빙을 즉시 거부(`ValueError`)한다. |
| **NFR-04** | 리전 및 모델 표준 준수 | 일반 GCP 인프라(Cloud Run, BigQuery, Cloud Storage, Knowledge Catalog)는 서울 리전(`asia-northeast3`)을 기본값으로 적용하고, Gemini 호출은 `global` 리전 및 `gemini-4-hydrogen` / `gemini-embedding-001` 표준을 준수한다. |

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Storage Coldline 아카이브 버킷, BigQuery 거버넌스 데이터셋, Knowledge Catalog Aspect 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=app-lifecycle-manager,env=sample,created-by=customer-engineer`).
- **비식별화 원칙**: 가상 실행 및 리포트 출력 시 실환경 프로젝트 ID 대신 `sample-project-id` 가명을 사용한다.
