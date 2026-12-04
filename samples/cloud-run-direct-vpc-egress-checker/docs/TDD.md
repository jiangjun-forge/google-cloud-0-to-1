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

# 기술 상세 설계서 (TDD): Cloud Run Direct VPC Egress 구성 및 네트워크 연결성 진단기

본 문서는 `cloud-run-direct-vpc-egress-checker`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-05`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (현장 장애 및 리스크 사전 탐지) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (서브넷 IP, PGA, NAT 정합성 정밀 진단) | `diagnose.py` (`check_subnet_ip_exhaustion`, `check_nat_routing`) |
| **BR-02** (표준화된 자동 진단 체계 구축) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_scenario`, `--dry-run`) |
| **BR-04** (실무자 조치 가이드 및 리포트 안내) | **NFR-03** (보안 규약 준수) | **FR-04** (Direct VPC 전환 및 콘솔 조치 가이드) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (자원 거버넌스 라벨링 표준 준수) | **NFR-04** (자원 거버넌스 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 인프라 데이터로 가상 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 점검 대상 GCP 프로젝트 ID를 지정한다. |
| `-r`, `--region` | `str` | `asia-northeast3` | Cloud Run 배포 및 점검 리전을 지정한다. |
| `-s`, `--service` | `str` | `SERVICE_NAME` 또는 전체 서비스 | 점검 대상 Cloud Run 서비스 이름을 지정한다 (미지정 시 리전 내 전수 점검). |

### 실전 호출 예시

```bash
# 1. 가상 시나리오(4개 서비스)로 Direct VPC Egress 정합성 진단 시뮬레이션
python diagnose.py --dry-run

# 2. 서울 리전 내 모든 Cloud Run 서비스의 VPC 이그레스 및 서브넷 IP 전수 점검
python diagnose.py -p my-prod-project -r asia-northeast3

# 3. 특정 단일 Cloud Run 서비스의 Direct VPC Egress, PGA, Cloud NAT 집중 진단
python diagnose.py -p my-prod-project -r asia-northeast3 -s payment-gateway-prod
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Cloud Run 배포 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `SERVICE_NAME` | 단일 점검 대상 Cloud Run 서비스 이름 | 미지정 시 리전 내 모든 서비스 전수 점검 |
| `VPC_NETWORK` | Direct VPC Egress 전환 처방용 권장 VPC 네트워크 이름 | 기본 플레이스홀더 또는 활성 네트워크 자동 감지 |
| `SUBNET_NAME` | Direct VPC Egress 전환 처방용 권장 서브넷 이름 | 서비스 연결 서브넷 자동 감지 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-02** | **계층형 환경 설정 및 리소스 자동 탐지** | CLI 인자 > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 프로젝트, 리전, 대상 서비스를 확정한다. |
| **FR-02** | **BR-01** | **이그레스, 서브넷 IP, PGA, Cloud NAT 교차 진단** | Cloud Run 서비스별 이그레스 유형(`CONNECTOR` 대 `DIRECT_VPC`), 서브넷 CIDR 가용 IP 대비 `maxScale` 비율, `privateIpGoogleAccess` 활성화, `all-traffic` 라우팅 시 Cloud NAT 매핑 여부를 점검해 `OK`/`WARNING`/`CRITICAL` 등급을 판정한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 4개 서비스 시뮬레이션 데이터로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **Direct VPC 전환 및 콘솔 조치 가이드 생성** | `--clear-vpc-connector` 전환 명령, `--enable-private-ip-google-access` 명령, Cloud NAT 생성 명령 및 콘솔 Bare URL을 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 라벨링 적용** | Cloud Run 서비스 업데이트 및 테스트 인프라 처방 명령에 4대 표준 라벨을 누락 없이 주입한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 서비스별 이그레스 현황 표, 서브넷 IP 고갈 위험 및 PGA/NAT 상세 판정, Direct VPC Egress 전환 gcloud 명령어를 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 5개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.
