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

# 기술 상세 설계서 (TDD): 사내 관문 SWG 헤더 주입 및 Context-Aware Access 단말기 인가 진단 (swg-tenant-access-guard)

본 문서는 `swg-tenant-access-guard` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 기능적 기술 요구 사항(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_arguments`) |
| **BR-02** (표준화된 자동 진단 체계) | **NFR-02** (비대화형 호환성) | **FR-02** (핵심 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`diagnose_swg_headers`, `diagnose_context_aware_access`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (실무자 조치 가이드 및 리소스 정리) | **NFR-03** (민감 정보 비식별화) | **FR-04** (직관적 콘솔 조치 가이드) | `diagnose.py` (`print_terminal_report`, `build_markdown_report`) |
| **BR-02** (자동 진단 및 리포트 영구 보존) | **NFR-04** (리포트 절대 경로 저장) | **FR-05** (마크다운 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링) | **NFR-03** (보안 및 거버넌스 규약) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 모의 데이터를 활용하여 실제 호출 없이 진단 로직을 사전 검증한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | Google Cloud 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지). |
| `--domain` | `str` | `ALLOWED_DOMAIN` 또는 `example-corp.com` | 사내 승인 허용 Google Workspace 도메인. |
| `--group-email` | `str` | `AUTHORIZED_GROUP_EMAIL` 또는 `gcp-authorized-users@example-corp.com` | Context-Aware Access 인가 관리자 보안 그룹 이메일. |
| `--json` | `bool` (`store_true`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `--org-id` | `str` | `TARGET_ORG_ID` 또는 활성 조직 | Google Cloud 조직 ID (미지정 시 `gcloud` 활성 조직 자동 감지). |
| `--proxy-url` | `str` | `SWG_PROXY_URL` 또는 `https://swg-proxy.internal.example-corp.com:8080` | 사내 관문 SWG 프록시 엔드포인트 URL. |

### 실전 호출 예시

```bash
# 1. 가상 모의 데이터로 SWG 헤더 및 Context-Aware Access 4대 통제 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 조직 및 사내 도메인, 관문 프록시 URL 지정 실측 진단
python diagnose.py --org-id 123456789012 --domain example-corp.com --group-email gcp-admins@example-corp.com --proxy-url https://swg.internal.example-corp.com:8080

# 3. CI/CD 보안 감사 파이프라인용 JSON 결과 추출
python diagnose.py --org-id 123456789012 --domain example-corp.com --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `TARGET_ORG_ID` | 테넌트 제한 및 CAA 정책 점검 대상 Google Cloud 조직 ID | 미지정 시 `gcloud organizations list` 활성 조직 자동 감지 |
| `ALLOWED_DOMAIN` | `X-GoogApps-Allowed-Domains` 검증 대상 사내 허용 도메인 | `example-corp.com` |
| `AUTHORIZED_GROUP_EMAIL` | CAA 단말기 정책이 바인딩된 인가 관리자 보안 그룹 이메일 | `gcp-authorized-users@example-corp.com` |
| `SWG_PROXY_URL` | 아웃바운드 HTTP 헤더 주입 검증 대상 사내 SWG 프록시 URL | `https://swg-proxy.internal.example-corp.com:8080` |
| `PROJECT_ID` | 보조 컨텍스트 조회용 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--config`, `--domain`, `--dry-run`, `--group-email`, `--json`, `--org-id`, `--project`, `--proxy-url`) > `.env` > `gcloud config` 활성 설정 순으로 대상 조직 및 프록시 정보를 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | SWG의 `X-GoogApps-Allowed-Domains`, `X-Goog-Allowed-Resources` 헤더 주입 상태와 Access Context Manager 단말기 접근 레벨 및 보안 그룹 바인딩을 점검해 `PASS`, `WARNING`, `FAIL`을 판정한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 네트워크 및 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준), base64url 인코딩 헤더 권장값 및 Access Context Manager 복구 명령어를 출력한다. |
| **FR-05** | **BR-02** | **마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기** | 진단 실행 시 터미널 출력과 동일한 항목별 진단 결과 및 설정 가이드를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다. |
| **FR-06** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | Access Context Manager 연계 인프라 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=swg-tenant-access-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 4대 핵심 통제(도메인 제한, 테넌트 제한, CAA 단말기 정책, 그룹 바인딩) 판정 결과와 SWG 프록시 헤더 스니펫을 담은 Markdown 리포트를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 8개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.
