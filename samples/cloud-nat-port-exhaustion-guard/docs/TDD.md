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

# 기술 상세 설계서 (TDD): Cloud NAT 포트 고갈 및 사일런트 패킷 드롭 진단기

본 문서는 `cloud-nat-port-exhaustion-guard`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-04`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_nat_telemetry`, `audit_port_exhaustion`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_telemetry`, `--dry-run`) |
| **BR-04**, **BR-05** (조치 가이드 및 라벨링) | **NFR-04** (자원 거버넌스 라벨) | **FR-04** (콘솔 조치 가이드, 커널 튜닝 및 리소스 정리 안내) | `diagnose.py` (`generate_markdown_report`), `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 인프라 데이터로 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 점검 대상 GCP 프로젝트 ID를 지정한다. |
| `-d`, `--days` | `int` | `7` | Cloud Monitoring 메트릭 조회 기간을 일 단위로 지정한다. |
| `--nat` | `str` | `NAT_NAME` 또는 자동 감지 | 점검 대상 Cloud NAT 게이트웨이 이름을 지정한다. |
| `-r`, `--region` | `str` | `asia-northeast3` | 점검 대상 인프라 리전을 지정한다. |
| `--router` | `str` | `ROUTER_NAME` 또는 자동 감지 | 점검 대상 Cloud Router 이름을 지정한다. |

### 실전 호출 예시

```bash
# 1. 가상 인프라 텔레메트리로 포트 고갈 및 드롭 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 서울 리전의 특정 Cloud Router 및 Cloud NAT 게이트웨이를 14일 기준으로 정밀 진단
python diagnose.py -p my-prod-project -r asia-northeast3 --router cr-prod-seoul --nat nat-gw-prod -d 14

# 3. 프로젝트 활성 설정 기반으로 최근 30일 NAT 포트 사용 추이 자동 탐지
python diagnose.py -d 30
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Cloud Router 및 Cloud NAT 배포 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `ROUTER_NAME` | 점검 대상 Cloud Router 이름 | 리전 내 활성 Cloud Router 자동 감지 또는 대화형 선택 |
| `NAT_NAME` | 점검 대상 Cloud NAT 게이트웨이 이름 | 선택된 Cloud Router 하위 NAT 게이트웨이 자동 감지 |
| `LOOKBACK_DAYS` | 모니터링 시계열 조회 기간(일) | 기본값 `7` 적용 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 리전, Cloud Router, Cloud NAT 게이트웨이를 자동 확정한다. |
| **FR-02** | **BR-01** | **핵심 운영 지표 및 설정 상태 정밀 진단** | Cloud NAT 구성(`minPortsPerVm`, DPA 활성화)과 Cloud Monitoring 시계열(`allocated_ports`, `dropped_sent_packets_count`)을 교차 분석하여 `CRITICAL`(드롭 발생), `WARNING`(80% 초과), `PASS` 등급을 산출한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04, BR-05** | **콘솔 조치 가이드, 커널 튜닝 및 라벨링 처방** | `--min-ports-per-vm` 상향 gcloud 명령어, Linux 커널 `net.ipv4.tcp_syn_retries=6` 설정, 4대 표준 라벨 및 콘솔 Bare URL을 `report.md`에 출력한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: Cloud NAT 게이트웨이별 포트 점유율, `OUT_OF_RESOURCES` 드롭 건수, 위험 등급, gcloud 조정 명령어 및 Linux 커널 튜닝 가이드를 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 7개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.
