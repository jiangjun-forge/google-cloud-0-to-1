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

# 기술 상세 설계서 (TDD): Gemini Enterprise 사내망 방화벽 FQDN 연결 진단기 (gemini-enterprise-fqdn-checker)

본 문서는 와일드카드 도메인 등록이 불가한 사내망 환경에서 Gemini Enterprise App 정상 구동에 필요한 필수 FQDN의 DNS 해석 및 TCP 443 TLS 연결성을 병렬 진단하고 방화벽 허용 명세를 생성하는 `gemini-enterprise-fqdn-checker`의 CLI 옵션, 환경 변수, 기능 구현 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)에서, 시스템 토폴로지와 시퀀스 및 비기능 거버넌스 규약은 [SDD](SDD.md)에서 다룬다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (BR-*) | SDD (NFR-*) | TDD (FR-*) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 카테고리 필터) | **NFR-02** (비대화형 환경 호환성) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` |
| **BR-02** (Exact FQDN 443 연결성 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-02** (병렬 DNS 해석 및 TCP 443 TLS 프로브) | `diagnose.py` |
| **BR-03** (가상 실행 스모크 테스트 지원) | **NFR-03** (민감 정보 비식별화) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` |
| **BR-04** (방화벽 오픈 명세 및 조치 가이드) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-04** (직관적 콘솔 조치 가이드 및 방화벽 명세) | `diagnose.py`, `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-04** (4대 표준 리소스 라벨링) | **FR-05** (4대 필수 표준 라벨링 주입) | `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 통신 없이 모의 방화벽 차단 시나리오 진단 |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 자동 감지 | 대상 Google Cloud 프로젝트 ID |
| `--category` | `str` (`Core API`, `Auth & Session`, `Static Assets`, `User Content`) | `None` (전체) | 특정 FQDN 카테고리만 한정 진단 |
| `--json` | `bool` (플래그) | `False` | 진단 결과를 JSON 포맷으로 표준 출력 |
| `--timeout` | `float` | `PROBE_TIMEOUT_SECONDS` 또는 `2.0` | 개별 FQDN 소켓 및 TLS 연결 타임아웃 (초 단위) |

### 실전 호출 예시

```bash
# 1. Core API 카테고리만 3.0초 타임아웃으로 집중 진단
python diagnose.py --category "Core API" --timeout 3.0

# 2. CI/CD 자동 헬스 체크용 JSON 포맷 출력
python diagnose.py --json --timeout 2.0

# 3. 특정 프로젝트 기준 방화벽 허용 명세 및 report.md 생성
python diagnose.py -p my-gcp-project --timeout 2.5

# 4. 외부 통신 없이 모의 차단 시나리오로 JSON 출력 검증
python diagnose.py --dry-run --json
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 규칙 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | `-p`/`--project` 미지정 시 `gcloud config get-value project` 자동 감지 |
| `PROBE_TIMEOUT_SECONDS` | 개별 FQDN 연결 타임아웃 (초) | `--timeout` 미지정 시 참조, 최종 기본값 `2.0` |

### 5단계 계층형 폴백 우선순위
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 카테고리 필터** | CLI 인자(`--category`, `--config`, `--dry-run`, `--json`, `-p`/`--project`, `--timeout`) > `.env` > `gcloud config` 활성 설정 순으로 옵션을 확정한다. |
| **FR-02** | **BR-02** | **Exact FQDN 병렬 DNS 및 TLS/443 진단** | Core API, Auth & Session, Static Assets, User Content 범주의 필수 FQDN에 대해 병렬 DNS 해석(`getaddrinfo`)과 TCP 443 TLS 핸드셰이크를 계측하여 정상(`PASS`), 차단(`FAIL`)을 판정한다. |
| **FR-03** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 소켓 통신을 우회하고 내장된 모의 차단 시나리오로 전체 진단 리포트를 1초 내에 출력한다. |
| **FR-04** | **BR-04** | **방화벽 허용 명세 및 조치 가이드 출력** | 차단된 FQDN 목록, SWG 프록시 화이트리스트 및 Cloud Next Generation Firewall `gcloud` 허용 명령어를 터미널과 `report.md`에 출력한다. |
| **FR-05** | **BR-05** | **사내 거버넌스 4대 필수 표준 라벨링 주입** | 방화벽 정책 및 관련 클라우드 리소스 생성 명령에 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=gemini-enterprise-fqdn-checker`, `env=sample`, `created-by=customer-engineer`)을 반영한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 리포트 (`report.md`)**: 실행 시 현재 디렉터리에 자동 생성 및 덮어쓰기되며, 카테고리별 FQDN 연결성 표(DNS, TLS/443, RTT 지연), 차단 FQDN 목록, 보안팀 제출용 방화벽 허용 명세를 포함한다.
- **검증 절차**:
  - `python diagnose.py --help`: 전체 6개 CLI 플래그와 도움말 출력 정상 확인
  - `python diagnose.py --dry-run`: 외부 소켓 통신 없이 종료 코드 0 반환 및 모의 차단 시나리오 기반 `report.md` 생성 확인
