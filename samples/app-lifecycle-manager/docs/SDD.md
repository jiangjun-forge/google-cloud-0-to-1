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

본 문서는 `app-lifecycle-manager`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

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

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (무과금 결정론적 가상 실행 `--dry-run`)**: GCP API 호출이나 비용 발생 없이 내장된 7개 엔터프라이즈 앱 인벤토리와 멀티홉 리니지 시드 데이터로 5초 이내에 전체 5단계 파이프라인을 완주한다.
- **NFR-02 (시크릿 제로 유출)**: 콜드라인 버킷 매니페스트나 마크다운 리포트에 평문 API 키, 비밀번호, 베어러 토큰이 기록되지 않도록 정규식 기반 자동 마스킹을 강제한다.
- **NFR-03 (블라스트 반경 안전 게이트)**: 활성 자동화 호출자(`is_active=True` 및 비브라우저 호출)에 대해 결정론적 차단 명령어가 확보되지 않으면(`safe_to_dispose=False`) 냉동 아카이빙을 즉시 거부(`ValueError`)한다.
- **NFR-04 (일반 GCP 인프라 서울 리전 기본 배치)**: Cloud Run, BigQuery, Cloud Storage, Knowledge Catalog 등 일반 클라우드 인프라는 서울 리전(`asia-northeast3`)을 기본값으로 적용한다.
- **NFR-05 (Gemini 글로벌 리전 및 실행 모델 ID 준수)**: 시맨틱 임베딩 및 추론 호출은 `global` 리전과 유효 실행 모델 ID(`gemini-4-hydrogen`, `gemini-embedding-001`) 표준을 준수한다.
- **NFR-06 (실환경 프로젝트 ID 및 PII 비식별화)**: 가상 실행 및 리포트 출력 시 실환경 프로젝트 ID와 PII를 노출하지 않고 가명(`sample-project-id`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Storage Coldline 아카이브 버킷, BigQuery 거버넌스 데이터셋, Knowledge Catalog Aspect 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=app-lifecycle-manager,env=sample,created-by=customer-engineer`).

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (시맨틱 중복 생성 방지 게이트) | **FR-01** (코사인 유사도 기반 사전 빌드 중복 차단 게이트) | `diagnose.py` (`CatalogVectorEngine.pre_build_semantic_gate`) |
| **BR-02** (앱 카탈로그 및 거버넌스 Aspect 등록) | **FR-02** (Knowledge Catalog 커스텀 엔트리 및 Aspect 등록) | `diagnose.py` (`CatalogVectorEngine.register_or_update_aspect`) |
| **BR-03** (호출 수 및 TTL 기반 4대 코호트 분류) | **FR-03** (Hit-Count 및 TTL 기반 4대 코호트 분류 엔진) | `diagnose.py` (`HitCountTTLDetector.evaluate_fleet`) |
| **BR-04** (BigQuery Graph 멀티홉 리니지 역추적) | **FR-04** (BigQuery Property Graph DDL 및 GQL 쿼리 생성) | `diagnose.py` (`LineageGraphEngine.build_property_graph_ddl`) |
| **BR-05** (업스트림 호출자 차단 및 드레이닝) | **FR-05** (업스트림 트리거 차단 및 트래픽 0% 전환 명령 합성) | `diagnose.py` (`LineageGraphEngine.analyze_and_sever`) |
| **BR-06** (비인간 서비스 계정 NHI IAM 회수) | **FR-06** (만료 앱 NHI 서비스 계정 IAM 권한 회수 명령 합성) | `diagnose.py` (`LineageGraphEngine.build_nhi_revoke_commands`) |
| **BR-07** (시크릿 살균 및 Coldline 타임캡슐) | **FR-07** (시크릿 살균 및 Coldline 타임캡슐 매니페스트 생성) | `diagnose.py` (`CryoArchiver.create_cryo_capsule`) |
| **BR-08** (60초 부활 스크립트 `rehydrate.sh`) | **FR-08** (60초 원상 복구 부활 스크립트 `rehydrate.sh` 생성) | `diagnose.py` (`CryoArchiver.generate_rehydrate_script`) |
| **BR-09** (자연어 시맨틱 복원 검색) | **FR-09** (`CRYO_ARCHIVED` 대상 Search-to-Restore 검색) | `diagnose.py` (`CatalogVectorEngine.search_to_restore`) |
| **BR-10** (상위 4% 프로덕션 승격 패키지) | **FR-10** (Cloud Build 승격 패키지 및 5대 보안 하드닝 명세) | `diagnose.py` (`CryoArchiver.build_graduation_package`) |
| **BR-11** (FinOps/SecOps 절감 영수증 산출) | **FR-11** (순 절감액 산출 및 `report.md` 영수증 자동 생성) | `diagnose.py` (`GovernanceReceiptGenerator.render_markdown_report`) |
| **BR-12** (4대 표준 리소스 라벨링 준수) | **FR-12** (모든 생성 리소스 및 가이드 내 4대 표준 라벨 주입) | `diagnose.py` (`STANDARD_LABELS`) |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) | 통제 기준 |
| :--- | :--- | :--- |
| **BR-01** (시맨틱 중복 생성 방지 게이트) | **NFR-01**, **NFR-05** | `--dry-run` 5초 이내 완주 및 Gemini `global` 모델 표준 |
| **BR-02** (앱 카탈로그 및 거버넌스 Aspect 등록) | **NFR-04** | 서울 리전(`asia-northeast3`) 기본 배치 |
| **BR-03** (호출 수 및 TTL 기반 4대 코호트 분류) | **NFR-01** | 무과금 결정론적 가상 실행 |
| **BR-04** (BigQuery Graph 멀티홉 리니지 역추적) | **NFR-03**, **NFR-04** | 블라스트 반경 안전 게이트 및 서울 리전 배치 |
| **BR-05** (업스트림 호출자 차단 및 드레이닝) | **NFR-03** | 활성 호출처 0건 확인 시에만 냉동 허용 |
| **BR-06** (비인간 서비스 계정 NHI IAM 회수) | **NFR-03** | 블라스트 반경 안전 게이트 |
| **BR-07** (시크릿 살균 및 Coldline 타임캡슐) | **NFR-02**, **NFR-04** | 시크릿 제로 유출 및 서울 리전 배치 |
| **BR-08** (60초 부활 스크립트 `rehydrate.sh`) | **NFR-02**, **NFR-04** | 시크릿 참조 살균 및 서울 리전 배치 |
| **BR-09** (자연어 시맨틱 복원 검색) | **NFR-01**, **NFR-05** | `--dry-run` 검증 및 Gemini 임베딩 모델 표준 |
| **BR-10** (상위 4% 프로덕션 승격 패키지) | **NFR-02**, **NFR-04** | 시크릿 제로 유출 및 서울 리전 배치 |
| **BR-11** (FinOps/SecOps 절감 영수증 산출) | **NFR-01**, **NFR-06** | 무과금 가상 실행 및 `sample-project-id` 비식별화 |
| **BR-12** (4대 표준 리소스 라벨링 준수) | **NFR-04**, **NFR-06** | 서울 리전 배치 및 4대 표준 라벨 거버넌스 |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 코사인 유사도 기반 사전 빌드 중복 차단 게이트
- **연관 BR**: `BR-01`
- **구현 모듈**: `CatalogVectorEngine.pre_build_semantic_gate`
- **구현 상세**: 국문/영문 형태소 및 동의어 정규화 토큰과 BigQuery `VECTOR_SEARCH`(`gemini-embedding-001`) SQL 생성기를 결합하여 신규 앱 아이디어와 기존 인벤토리 간 코사인 유사도를 산출하고 `REHYDRATE_CRYO` 또는 `REUSE_ACTIVE`를 판정한다.

### FR-02: Knowledge Catalog 커스텀 엔트리 및 Aspect 등록
- **연관 BR**: `BR-02`
- **구현 모듈**: `CatalogVectorEngine.register_or_update_aspect`
- **구현 상세**: Knowledge Catalog 커스텀 엔트리(`one-time-ai-app`) 및 `app-lifecycle-governance` Aspect 페이로드(수명 주기 상태, 호출 수, 보존 기한, 냉동 URI)를 합성한다.

### FR-03: Hit-Count 및 TTL 기반 4대 코호트 분류 엔진
- **연관 BR**: `BR-03`
- **구현 모듈**: `HitCountTTLDetector.evaluate_fleet`
- **구현 상세**: Cloud Monitoring MQL 쿼리(`run.googleapis.com/request_count`) 또는 인벤토리 메트릭을 기반으로 `ALREADY_ARCHIVED`, `CRYO_DISPOSAL`(`hit_count <= 1` 및 `age_days >= ttl_days`), `PRODUCTION_GRADUATION`(`hit_count >= 50`), `KEEP_ACTIVE` 4개 코호트로 분류한다.

### FR-04: BigQuery Property Graph DDL 및 GQL 쿼리 생성
- **연관 BR**: `BR-04`
- **구현 모듈**: `LineageGraphEngine.build_property_graph_ddl`, `build_gql_blast_radius_query`
- **구현 상세**: `CREATE OR REPLACE PROPERTY GRAPH` DDL과 `GRAPH ... MATCH (caller:UpstreamCaller)-[inv:INVOKES]->(app:OneTimeApp)-[dep:DEPENDS_ON]->(res:GCPResource)` GQL 멀티홉 리니지 쿼리를 생성한다.

### FR-05: 업스트림 트리거 차단 및 트래픽 0% 전환 명령 합성
- **연관 BR**: `BR-05`
- **구현 모듈**: `LineageGraphEngine.analyze_and_sever`
- **구현 상세**: 업스트림 호출자별 결정론적 차단 명령어(`gcloud scheduler jobs pause`, `gcloud eventarc triggers delete`, `gcloud run services update-traffic --to-zero`, `gcloud pubsub subscriptions modify-push-config`)를 생성한다.

### FR-06: 만료 앱 NHI 서비스 계정 IAM 권한 회수 명령 합성
- **연관 BR**: `BR-06`
- **구현 모듈**: `LineageGraphEngine.build_nhi_revoke_commands`
- **구현 상세**: 만료 앱에 바인딩된 다운스트림 비인간 서비스 계정(NHI)을 식별하고 `gcloud projects remove-iam-policy-binding` 및 서비스 계정 비활성화 명령어를 합성한다.

### FR-07: 시크릿 살균 및 Coldline 타임캡슐 매니페스트 생성
- **연관 BR**: `BR-07`
- **구현 모듈**: `CryoArchiver.create_cryo_capsule`
- **구현 상세**: 환경 변수 키 중 `KEY|SECRET|TOKEN|PASSWORD|BEARER` 패턴을 `<REDACTED_SECRET_MANAGER_REF>`로 살균한 뒤 컨테이너 다이제스트와 프롬프트 요약이 담긴 `Cloud Storage Coldline` 캡슐 매니페스트를 생성한다.

### FR-08: 60초 원상 복구 부활 스크립트 `rehydrate.sh` 생성
- **연관 BR**: `BR-08`
- **구현 모듈**: `CryoArchiver.generate_rehydrate_script`
- **구현 상세**: 냉동 캡슐 매니페스트로부터 컨테이너 재배포, Secret Manager 참조 복원 및 최소 권한 바인딩을 60초 이내에 수행하는 `rehydrate.sh` 스크립트를 자동 생성한다.

### FR-09: `CRYO_ARCHIVED` 대상 Search-to-Restore 검색
- **연관 BR**: `BR-09`
- **구현 모듈**: `CatalogVectorEngine.search_to_restore`
- **구현 상세**: `CRYO_ARCHIVED` 상태 앱을 대상으로 자연어 검색을 수행하여 코사인 유사도 순위와 원클릭 부활 명령어(`gcloud storage cat .../rehydrate.sh | bash`)를 반환한다.

### FR-10: Cloud Build 승격 패키지 및 5대 보안 하드닝 명세
- **연관 BR**: `BR-10`
- **구현 모듈**: `CryoArchiver.build_graduation_package`
- **구현 상세**: 상위 4% 안착 앱을 위한 Cloud Build 프로덕션 배포 명세와 5대 보안 하드닝 체크리스트(Secret Manager 90일 순환, Cloud/Model Armor, VPC-SC, SLO 알림) 및 `GRADUATED` 상태 전이 정의를 생성한다.

### FR-11: 순 절감액 산출 및 `report.md` 영수증 자동 생성
- **연관 BR**: `BR-11`
- **구현 모듈**: `GovernanceReceiptGenerator.render_markdown_report`
- **구현 상세**: 회수된 월간 총 컴퓨트 비용에서 Coldline 보관료(캡슐당 월 `$0.02`)를 차감한 순 절감액과 회수된 인스턴스, NHI, IAM, 트리거 지표를 `report.md`로 자동 출력 및 덮어쓰기한다.

### FR-12: 모든 생성 리소스 및 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-12`
- **구현 모듈**: `STANDARD_LABELS`
- **구현 상세**: Cloud Storage Coldline 버킷, BigQuery 데이터셋, Knowledge Catalog Aspect 및 복구/승격 명령어에 `managed-by=google-cloud-0-to-1`, `scenario=app-lifecycle-manager`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | 일반 인프라 리전 (Cloud Run, BigQuery, Cloud Storage) | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `BQ_DATASET_ID` | 거버넌스 인벤토리 및 리니지 그래프 BigQuery 데이터셋 ID | 기본값 `app_governance` 적용 |
| `GCS_BUCKET_NAME` | Coldline 타임캡슐 아카이브 버킷 이름 | `<PROJECT_ID>-onetime-archive` 자동 조합 |
| `GOOGLE_CLOUD_LOCATION` | Gemini 모델 추론 호출 리전 | 기본값 `global` 고정 |
| `GEMINI_MODEL` | 시맨틱 분석용 Gemini 모델 ID | 기본값 `gemini-4-hydrogen` 적용 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.
