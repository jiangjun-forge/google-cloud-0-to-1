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

# 기술 상세 설계서 (TDD): 온프레미스 대용량 영상 STS 보안 전송 파이프라인 진단기 (storage-transfer-secure-uploader)

본 문서는 `storage-transfer-secure-uploader` 도구의 요구 사항 추적성 매핑, CLI 호출 옵션 상세 명세, 환경 변수 계층형 폴백 규격, 기능적 기술 요구 사항(FR) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 시스템 런타임 토폴로지 및 비기능 거버넌스 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_args`, `detect_project_id`) |
| **BR-02** (표준화된 자동 진단 체계) | **NFR-02** (비대화형 호환성) | **FR-02** (핵심 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_bucket_security`, `check_agent_pool`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (실무자 조치 가이드 및 리소스 정리) | **NFR-03** (민감 정보 비식별화) | **FR-04** (직관적 콘솔 조치 가이드) | `diagnose.py` (`print_report`, `build_markdown_report`) |
| **BR-02** (자동 진단 및 리포트 영구 보존) | **NFR-04** (리포트 절대 경로 저장) | **FR-05** (마크다운 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링) | **NFR-03** (보안 및 거버넌스 규약) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (`store_true`) | `False` | 실제 GCP API 호출 없이 모의 전송 시나리오 데이터로 가상 실행한다. |
| `--config` | `bool` (`store_true`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 활성 프로젝트 | 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 기본 프로젝트 사용). |
| `-a`, `--agent-pool` | `str` | `AGENT_POOL` 또는 `on-prem-posix-pool` | Storage Transfer Service 온프레미스 에이전트 풀 이름. |
| `--bandwidth-limit` | `int` | `BANDWIDTH_LIMIT_MB` 또는 `100` | 전송 대역폭 제한 (MB/s 단위, 기본값: `100`). |
| `-b`, `--bucket` | `str` | `TARGET_BUCKET` 또는 `secure-media-archive` | 타깃 Cloud Storage 버킷 이름. |

### 실전 호출 예시

```bash
# 1. 가상 모의 데이터로 5대 보안 전송 사전 점검 및 gcloud 전송 가이드 시뮬레이션
python diagnose.py --dry-run

# 2. 특정 프로젝트의 타깃 버킷과 온프레미스 에이전트 풀을 50 MB/s 제한으로 점검
python diagnose.py --project my-media-project --bucket my-secure-video-bucket --agent-pool factory-posix-pool --bandwidth-limit 50

# 3. 대화형 마법사로 버킷 및 에이전트 풀 설정 저장 후 실행
python diagnose.py --config && python diagnose.py
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `TARGET_BUCKET` | 암호화 및 공개 접근 차단 점검 대상 Cloud Storage 버킷 이름 | `secure-media-archive` |
| `AGENT_POOL` | 온프레미스 Storage Transfer Service 에이전트 풀 이름 | `on-prem-posix-pool` |
| `BANDWIDTH_LIMIT_MB` | 아웃바운드 전송 대역폭 상한 (MB/s) | `100` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자(`--agent-pool`, `--bandwidth-limit`, `--bucket`, `--config`, `--dry-run`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 리소스를 자동 확정한다. |
| **FR-02** | **BR-02** | **핵심 운영 지표 및 설정 상태 정밀 진단** | 타깃 버킷의 공개 접근 차단(PAP), 서울 리전 Cloud KMS CMEK 바인딩, STS 에이전트 풀 연결 상태 및 대역폭 제한 구성을 점검해 `PASS`, `WARN`, `FAIL` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **직관적 콘솔 조치 가이드 및 리소스 정리 안내** | 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준)과 `gcloud transfer jobs create` 보안 전송 명령어를 출력한다. |
| **FR-05** | **BR-02** | **마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기** | 진단 실행 시 터미널 출력과 동일한 5대 단계 점검 현황 및 전송 가이드를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다. |
| **FR-06** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | STS 연계 인프라 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=storage-transfer-secure-uploader`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 5대 보안 전송 단계별 판정 표와 에이전트 풀 생성, 버킷 PAP/CMEK 강제, `posix-to-gcs` 전송 작업 명령어를 담은 Markdown 리포트를 덮어쓰기 저장한다.
- **CLI 도움말 검증**: `python diagnose.py --help` 실행 시 6개 CLI 옵션과 설명이 오류 없이 출력되어야 한다.
- **가상 실행 스모크 검증**: `python diagnose.py --dry-run` 실행 시 종료 코드 `0`으로 완료되고 `report.md`가 생성되어야 한다.
