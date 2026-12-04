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

# 기술 상세 설계서 (TDD): Compute Engine 하드웨어 예약 및 CUD 용량 보장 통합 진단기

본 문서는 `gce-reservation-guard` 도구의 CLI 인터페이스, 환경 변수 폴백 규격, 기능 요구 사항(FR-01~) 및 산출물 검증 기준을 정의한다. 비즈니스 배경은 [BRD](BRD.md)에서, 4계층 시스템 토폴로지와 시퀀스 다이어그램 및 비기능 거버넌스(NFR-01~)는 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (스톡아웃 감사 로그 역추적) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (스톡아웃 감사 로그 분석) | `diagnose.py` (`query_stockout_audit_logs`) |
| **BR-02** (CUD 대조 및 무방비 약정 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (CUD 약정 및 온디맨드 Reservation 대조) | `diagnose.py` (`check_cud_reservation_coverage`) |
| **BR-03** (Future Reservation 미제출 검출) | **NFR-02** (가상 모드 지원) | **FR-03** (Future Reservation 상태 파싱 및 미제출 탐지) | `diagnose.py` (`audit_future_reservations`) |
| **BR-04** (자동 리포트 및 조치 처방) | **NFR-03** (민감 정보 비식별화) | **FR-04** (마크다운 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (표준 리소스 라벨링 적용 의무화) | **NFR-04** (표준 리소스 라벨링 준수) | **FR-02, FR-04** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | flag (`bool`) | `False` | 실제 GCP 호출 없이 시뮬레이션 데이터로 가상 진단을 실행한다. |
| `--config` | flag (`bool`) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env`에 자동 저장한다. |
| `-p`, `--project` | `str` | `""` (환경 변수 또는 활성 프로젝트) | 진단 대상 GCP 프로젝트 ID(미지정 시 활성 프로젝트 자동 감지). |
| `-d`, `--days` | `int` | `14` | 스톡아웃 에러 감사 로그 조회 기간(일 단위). |
| `--json` | flag (`bool`) | `False` | 진단 결과를 JSON 형식으로 표준 출력한다. |
| `-m`, `--machine-families` | `str` | `n4,n2,g2,a2` | 점검 대상 머신 패밀리 목록(콤마 구분). |
| `-r`, `--region` | `str` | `asia-northeast3` | 점검 대상 리전. |

### 실전 호출 예시

```bash
# 1. 가상 실행 스모크 테스트
python diagnose.py --dry-run

# 2. 최근 30일간 서울 리전 GPU(g2, a2) 용량 보장 진단
python diagnose.py -p my-prod-proj -r asia-northeast3 -m g2,a2 -d 30

# 3. 자동화 파이프라인용 JSON 출력
python diagnose.py --dry-run --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

설정값은 다음 5단계 우선순위로 확정된다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

| 환경 변수 키 | 용도 | 폴백 기준 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | `-p`/`--project` > `.env` > `gcloud config get-value project` > 대화형 선택 |
| `REGION` | 점검 대상 리전 | `-r`/`--region` > `.env` > `gcloud config get-value compute/region` > `asia-northeast3` |
| `MACHINE_FAMILIES` | 점검 대상 머신 패밀리 목록(콤마 구분) | `-m`/`--machine-families` > `.env` > 기본값 `n4,n2,g2,a2` |
| `INSPECT_DAYS` | 스톡아웃 감사 로그 조회 기간(일) | `-d`/`--days` > `.env` > 기본값 `14` |

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 스톡아웃 감사 로그 분석
- `jsonPayload.event_subtype="compute.instances.insert"` 및 `protoPayload.status.message:"ZONE_RESOURCE_POOL_EXHAUSTED"` 필터를 통해 최근 실패 이벤트를 추출한다.

### FR-02: CUD 약정 및 온디맨드 Reservation 대조 엔진
- `gcloud compute commitments list` 및 `gcloud compute reservations list` 결과를 파싱하여 CUD vCPU 총량과 Reservation vCPU 총량을 비교하고 커버리지를 계산한다.

### FR-03: Future Reservation 상태 파싱 및 미제출 탐지
- `gcloud compute future-reservations list` 결과를 분석하여 `status == "DRAFTING"`인 항목에 대해 즉시 실행 가능한 `gcloud compute future-reservations submit` 명령어를 생성한다.

### FR-04: 마크다운 리포트 (`report.md`) 자동 생성
- 터미널 출력 결과, 무방비 약정 진단, 4대 표준 라벨이 포함된 예약 생성 명령어 및 FR 제출 가이드를 표준 마크다운 리포트로 자동 생성 및 덮어쓰기한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 실행 시 동일 디렉터리에 `report.md`를 자동 생성 및 덮어쓰기하며, 스톡아웃 감사 로그 요약, CUD 대 예약 커버리지 표, 미제출 FR 목록 및 복구 명령어를 포함한다.
- **스모크 테스트 검증**:
  - `python diagnose.py --help` 실행 시 종료 코드 0과 함께 전체 CLI 옵션이 출력되어야 한다.
  - `python diagnose.py --dry-run` 실행 시 외부 API 호출 없이 `sample-project-id` 가명으로 `report.md`가 정상 생성되어야 한다.
