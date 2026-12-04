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

# Gemini Enterprise In-Chat Factory: 실시간 데이터 커넥터 리졸버 모듈 (gemini-enterprise-factory-connector)

`Gemini Enterprise In-Chat Factory`의 실시간 기간계 데이터 커넥터 연동 모듈이다. 정적 카탈로그에 의존하지 않고 사용자가 입력한 커넥터 명칭(`OneDrive`, `Notion`, `Jira` 등)을 기반으로 실시간 Google Cloud 공식 커넥터 가이드와 스키마를 검색 및 파싱한 뒤, 대화형 파라미터 수집 및 대상 GCP 프로젝트 실연동(`DataStore` 및 `DataConnector` 생성, 엔진 바인딩)까지 수행한다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 본 모듈 도입 대상이다:
- [ ] **기간계 데이터 파편화**: 사내 지식이 Jira, Confluence, Salesforce, SharePoint 등 여러 SaaS에 분산되어 AI 검색 단일 뷰 구성이 어려운 경우
- [ ] **인증 프로토콜 복잡성**: 데이터 소스마다 OAuth 2.0, API Token, JWT 등 인증 규격이 달라 커넥터 매니페스트 작성에 시간이 과다 소모되는 경우
- [ ] **문서 레벨 권한(ACL) 유실 우려**: 원본 SaaS의 사용자별 열람 권한이 동기화되지 않아 기밀 정보 노출 위험이 있는 경우
- [ ] **증분 색인 미흡**: 변경 데이터가 정기적으로 반영되지 않아 AI 에이전트가 과거 정보로 답변하는 경우

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
===========================================================================
  Gemini Enterprise 데이터 커넥터 스캐폴더 (gemini-enterprise-factory-connector)
===========================================================================
[*] 활성 프로젝트    : sample-project-id | 리전: global | GE App: sample-ge-app-id
[*] 실행 모드        : 가상 실행 (--dry-run)
[단계 1/3] 커넥터 스펙 컴파일: Confluence Cloud (OAUTH2_CLIENT_CREDENTIALS, ACL 동기화)
[단계 2/3] Discovery Engine Data Store 매니페스트 합성: ds-collab-confluence-wiki-sample-p
[단계 3/3] 서비스 계정 IAM 권한 및 GE App 바인딩 진단: PASS (Simulated)
[성공] 마크다운 진단 보고서가 저장되었습니다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 실행
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--connector`, `--params-json`, `--apply` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 용도 |
| :--- | :--- |
| `roles/discoveryengine.admin` | Discovery Engine Data Store 생성, 스케줄 설정 및 엔진 바인딩 |
| `roles/iam.serviceAccountUser` | 커넥터 실행 대행 서비스 계정(`ge-connector-sa`) 가장 실행 |

- **Discovery Engine 데이터 저장소 콘솔**: 데이터 저장소 및 커넥터 상태 확인 ( https://console.cloud.google.com/gen-app-builder/data-stores )
- **Gemini Enterprise App 관리 콘솔**: 바인딩된 데이터 저장소 확인 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- **IAM 및 서비스 계정 콘솔**: 대행 서비스 계정 역할 확인 ( https://console.cloud.google.com/iam-admin/iam )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-connector,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(BR-01~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 2-Tier 인증 보안 경계 및 NFR 규약
- [기술 상세 설계서 (TDD)](docs/TDD.md): 전체 CLI 옵션 명세, 환경 변수 폴백, 기능 구현(FR-01~) 및 검증 기준

---

## 5. 리소스 정리 (Teardown) 안내

생성된 테스트 데이터 저장소를 정리할 때 아래 명령어를 순차 실행한다:
```bash
# 1. Gemini Enterprise app에서 Data Store 바인딩 해제
curl -X POST \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \
    -H "Content-Type: application/json" \
    "https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_ID}/locations/${LOCATION}/collections/default_collection/engines/${GE_APP_ID}:unbindDataStore" \
    -d '{"dataStoreId": "'${DATA_STORE_ID}'"}'

# 2. Discovery Engine Data Store 삭제
gcloud beta discovery-engine data-stores delete "${DATA_STORE_ID}" \
    --project="${PROJECT_ID}" \
    --location="${LOCATION}" --quiet
```
