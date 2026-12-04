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

# 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기 (app-lifecycle-manager)

현업 바이브 코딩과 노코드 빌더로 대량 생성된 사내 AI 앱(웹앱 SPA, `Agent Engine`, `Cloud Run` API)의 중복 개발을 `BigQuery Vector Search`(Gemini 임베딩 모델)와 `Knowledge Catalog`로 사전 차단하고, 호출 텔레메트리(`Hit-Count & TTL`)와 `BigQuery Graph`(`GQL`) 리니지 역추적으로 유휴 1회성 앱(96% 코호트)은 `Cloud Storage Coldline` 타임캡슐(`rehydrate.sh`)로 동결하며 고빈도 핵심 앱(4% 코호트)은 프로덕션으로 승격시키는 5단계 생애 주기 관리 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 현업 부서에서 바이브 코딩이나 노코드 빌더로 수백 개 이상의 웹앱, 에이전트, 단건 API를 만들었으나 유사 앱 검색이 불가하여 중복 개발이 반복된다.
- [ ] 1회성 보고나 해커톤 종료 후 호출 수가 0~1회(`Hit Count <= 1`)인 유휴 앱이 방치되어 최소 인스턴스 비용과 비인간 서비스 계정(NHI) 보안 표면이 누적된다.
- [ ] 업스트림에서 어떤 `Cloud Scheduler`, `Eventarc`, `Workflows`, `Pub/Sub` 또는 타 에이전트(A2A)가 호출 중인지 블라스트 반경을 몰라 유휴 서비스를 정리하지 못한다.
- [ ] 단순 삭제 시 지식 자산 소실이 우려되어 자연어 검색 한 번으로 60초 안에 원상 복구(`rehydrate.sh`)되는 콜드라인 절전 아키텍처가 필요하다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
========================================================================================================
 엔터프라이즈 AI 앱 생애 주기 및 콜드라인 냉동 거버넌스 진단기 (app-lifecycle-manager)
 대상 프로젝트: sample-project-id | 기준 리전: asia-northeast3 | 모드: Dry-Run (가상 시뮬레이션)
========================================================================================================
[1/5] 시맨틱 중복 생성 방지 게이트 -> 매칭: tax-precedent-spa-001 (유사도 0.9800 -> REHYDRATE_CRYO)
[2/5] Hit-Count & TTL 파레토 분류 -> 냉동 4건 | 승격 1건 | 기 냉동 1건 | 활성 유지 1건
[3/5] BigQuery Graph (GQL) 리니지 역추적 -> 업스트림 트리거 5건 차단 및 NHI IAM 5건 회수 검증 완료
[4/5] Coldline 타임캡슐 및 rehydrate.sh 합성 -> 평문 시크릿 4건 마스킹 완료
[5/5] 자연어 복원 검색 및 FinOps/SecOps 영수증 -> 월간 순 절감액: $245.42/월 (연간 $2,945.04)
[완료] samples/app-lifecycle-manager/report.md 생성 완료
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 대상 서비스 | 최소 요구 IAM 역할 (Role) | 주요 용도 |
| :--- | :--- | :--- |
| **Cloud Run / Monitoring** | `roles/run.viewer`, `roles/monitoring.viewer` | 사내 AI 앱 인벤토리 및 14일/30일 호출 수(`request_count`) 조회 |
| **BigQuery (Vector & Graph)** | `roles/bigquery.dataViewer`, `roles/bigquery.jobUser` | `VECTOR_SEARCH` 중복 검사 및 `app_lineage_graph` GQL 리니지 조회 |
| **Knowledge Catalog** | `roles/dataplex.catalogViewer` | 전사 AI 앱 거버넌스 Aspect(`lifecycle_stage`, `ttl_days`) 조회 |
| **Cloud Storage** | `roles/storage.objectAdmin` (냉동 실행 시) | Coldline 타임캡슐 매니페스트 및 `rehydrate.sh` 아카이빙/복원 |

### 주요 조치 및 관리 콘솔
- **BigQuery 콘솔**: 벡터 검색 및 프로퍼티 그래프 조회 ( https://console.cloud.google.com/bigquery )
- **Knowledge Catalog 콘솔**: 전사 AI 앱 Aspect 거버넌스 조회 ( https://console.cloud.google.com/dataplex/search )
- **Cloud Storage 콘솔**: Coldline 타임캡슐 아카이브 관리 ( https://console.cloud.google.com/storage/browser )
- **리소스 생성 4대 필수 라벨**: Coldline 버킷 및 거버넌스 리소스 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=app-lifecycle-manager,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

실습 또는 검증 목적으로 생성한 콜드라인 아카이브 버킷과 BigQuery 거버넌스 데이터셋을 정리할 때에는 아래 명령어를 실행한다:

```bash
gcloud storage rm --recursive gs://YOUR_PROJECT_ID-onetime-archive
bq rm -r -f -d YOUR_PROJECT_ID:app_governance
```
