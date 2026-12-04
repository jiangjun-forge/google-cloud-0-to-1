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

# Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단기

Google Antigravity(데스크톱, CLI, IDE 확장 프로그램) 환경에서 Cloud Logging 인퍼런스 로그를 기반으로 개발자별 토큰 소비량 및 호출 횟수를 실시간 분석하고, 일일/주간 쿼터 캡(Cap) 초과자를 식별하여 프로젝트 IAM 마커 역할 기반의 안전한 통제 처방을 제공하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 전사 개발자에게 Google Antigravity를 배포했으나 특정 사용자가 과도하게 토큰을 소비하여 전체 풀링 쿼터가 조기 소진된다.
- [ ] Google Cloud 콘솔에서 프로젝트 총량만 보이고 개발자 개인별 토큰(Prompt / Candidate) 소모량 현황을 파악하기 어렵다.
- [ ] 개발자별로 일일 쿼터 상한(예: 500만 토큰)을 설정하고 초과자를 식별하여 접근을 안전하게 일시 제어하고자 한다.
- [ ] Google 그룹(`group:`)이나 상위 조직 상속 권한 사용자와 개별 바인딩(`user:`) 사용자를 구분하여 통제 가능 여부를 사전에 파악하고 싶다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
================================================================================================
 [Google Antigravity 사용자별 사용량 모니터링 및 쿼터 캡 진단 리포트]
================================================================================================
대상 프로젝트 ID    : sample-project-id
쿼터 집계 주기      : daily (UTC 기준)
토큰 상한 임계치(Cap): 5,000,000 토큰 | 요청 상한 임계치(Cap): 1,000 회
진단 모드           : 모의 실행 (Dry-run)
------------------------------------------------------------------------------------------------
[1. 전사 Antigravity 사용량 및 쿼터 캡 요약 지표]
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

### 진단 실행 최소 IAM 권한 및 필수 API
```bash
gcloud services enable logging.googleapis.com businessaicode.googleapis.com
```

| 역할 (Role) | 설명 |
| :--- | :--- |
| `roles/logging.viewer` | Cloud Logging 인퍼런스 로그(`businessaicode.googleapis.com`) 조회 권한 |
| `roles/serviceusage.serviceUsageViewer` | 필수 API 활성화 상태 사전 점검 권한 |
| `roles/resourcemanager.viewer` | 프로젝트 IAM 정책 및 사용자 바인딩 상태 확인 권한 |

### 주요 조치 및 관리 콘솔
- **직접 통제 가능 초과자 조건부 만료 차단**: 기본 역할(`roles/discoveryengine.agentspaceUser`) 해제 후 익일 자정(`00:00 UTC`) 자동 만료 조건식이 결합된 `roles/CustomAntigravityCapBlocked` 역할을 부여한다.
- **그룹 바인딩 계정 수동 거버넌스**: `NOT_ENFORCEABLE` 계정은 Google Workspace / Cloud Identity 관리 콘솔 ( https://admin.google.com )에서 개발팀 그룹 제외 및 인퍼런스 메타데이터 로깅 활성화 여부를 확인한다.
- **Cloud Logging 콘솔**: 인퍼런스 로그 및 Log Analytics 조회 ( https://console.cloud.google.com/logs/query ).
- **배치 자동화 리소스 4대 필수 라벨**: Cloud Scheduler 및 Cloud Run 잡 배포 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=antigravity-user-quota-cap,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 읽기 전용 진단 도구이므로 별도의 클라우드 인프라 자원을 생성하지 않으며, 추가 삭제 절차가 필요하지 않다.
