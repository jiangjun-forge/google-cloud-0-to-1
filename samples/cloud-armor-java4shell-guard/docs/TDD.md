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

# 기술 상세 설계서 (TDD): Cloud Armor 기반 Java4Shell (CVE-2026-114938) 가상 패치 및 노출 진단기

본 문서는 `cloud-armor-java4shell-guard`의 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 규격, 기능적 기술 요구 사항(`FR-01`~`FR-05`) 및 검증 기준을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 4계층 런타임 토폴로지, 시퀀스 다이어그램 및 비기능 규약은 [SDD](SDD.md)를 참고한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (노출 워크로드 및 WAF 방어 공백 탐지) | **NFR-01** (최소 IAM 읽기 전용) | **FR-01**, **FR-02** (계층형 설정 탐색 및 워크로드/정책 교차 진단) | `diagnose.py` (`scan_exposed_workloads`, `audit_security_policies`) |
| **BR-02** (Cloud Armor CEL 실환경 함정 감사) | **NFR-02** (비대화형 호환성) | **FR-03** (CEL 4대 실환경 함정 및 하위 표현식 한도 검출) | `diagnose.py` (`inspect_cel_pitfalls`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화) | **FR-04** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_diagnostics`, `--dry-run`) |
| **BR-04** (단계별 배포 순서 및 근본 조치 가이드) | **NFR-04** (자원 거버넌스 라벨) | **FR-05** (표준 조치 CLI, Preview 검증 및 Teardown 가이드 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (자원 거버넌스 라벨링 표준 준수) | **NFR-04** (자원 거버넌스 준수) | **FR-05** (4대 표준 라벨 포함 CLI 처방 생성) | `README.md`, `diagnose.py`, `report.md` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (플래그) | `False` | 실제 GCP API 호출 없이 모의 데이터로 진단 시뮬레이션을 실행한다. |
| `--config` | `bool` (플래그) | `False` | 사내 환경 대화형 설정 마법사를 실행하고 `.env` 파일에 자동 저장한다. |
| `-p`, `--project` | `str` | `PROJECT_ID` 또는 `gcloud` 활성 프로젝트 | 점검 대상 GCP 프로젝트 ID를 지정한다. |
| `--backend-service` | `str` | `BACKEND_SERVICE` 또는 자동 감지 | 점검 대상 External ALB Backend Service 이름을 지정한다. |
| `--policy` | `str` | `CLOUD_ARMOR_POLICY` 또는 자동 감지 | 점검 대상 Cloud Armor Security Policy 이름을 지정한다. |
| `-r`, `--region` | `str` | `asia-northeast3` | 워크로드 점검 대상 리전을 지정한다. |

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션으로 노출 워크로드 및 CEL 함정 진단 검증
python diagnose.py --dry-run

# 2. 특정 프로젝트의 서울 리전 워크로드 및 지정 WAF 정책 교차 진단
python diagnose.py -p my-prod-project -r asia-northeast3 --policy prod-java-waf-policy

# 3. 특정 External ALB Backend Service 연결 정합성 및 64KB 본문 검사 설정 감사
python diagnose.py -p my-prod-project --policy prod-java-waf-policy --backend-service java-api-backend
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Compute Engine, GKE, Cloud Run 점검 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `CLOUD_ARMOR_POLICY` | 점검 대상 Cloud Armor Security Policy 이름 | 프로젝트 내 보안 정책 자동 조회 또는 대화형 선택 |
| `BACKEND_SERVICE` | 점검 대상 External ALB Backend Service 이름 | 프로젝트 내 Backend Service 목록 자동 조회 |

모든 설정 값은 다음 5단계 계층형 우선순위에 따라 해석한다:
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 대상 정책 자동 탐지** | CLI 인자 > `.env` 및 환경 변수 > `gcloud config` 활성 프로젝트 > 대화형 번호 선택기(`sys.stdin.isatty()`) 순으로 프로젝트 및 점검 대상 Cloud Armor 정책을 확정한다. |
| **FR-02** | **BR-01** | **AVX-512 VBMI 워크로드 및 Cloud Armor 정책 교차 진단** | Compute Engine VM 및 GKE 노드풀 머신 타입을 `N2`, `C3`, `C3D`, `C4`, `C4D`, `N4`, `N4D`, `M3`, `M4`, `A3`, `A4`, `G4`, `H3`, `X4`, `Z3` 계열과 대조해 잠재 노출 대상을 분류하고, Cloud Run 1세대/커스텀 컨테이너의 `JDK_JAVA_OPTIONS` 설정 여부 및 External ALB Backend Service의 Security Policy 연결 상태를 조회한다. |
| **FR-03** | **BR-02** | **CEL 4대 실환경 함정 정적 감사** | 등록된 Custom CEL 표현식에서 (1) `base64Decode() == ''` 부분 디코딩 우회 패턴, (2) 표준 Base64 헤더/본문 내 `.urlDecode()` 호출 오탐 패턴, (3) `request.body` 규칙의 `application/x-www-form-urlencoded` 미분리 패턴, (4) `request-body-inspection-size` 64KB 미설정 및 일반 캡처 그룹 `(...)` 사용 여부를 검출하여 `PASS`/`WARN`/`FAIL` 등급을 부여한다. |
| **FR-04** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출 없이 `sample-project-id` 가명 기반 모의 진단 데이터를 사용하여 터미널 출력 및 `report.md` 생성을 1초 이내에 완료한다. |
| **FR-05** | **BR-04, BR-05** | **순서 보장 배포 CLI 및 근본 조치 리포트 생성** | `request.body`/`request.params` 규칙 추가 전 Backend Service 선연결, `gcloud beta` 64KB 검사 상한 설정, Rule `1000/1010/1015/1020` `--preview` 선배포, Cloud Logging 조회 필터, `--no-preview` 전환 명령(4대 표준 라벨 포함) 및 `JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"` 처방을 `report.md`에 기록한다. |

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 노출 워크로드 목록, Cloud Armor 정책별 CEL 함정 감사 표(`PASS`/`WARN`/`FAIL`), 순서 보장 배포 CLI 처방 및 `JDK_JAVA_OPTIONS` 근본 조치 안내를 포함한다.
- **검증 명령어**:
  - `python diagnose.py --help`: 6개 CLI 옵션 및 기본값 정상 출력 확인.
  - `python diagnose.py --dry-run`: 외부 API 호출 없이 1초 내 종료 코드 `0` 반환 및 `report.md` 갱신 확인.
