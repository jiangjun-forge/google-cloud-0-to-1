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

# 기술 상세 설계서 (TDD): 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기

본 문서는 `app-lifecycle-manager`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-09`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (시맨틱 중복 생성 방지 게이트) | **NFR-01**, **NFR-04** | **FR-01** (코사인 유사도 기반 중복 검사) | `diagnose.py` (`CatalogVectorEngine.pre_build_semantic_gate`) |
| **BR-02**, **BR-10** (카탈로그 거버넌스 태깅) | **NFR-04** (표준 리전/라벨) | **FR-02** (Knowledge Catalog Aspect 등록) | `diagnose.py` (`CatalogVectorEngine.register_or_update_aspect`) |
| **BR-03** (파레토 호출 수 및 TTL 판별) | **NFR-01** (가상 실행 지원) | **FR-03** (4대 코호트 분류 엔진) | `diagnose.py` (`HitCountTTLDetector.evaluate_fleet`) |
| **BR-04** (멀티홉 호출 리니지 역추적) | **NFR-03** (블라스트 반경 게이트) | **FR-04** (BigQuery Property Graph DDL/GQL) | `diagnose.py` (`LineageGraphEngine.build_property_graph_ddl`) |
| **BR-05** (업스트림 트리거 및 NHI 차단) | **NFR-03** (블라스트 반경 게이트) | **FR-05** (결정론적 차단 및 IAM 회수 합성) | `diagnose.py` (`LineageGraphEngine.analyze_and_sever`) |
| **BR-06**, **BR-07** (Coldline 타임캡슐) | **NFR-02** (시크릿 제로 유출) | **FR-06** (시크릿 살균 및 `rehydrate.sh` 생성) | `diagnose.py` (`CryoArchiver.create_cryo_capsule`) |
| **BR-08** (상위 4% 프로덕션 승격) | **NFR-02**, **NFR-04** | **FR-07** (SDLC 승격 패키지 및 보안 하드닝) | `diagnose.py` (`CryoArchiver.build_graduation_package`) |
| **BR-07** (자연어 시맨틱 복원 검색) | **NFR-01**, **NFR-04** | **FR-08** (Search-to-Restore 부활 명령어 생성) | `diagnose.py` (`CatalogVectorEngine.search_to_restore`) |
| **BR-09**, **BR-10** (FinOps/SecOps 영수증) | **NFR-01**, **NFR-02** | **FR-09** (순 절감액 산출 및 `report.md` 렌더링) | `diagnose.py` (`GovernanceReceiptGenerator.render_markdown_report`) |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | GCP 과금이나 리소스 변경 없이 내장된 7개 사내 앱 인벤토리로 5단계 거버넌스를 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 대화형 환경 설정 마법사를 실행하여 `.env` 파일을 생성한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 진단 대상 Google Cloud 프로젝트 ID를 지정한다. |
| `--check-duplicate` | `str` | `'재무팀 법인세 예규 및 조세심판원 판례 검색 웹앱'` | 1단계 개발 착수 전 시맨틱 중복 생성 방지 게이트에 사용할 자연어 앱 아이디어를 지정한다. |
| `--region` | `str` | `asia-northeast3` | 대상 인프라 리전을 지정한다. |
| `--restore-query` | `str` | `'조세심판원 법인세 판례 검색 웹앱'` | 5단계 자연어 시맨틱 복원 검색(Search-to-Restore)에 사용할 질의문을 지정한다. |

### 실전 호출 예시

```bash
# 1. 내장 7개 사내 앱 시드 데이터로 5단계 거버넌스 가상 실행 및 영수증 생성
python diagnose.py --dry-run

# 2. 신규 앱 아이디어 중복 여부 사전 점검 및 복원 검색 질의 지정 실행
python diagnose.py --dry-run --check-duplicate "사내 휴가 규정 Q&A 챗봇" --restore-query "법인세 판례 검색"

# 3. 특정 프로젝트 및 서울 리전 대상 실시간 진단 실행
python diagnose.py -p my-prod-project --region asia-northeast3
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 Google Cloud 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | 일반 인프라 리전 (Cloud Run, BigQuery, Cloud Storage) | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `BQ_DATASET_ID` | 거버넌스 인벤토리 및 리니지 그래프 BigQuery 데이터셋 ID | 기본값 `app_governance` 적용 |
| `GCS_BUCKET_NAME` | Coldline 타임캡슐 아카이브 버킷 이름 | `<PROJECT_ID>-onetime-archive` 자동 조합 |
| `GOOGLE_CLOUD_LOCATION` | Gemini 모델 추론 호출 리전 | 기본값 `global` 고정 |
| `GEMINI_MODEL` | 시맨틱 분석용 Gemini 모델 ID | 기본값 `gemini-4-hydrogen` 적용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 모듈/컴포넌트 | 기술 구현 상세 |
| :---: | :---: | :--- | :--- |
| **FR-01** | `BR-01` | `CatalogVectorEngine.pre_build_semantic_gate` | 국문/영문 형태소 및 동의어 정규화 토큰과 BigQuery `VECTOR_SEARCH`(`gemini-embedding-001`) SQL 생성기를 결합하여 신규 앱 아이디어와 기존 인벤토리 간 코사인 유사도를 산출하고 `REHYDRATE_CRYO` 또는 `REUSE_ACTIVE`를 판정한다. |
| **FR-02** | `BR-02`, `BR-10` | `CatalogVectorEngine.register_or_update_aspect` | Knowledge Catalog 커스텀 엔트리(`one-time-ai-app`) 및 `app-lifecycle-governance` Aspect 페이로드를 합성하고 4대 필수 라벨을 주입한다. |
| **FR-03** | `BR-03` | `HitCountTTLDetector.evaluate_fleet` | Cloud Monitoring MQL 쿼리(`run.googleapis.com/request_count`) 또는 인벤토리 메트릭을 기반으로 `ALREADY_ARCHIVED`, `CRYO_DISPOSAL`(`hit_count <= 1` 및 `age_days >= ttl_days`), `PRODUCTION_GRADUATION`(`hit_count >= 50`), `KEEP_ACTIVE` 4개 코호트로 분류한다. |
| **FR-04** | `BR-04` | `LineageGraphEngine.build_property_graph_ddl`, `build_gql_blast_radius_query` | `CREATE OR REPLACE PROPERTY GRAPH` DDL과 `GRAPH ... MATCH (caller:UpstreamCaller)-[inv:INVOKES]->(app:OneTimeApp)-[dep:DEPENDS_ON]->(res:GCPResource)` GQL 쿼리를 생성한다. |
| **FR-05** | `BR-05` | `LineageGraphEngine.analyze_and_sever` | 업스트림 호출자별 결정론적 차단 명령어(`gcloud scheduler jobs pause`, `gcloud eventarc triggers delete`, `gcloud run services update-traffic --to-zero`, `gcloud pubsub subscriptions modify-push-config`)와 다운스트림 서비스 계정 IAM 회수 명령어를 합성한다. |
| **FR-06** | `BR-06`, `BR-07` | `CryoArchiver.create_cryo_capsule` | 환경 변수 키 중 `KEY|SECRET|TOKEN|PASSWORD|BEARER` 패턴을 `<REDACTED_SECRET_MANAGER_REF>`로 살균한 뒤 Coldline 캡슐 매니페스트와 60초 부활 스크립트(`rehydrate.sh`)를 생성한다. |
| **FR-07** | `BR-08` | `CryoArchiver.build_graduation_package` | 상위 4% 안착 앱을 위한 Cloud Build 프로덕션 배포 명세와 5대 보안 하드닝 체크리스트(Secret Manager 90일 순환, Cloud/Model Armor, VPC-SC, SLO 알림)를 생성한다. |
| **FR-08** | `BR-07` | `CatalogVectorEngine.search_to_restore` | `CRYO_ARCHIVED` 상태 앱을 대상으로 자연어 검색을 수행하여 코사인 유사도 순위와 원클릭 부활 명령어(`gcloud storage cat .../rehydrate.sh \| bash`)를 반환한다. |
| **FR-09** | `BR-09`, `BR-10` | `GovernanceReceiptGenerator.render_markdown_report` | 회수된 월간 총 컴퓨트 비용에서 Coldline 보관료(캡슐당 월 `$0.02`)를 차감한 순 절감액(월 `$245.42`, 연 `$2,945.04`)과 회수된 인스턴스/NHI/IAM/트리거 지표를 `report.md`로 출력한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 5단계 거버넌스 시뮬레이션 결과, GQL 리니지 차단 명령어, 시크릿 살균 검증 내역, `rehydrate.sh` 부활 명령어 및 월간/연간 FinOps 순 절감액 영수증을 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 6개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 5초 이내 종료 코드 `0` 반환 및 `report.md` 생성 확인.
