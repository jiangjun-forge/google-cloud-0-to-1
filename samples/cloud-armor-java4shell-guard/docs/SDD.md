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

본 문서는 `cloud-armor-java4shell-guard`의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 요구 사항 추적성(`BR -> FR/NFR`), 기능 및 비기능 설계, 환경 변수 및 거버넌스 규약을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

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

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance: 1 NFR = 1 Atomic Concern)

- **NFR-01 (읽기 전용 최소 IAM 권한 준수)**: `roles/compute.viewer`, `roles/container.viewer`, `roles/run.viewer`, `roles/logging.viewer` 조회 권한만 요구하며 인프라 및 보안 정책을 변경하지 않는다.
- **NFR-02 (비대화형 환경 무정지 호환성)**: 파이프, CI/CD, 백그라운드 실행 등 `not sys.stdin.isatty()` 환경에서는 대화형 선택 입력을 우회해 첫 번째 후보를 자동 채택하고 프로세스 멈춤을 방지한다.
- **NFR-03 (민감 정보 및 실환경 프로젝트 비식별화)**: `--dry-run` 및 기본 산출물(`report.md`)에 실제 프로젝트 ID, 도메인, IP, 토큰을 노출하지 않고 `sample-project-id` 등 가명을 사용한다.
- **NFR-04 (서울 리전 기본 워크로드 점검 배치)**: 워크로드 및 보안 정책 점검 기본 리전은 대한민국 서울 리전(`asia-northeast3`)을 적용한다.

### 거버넌스 및 리소스 표준
- **4대 필수 라벨 규약**: Cloud Armor 정책 및 테스트 백엔드 리소스 생성 시 다음 4대 표준 라벨을 필수로 주입한다 (`--labels=managed-by=google-cloud-0-to-1,scenario=cloud-armor-java4shell-guard,env=sample,created-by=customer-engineer`).

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 정책 확정) | **FR-01** (계층형 환경 설정 탐색 및 정책 자동 확정) | `diagnose.py` (`parse_args`, `resolve_target_policy`) |
| **BR-02** (AVX-512 VBMI 노출 워크로드 식별) | **FR-02** (Compute Engine, GKE, Cloud Run 노출 현황 진단) | `diagnose.py` (`scan_exposed_workloads`) |
| **BR-03** (Backend Service 정책 연결 및 64KB 점검) | **FR-03** (External ALB 정책 연결 및 64KB 검사 상한 감사) | `diagnose.py` (`audit_security_policies`) |
| **BR-04** (Cloud Armor CEL 4대 실환경 함정 감사) | **FR-04** (Custom CEL 4대 함정 패턴 정적 검출) | `diagnose.py` (`inspect_cel_pitfalls`) |
| **BR-05** (가상 실행 기반 무중단 사전 검증) | **FR-05** (`--dry-run` 외부 무호출 스모크 테스트 모드) | `diagnose.py` (`get_mock_diagnostics`) |
| **BR-06** (순서 보장 배포 CLI 및 근본 조치 가이드) | **FR-06** (`--preview` 선배포, Enforce 전환 및 `UseAVX=2` 처방) | `diagnose.py` (`build_remediation_commands`) |
| **BR-07** (마크다운 진단 리포트 자동 생성) | **FR-07** (`report.md` 표준 마크다운 리포트 자동 덮어쓰기) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **FR-08** (테스트 리소스 가이드 내 4대 표준 라벨 주입) | `diagnose.py`, `README.md`, `report.md` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 대상 정책 확정) | **NFR-02**, **NFR-04** |
| **BR-02** (AVX-512 VBMI 노출 워크로드 식별) | **NFR-01**, **NFR-04** |
| **BR-03** (Backend Service 정책 연결 및 64KB 점검) | **NFR-01** |
| **BR-04** (Cloud Armor CEL 4대 실환경 함정 감사) | **NFR-01** |
| **BR-05** (가상 실행 기반 무중단 사전 검증) | **NFR-03** |
| **BR-06** (순서 보장 배포 CLI 및 근본 조치 가이드) | **NFR-01** |
| **BR-07** (마크다운 진단 리포트 자동 생성) | **NFR-03** |
| **BR-08** (4대 표준 리소스 라벨링 준수) | **NFR-03** |

---

## 6. 기능 요구 사항 상세 명세 (Functional Requirements: FR-01~, 1 FR = 1 Atomic Concern)

### FR-01: 계층형 환경 설정 탐색 및 정책 자동 확정
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자 > `.env` 및 환경 변수 > `gcloud config` 활성 프로젝트 > 대화형 번호 선택기(`sys.stdin.isatty()`) 순으로 점검 대상 프로젝트, 리전, Cloud Armor 정책 및 Backend Service를 확정한다.

### FR-02: Compute Engine, GKE, Cloud Run 노출 현황 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Compute Engine VM 및 GKE 노드풀 머신 타입을 AVX-512 VBMI 계열(`N2`, `C3`, `C3D`, `C4`, `C4D`, `N4`, `N4D`, `M3`, `M4`, `A3`, `A4`, `G4`, `H3`, `X4`, `Z3`)과 대조해 잠재 노출 대상을 분류하고, Cloud Run의 `JDK_JAVA_OPTIONS` 적용 상태를 점검한다.

### FR-03: External ALB 정책 연결 및 64KB 검사 상한 감사
- **연관 BR**: `BR-03`
- **구현 상세**: External ALB Backend Service에 대상 Cloud Armor Security Policy가 선연결되어 있는지와 `request-body-inspection-size=64KB` 설정 충족 여부를 검증한다.

### FR-04: Custom CEL 4대 함정 패턴 정적 검출
- **연관 BR**: `BR-04`
- **구현 상세**: 등록된 Custom CEL 표현식에서 (1) `base64Decode() == ''` 부분 디코딩 우회, (2) 표준 Base64 헤더/본문 내 `.urlDecode()` 오탐, (3) `application/x-www-form-urlencoded` 미분리, (4) 일반 캡처 그룹 `(...)` 사용 여부를 검출해 `PASS`/`WARN`/`FAIL` 등급을 부여한다.

### FR-05: `--dry-run` 외부 무호출 스모크 테스트 모드
- **연관 BR**: `BR-05`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장 모의 Java 워크로드 3건 및 `prod-java-waf-policy` 데이터로 1초 이내에 진단 파이프라인을 완주한다.

### FR-06: `--preview` 선배포, Enforce 전환 및 `UseAVX=2` 처방
- **연관 BR**: `BR-06`
- **구현 상세**: Backend Service 선연결, 64KB 검사 상한 설정, Rule `1000/1010/1015/1020` `--preview` 선배포, Cloud Logging 검증 필터, `--no-preview` 전환 명령 및 `JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"` 근본 조치 명령을 출력한다.

### FR-07: `report.md` 표준 마크다운 리포트 자동 덮어쓰기
- **연관 BR**: `BR-07`
- **구현 상세**: 진단 완료 시 노출 워크로드 요약 표, CEL 4대 함정 감사 결과 및 단계별 조치 명령을 담은 `report.md`를 스크립트 디렉터리 절대 경로에 자동 기록 및 덮어쓴다.

### FR-08: 테스트 리소스 가이드 내 4대 표준 라벨 주입
- **연관 BR**: `BR-08`
- **구현 상세**: Cloud Armor 정책 및 로드 밸런싱 테스트 리소스 생성 명령 가이드에 `managed-by=google-cloud-0-to-1`, `scenario=cloud-armor-java4shell-guard`, `env=sample`, `created-by=customer-engineer` 4대 표준 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 미지정 시 폴백 동작 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 점검 대상 GCP 프로젝트 ID | `gcloud config get-value project` 자동 감지 (가상 실행 시 `sample-project-id`) |
| `REGION` | Compute Engine, GKE, Cloud Run 점검 리전 | `gcloud config get-value compute/region` 또는 기본값 `asia-northeast3` |
| `CLOUD_ARMOR_POLICY` | 점검 대상 Cloud Armor Security Policy 이름 | 프로젝트 내 보안 정책 자동 조회 또는 대화형 선택 |
| `BACKEND_SERVICE` | 점검 대상 External ALB Backend Service 이름 | 프로젝트 내 Backend Service 목록 자동 조회 |

모든 설정 값은 `CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값` 순으로 해석한다.
