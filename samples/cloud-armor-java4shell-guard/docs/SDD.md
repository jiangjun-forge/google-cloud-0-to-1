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

# 시스템 설계서 (SDD): Cloud Armor 기반 Java4Shell (CVE-2026-114938) 가상 패치 및 노출 진단기

본 문서는 `cloud-armor-java4shell-guard`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를, 테스트 전략, 테스트 케이스(`FR/NFR -> TC`) 및 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User Interaction"]
        CLI["SecOps 진단 CLI (diagnose.py)"]
        Console["Cloud Armor Console (Advanced mode)"]
    end
    subgraph Layer2["Layer 2: Security & IAM Boundary"]
        IAM["최소 읽기 전용 IAM (Compute, GKE, Cloud Run, Logging Viewer)"]
    end
    subgraph Layer3["Layer 3: Hosting Runtime & Sandbox"]
        ALB["External ALB Backend Service"]
        Armor["Cloud Armor Security Policy (Custom CEL L7 필터링)"]
    end
    subgraph Layer4["Layer 4: Target Backend & Data"]
        Backend["GKE / Compute Engine / Cloud Run Java 워크로드"]
        Report["진단 리포트 (report.md)"]
    end

    CLI --> IAM
    Console --> Armor
    IAM --> Armor
    IAM --> Backend
    ALB --> Armor
    Armor --> Backend
    CLI --> Report
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor SecOps as SecOps / 인프라 담당자
    participant Req as 외부 HTTP(S) 요청 (정상 / L % 4 != 0 공격)
    participant Armor as Cloud Armor Security Policy (Custom CEL)
    participant Backend as 백엔드 Java 워크로드 (GKE / GCE / Cloud Run)
    participant CLI as 진단 CLI (diagnose.py)
    participant GCP as GCP API (Compute, GKE, Cloud Run)
    participant Report as 진단 리포트 (report.md)

    Req->>Armor: Authorization, Cookie, Query, Body(64KB 이하) 전송
    alt Rule 1 / 2a / 2b / 3 CEL 매칭 (비정상 Base64 패딩)
        Armor-->>Req: HTTP 403 Forbidden (Enforce) 또는 Preview 로그 기록
    else 정상 트래픽 (contains('=') 단락 평가 통과 등)
        Armor->>Backend: 백엔드 전달
        Backend-->>Req: HTTP 200 OK (패치된 JDK 또는 -XX:UseAVX=2 권장)
    end

    rect rgb(240, 245, 255)
    note right of CLI: 진단 단계: 비파괴적 노출 워크로드 및 Cloud Armor CEL 감사
    SecOps->>CLI: python diagnose.py (또는 --dry-run)
    CLI->>GCP: gcloud compute instances / container node-pools / run services 조회
    GCP-->>CLI: AVX-512 VBMI 머신 시리즈 및 JDK_JAVA_OPTIONS 상태 반환
    CLI->>GCP: gcloud compute security-policies / backend-services 조회
    GCP-->>CLI: 연결된 정책, request-body-inspection-size, CEL 규칙 목록 반환
    CLI->>CLI: audit_cel_rules() (base64Decode 우회, urlDecode 오탐, Form 분리 검증)
    CLI->>Report: generate_markdown_report()
    Report-->>SecOps: 종합 진단 표, gcloud 배포 순서 처방 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원리
- **부분 디코딩 우회 차단**: Cloud Armor의 `base64Decode()`는 앞 64바이트만 정상 디코딩해도 비어 있지 않은 문자열을 반환한다. 따라서 `base64Decode() == ''` 대신 `contains('=') && matches(...)` 단락 평가와 정규식을 조합하여 `CVE-2026-114938` 비정상 Base64 패딩 공격을 정밀 차단한다.
- **`.urlDecode()` 오탐 방지 및 Form 본문 분리**: 표준 Base64의 `+`가 공백으로 치환되는 오탐을 막기 위해 `Cookie`와 JSON/XML 원문 본문에는 `.urlDecode()`를 적용하지 않고, `application/x-www-form-urlencoded` 본문만 별도 규칙으로 분리한다.
- **배포 순서 보장 및 근본 조치 병행**: `request.body`/`request.params` 참조 규칙 추가 전 External ALB Backend Service 선연결 및 64KB 본문 검사 상한 설정을 강제하며, 워크로드 근본 완화(`JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"`)를 함께 안내한다.
- **공식 참조 문서**:
  - Google Cloud Security Bulletins GCP-2026-082 ( https://docs.cloud.google.com/support/bulletins#gcp-2026-082 )
  - Google Cloud Armor Custom Rules Language Reference ( https://cloud.google.com/armor/docs/create-security-policy-rules )

### 보안 경계 및 복원력 설계
- **읽기 전용 최소 권한 감사 경계**: `roles/compute.viewer`, `roles/container.viewer`, `roles/run.viewer`, `roles/logging.viewer` 권한만 사용하며 Cloud Armor 정책이나 워크로드를 임의로 변경하지 않는다.
- **Preview 선검증 및 가상 실행 복원력**: 모든 WAF 규칙 처방은 `--preview` 선배포 및 Cloud Logging 확인 후 `--no-preview` 전환 순서를 준수한다. `--dry-run` 및 비대화형 환경(`not sys.stdin.isatty()`)에서 프로세스 멈춤 없이 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

| 요구 사항 ID | 구분 | 상세 기준 |
| :---: | :--- | :--- |
| **NFR-01** | 최소 IAM 권한 준수 | 읽기 전용 권한(`roles/compute.viewer`, `roles/container.viewer`, `roles/run.viewer`, `roles/logging.viewer`)만 요구하며 인프라 및 보안 정책을 임의로 변경하지 않는다. |
| **NFR-02** | 비대화형 환경 호환성 | 파이프, CI/CD, 백그라운드 실행 등 `not sys.stdin.isatty()` 환경에서는 대화형 선택 입력을 우회해 첫 번째 후보를 자동 채택하고 프로세스 멈춤을 방지한다. |
| **NFR-03** | 민감 정보 비식별화 | `--dry-run` 및 기본 산출물(`report.md`)에 실제 프로젝트 ID, 도메인, IP, 토큰을 노출하지 않고 `sample-project-id` 등 가명을 사용한다. |
| **NFR-04** | 자원 거버넌스 및 라벨링 규약 | 테스트용 Cloud Armor 정책, 로드 밸런서 및 백엔드 리소스 생성 가이드에서 4대 표준 라벨을 일관되게 안내한다. |

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Armor 정책 및 테스트 백엔드 리소스 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-armor-java4shell-guard,env=sample,created-by=customer-engineer`).
- **기본 배포 리전 정책**: 워크로드 점검 기본 리전은 서울 리전(`asia-northeast3`)을 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

| BRD (`BR-*`) | SDD 기능 (`FR-*`) | SDD 비기능 (`NFR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (노출 워크로드 및 WAF 방어 공백 탐지) | **FR-01**, **FR-02** (계층형 설정 탐색 및 워크로드/정책 교차 진단) | **NFR-01** (최소 IAM 읽기 전용) | `diagnose.py` (`scan_exposed_workloads`, `audit_security_policies`) |
| **BR-02** (Cloud Armor CEL 실환경 함정 감사) | **FR-03** (CEL 4대 실환경 함정 및 하위 표현식 한도 검출) | **NFR-02** (비대화형 호환성) | `diagnose.py` (`inspect_cel_pitfalls`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-04** (가상 실행 스모크 테스트 모드) | **NFR-03** (민감 정보 비식별화) | `diagnose.py` (`get_mock_diagnostics`, `--dry-run`) |
| **BR-04** (단계별 배포 순서 및 근본 조치 가이드) | **FR-05** (표준 조치 CLI, Preview 검증 및 Teardown 가이드 생성) | **NFR-04** (자원 거버넌스 라벨) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (자원 거버넌스 라벨링 표준 준수) | **FR-05** (4대 표준 라벨 포함 CLI 처방 생성) | **NFR-04** (자원 거버넌스 준수) | `README.md`, `diagnose.py`, `report.md` |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~)

| 요구 사항 ID | 연관 BR | 기술 요구 사항 명칭 | 구현 상세 및 검증 기준 |
| :--- | :--- | :--- | :--- |
| **FR-01** | **BR-01** | **계층형 환경 설정 및 대상 정책 자동 탐지** | CLI 인자 > `.env` 및 환경 변수 > `gcloud config` 활성 프로젝트 > 대화형 번호 선택기(`sys.stdin.isatty()`) 순으로 프로젝트 및 점검 대상 Cloud Armor 정책을 확정한다. |
| **FR-02** | **BR-01** | **AVX-512 VBMI 워크로드 및 Cloud Armor 정책 교차 진단** | Compute Engine VM 및 GKE 노드풀 머신 타입을 `N2`, `C3`, `C3D`, `C4`, `C4D`, `N4`, `N4D`, `M3`, `M4`, `A3`, `A4`, `G4`, `H3`, `X4`, `Z3` 계열과 대조해 잠재 노출 대상을 분류하고, Cloud Run 1세대/커스텀 컨테이너의 `JDK_JAVA_OPTIONS` 설정 여부 및 External ALB Backend Service의 Security Policy 연결 상태를 조회한다. |
| **FR-03** | **BR-02** | **CEL 4대 실환경 함정 정적 감사** | 등록된 Custom CEL 표현식에서 (1) `base64Decode() == ''` 부분 디코딩 우회 패턴, (2) 표준 Base64 헤더/본문 내 `.urlDecode()` 호출 오탐 패턴, (3) `request.body` 규칙의 `application/x-www-form-urlencoded` 미분리 패턴, (4) `request-body-inspection-size` 64KB 미설정 및 일반 캡처 그룹 `(...)` 사용 여부를 검출하여 `PASS`/`WARN`/`FAIL` 등급을 부여한다. |
| **FR-04** | **BR-03** | **가상 실행(`--dry-run`) 스모크 테스트 모드** | `--dry-run` 플래그 입력 시 외부 GCP API 호출 없이 `sample-project-id` 가명 기반 모의 진단 데이터를 사용하여 터미널 출력 및 `report.md` 생성을 1초 이내에 완료한다. |
| **FR-05** | **BR-04, BR-05** | **순서 보장 배포 CLI 및 근본 조치 리포트 생성** | `request.body`/`request.params` 규칙 추가 전 Backend Service 선연결, `gcloud beta` 64KB 검사 상한 설정, Rule `1000/1010/1015/1020` `--preview` 선배포, Cloud Logging 조회 필터, `--no-preview` 전환 명령(4대 표준 라벨 포함) 및 `JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"` 처방을 `report.md`에 기록한다. |

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Compute Engine, GKE, Cloud Run 점검 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `CLOUD_ARMOR_POLICY` | 점검 대상 Cloud Armor Security Policy 이름 | 프로젝트 내 보안 정책 자동 조회 또는 대화형 선택 |
| `BACKEND_SERVICE` | 점검 대상 External ALB Backend Service 이름 | 프로젝트 내 Backend Service 목록 자동 조회 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다. 기본 실행 모드 외의 세부 CLI 호출 옵션은 [TDD](TDD.md)를 참고한다.
