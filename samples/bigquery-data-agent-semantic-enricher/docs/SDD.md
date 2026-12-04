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

# 시스템 설계서 (SDD): BigQuery Data Agent 시맨틱 메타데이터 준비도 진단 및 지능형 보강 도구

본 문서는 `bigquery-data-agent-semantic-enricher`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 아키텍처 설계 원리, 보안 경계 및 비기능 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, CLI 호출 옵션 및 기능 구현 명세는 [TDD](TDD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1 ["Layer 1: User & Interface Layer"]
        User["데이터 엔지니어 / AI 아키텍트"]
        CLI["진단 및 보강 컨트롤러<br/>(diagnose.py)"]
        User --> CLI
    end

    subgraph Layer2 ["Layer 2: Security & Governance Boundary"]
        IAMBoundary["IAM 최소 권한 경계<br/>(bigquery.metadataViewer, dataplex.viewer)"]
        NonDestructive["비파괴 읽기 전용 가드<br/>(기본 조회 모드, --apply 명시 시에만 패치)"]
        CLI --> IAMBoundary
        IAMBoundary --> NonDestructive
    end

    subgraph Layer3 ["Layer 3: Diagnostic & Semantic Engine"]
        ScoreEngine["NL2SQL 준비도 점수 산출기<br/>(설명율, 프로파일, 용어집 0~100점)"]
        EnrichEngine["Gemini 지능형 보강기<br/>(시맨틱 설명 추론 및 공식 도출)"]
        YamlGen["용어집 매니페스트 생성기<br/>(dataplex_glossary_terms.yaml)"]
        NonDestructive --> ScoreEngine
        ScoreEngine --> EnrichEngine
        EnrichEngine --> YamlGen
    end

    subgraph Layer4 ["Layer 4: Target Backend & Metadata Fabric"]
        BQMeta["BigQuery 스키마 메타데이터<br/>(테이블 및 컬럼 Description)"]
        CatalogProfile["Knowledge Catalog 데이터 프로파일<br/>(고유값, Null 비율, 통계치)"]
        KnowledgeCatalog["Knowledge Catalog<br/>(비즈니스 용어집 및 Formula)"]
        ScoreEngine --> BQMeta
        ScoreEngine --> CatalogProfile
        ScoreEngine --> KnowledgeCatalog
        EnrichEngine -.->|"선택적 패치 반영 (--apply)"| BQMeta
    end
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor User as 데이터 엔지니어 / AI 아키텍트
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant BQ as BigQuery API (스키마 메타데이터)
    participant Profile as Knowledge Catalog API (데이터 프로파일링)
    participant Catalog as Knowledge Catalog API (비즈니스 용어집)
    participant Gemini as Gemini API (시맨틱 추론 엔진)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 비파괴 메타데이터 전수 진단
    User->>CLI: python diagnose.py --dataset cymbal_gold
    par 스키마 메타데이터 조회
        CLI->>BQ: get_dataset() & get_table() (테이블/컬럼 Description 확인)
        BQ-->>CLI: 스키마 및 설명율 반환
    and 데이터 프로파일 통계 조회
        CLI->>Profile: getDataProfileScan() (최솟값, 고유값, Null 비율)
        Profile-->>CLI: 프로파일 통계 유무 반환
    and 비즈니스 용어집 연동 조회
        CLI->>Catalog: searchEntries() (용어집 및 계산 공식 바인딩)
        Catalog-->>CLI: 용어집 엔트리 반환
    end
    CLI->>CLI: 준비도 점수 산출 (가중치: 설명율 40% + 프로파일 30% + 용어집 30%)
    CLI-->>User: 준비도 점수 표 출력 및 report.md 생성
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 지능형 시맨틱 보강 (--enrich)
    opt --enrich 플래그 지정 시
        User->>CLI: python diagnose.py --dataset cymbal_gold --enrich
        CLI->>Gemini: generate_content(스키마, 프로파일 통계, 도메인 맥락)
        Gemini-->>CLI: 축약어 해소 설명문 및 표준 계산 공식(Formula) 반환
        CLI->>CLI: dataplex_glossary_terms.yaml 매니페스트 파일 저장
        CLI-->>User: 보강된 설명 미리보기 및 YAML 산출물 안내
    end
    end

    rect rgb(240, 255, 245)
    note right of CLI: 3단계: 스키마 패치 반영 (--apply)
    opt --apply 플래그 지정 시
        User->>CLI: python diagnose.py --dataset cymbal_gold --enrich --apply
        CLI->>BQ: update_table(patch_schema_descriptions)
        BQ-->>CLI: 200 OK (BigQuery 테이블 스키마 업데이트 완료)
        CLI-->>User: "BigQuery 스키마 메타데이터 패치 완료 (Data Agent 환각 방어)"
    end
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **4대 시맨틱 지표 정량화**: 테이블 설명(30%), 컬럼 설명(30%), Knowledge Catalog 데이터 프로파일 통계(20%), Knowledge Catalog 비즈니스 용어집 계산 공식(20%)의 100점 만점 루브릭으로 BigQuery Data Agent의 NL2SQL 환각 위험을 정량 진단한다.
- **선언적 용어집 매니페스트 분리**: 보강된 비즈니스 용어와 계산 공식(`Formula`)을 `dataplex_glossary_terms.yaml`로 선언적 출력하여 Knowledge Catalog 거버넌스 등록 워크플로와 결합한다.
- **타 클라우드 연동 최적화 고려**: BigQuery Omni 환경에서 타 클라우드 객체 저장소 데이터를 NL2SQL로 조회할 경우 Cross-Cloud Caching 활성화 가이드를 병행 제시한다.

### 보안 경계 및 복원력 설계
- **비파괴적 읽기 전용 기본 경계**: 기본 실행은 `roles/bigquery.metadataViewer`, `roles/dataplex.viewer`, `roles/datacatalog.viewer` 기반의 읽기 전용 스캔만 수행하며, 사용자가 `--apply`를 명시할 때에만 `roles/bigquery.dataEditor`로 `description` 및 `schema` 필드를 원자적 패치한다.
- **모델 폴백 및 가상 실행 복원력**: Gemini API 호출이 불가하거나 타임아웃이 발생하면 컬럼 명명 규칙 기반 휴리스틱 설명 생성기로 자동 폴백하며, `--dry-run` 모드에서는 외부 API 호출 없이 내장 리테일 데이터셋(`cymbal_gold`)으로 진단과 보강 계획을 결정론적으로 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 구분 | 상세 기준 |
| :---: | :--- | :--- |
| **NFR-01** | 비파괴성 (Zero Risk) | 읽기 전용 스캔 원칙을 준수하며, `--apply` 옵션 활성화 시에도 스키마 Description 필드만 원자적으로 패치하여 운영 데이터 무결성을 보장한다. |
| **NFR-02** | 모의 실행 (Dry-run) | 외부 네트워크나 GCP 권한 없이 `python diagnose.py --dry-run --enrich`로 4개 테이블 준비도 점수 산출 및 YAML 생성을 신속하게 시뮬레이션한다. |
| **NFR-03** | 실행 성능 및 확장성 | 대규모 데이터 웨어하우스 데이터셋의 스키마 메타데이터 스캔을 지연 없이 완료한다. |
| **NFR-04** | 자원 거버넌스 및 라벨링 규약 | `--apply` 시 BigQuery 테이블 및 관련 리소스에 4대 표준 라벨을 누락 없이 자동 주입한다. |

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: 데이터셋, 테이블, Knowledge Catalog 데이터 스캔 생성 및 패치 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=bigquery-data-agent-semantic-enricher,env=sample,created-by=customer-engineer`).
- **기본 모델 및 리전 정책**: 시맨틱 추론용 Gemini 모델은 `gemini-4-hydrogen` (`global` 리전)을 기본값으로 사용하며, BigQuery 및 Knowledge Catalog 인프라는 서울 리전(`asia-northeast3`)을 기본값으로 적용한다.
- **비식별화 원칙**: 가상 실행 및 보고서 예시에서는 가명 프로젝트(`sample-project-id`)와 샘플 데이터셋(`cymbal_gold`)만을 사용한다.
