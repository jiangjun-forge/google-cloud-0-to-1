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

# 시스템 설계서 (SDD): 온프레미스 대용량 영상 STS 보안 전송 파이프라인 진단기 (storage-transfer-secure-uploader)

본 문서는 `storage-transfer-secure-uploader` 도구의 4계층 시스템 런타임 토폴로지, 종단간 상호작용 시퀀스, 대용량 보안 전송 설계 원리, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~`FR-06`) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: On-Premises & Ingress (온프렘 스토리지 및 STS 에이전트)"]
        direction TB
        OnPremMedia["온프레미스 NAS / SAN 스토리지<br/>(400GB+ 대용량 영상 파일)"]
        LocalDedupe["로컬 전처리 및 무결성 태깅<br/>(CRC32c 사전 체크섬 산출)"]
        STSAgentPool["STS On-Prem Agent Pool<br/>(대역폭 제한: 100 MB/s Throttling)"]
        OnPremMedia --> LocalDedupe
        LocalDedupe --> STSAgentPool
    end

    subgraph Layer2["Layer 2: Security & Encryption Boundary (전송 및 암호화 경계)"]
        direction TB
        CloudKMS["Cloud KMS CMEK 키링<br/>(projects/.../keyRings/.../cryptoKeys/...)"]
        BucketPolicy["버킷 보안 정책<br/>(공개 접근 차단 PAP + IAM 전용 격리)"]
        VPCSCPerimeter["VPC Service Controls 경계 (선택)"]
    end

    subgraph Layer3["Layer 3: Control & Diagnostic Runtime (전송 제어 및 진단 엔진)"]
        direction TB
        STSControlPlane["Storage Transfer Service 제어 평면"]
        TransferGuard["storage-transfer-secure-uploader<br/>(diagnose.py)"]
        ChecksumValidator["CRC32c 전송 무결성 검증기"]
        STSControlPlane --> TransferGuard
        TransferGuard --> ChecksumValidator
    end

    subgraph Layer4["Layer 4: Target Backend & Downstream AI (타깃 Cloud Storage)"]
        direction TB
        SecureBucket["Cloud Storage 보안 타깃 버킷<br/>(gs://secure-media-archive)"]
        VertexAIMultimodal["Vertex AI 멀티모달 분석 파이프라인"]
    end

    STSAgentPool ==>|"TLS 1.3 암호화 스트리밍 전송"| STSControlPlane
    STSControlPlane --> SecureBucket
    CloudKMS -.->|"CMEK 봉투 암호화 적용"| SecureBucket
    BucketPolicy -.->|"공개 접근 차단"| SecureBucket
    SecureBucket --> VertexAIMultimodal
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

```mermaid
sequenceDiagram
    actor Engineer as 스토리지 / 인프라 엔지니어
    participant CLI as CLI 컨트롤러 (diagnose.py)
    participant StorageAPI as Cloud Storage API (버킷 보안)
    participant STSAPI as Storage Transfer Service API (에이전트 풀)
    participant KMSAPI as Cloud KMS API (CMEK 검증)
    participant FileSys as 로컬 파일 시스템 (report.md)

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 타깃 버킷 및 온프렘 에이전트 상태 진단
    Engineer->>CLI: python diagnose.py -p $PROJECT_ID -b $BUCKET -a $AGENT_POOL
    CLI->>StorageAPI: gcloud storage buckets describe gs://$BUCKET
    StorageAPI-->>CLI: 버킷 메타데이터 (PAP, CMEK 키 경로) 반환
    CLI->>KMSAPI: gcloud kms keys describe $KEY_PATH
    KMSAPI-->>CLI: 암호화 키 상태 및 리전 정합성 반환
    CLI->>STSAPI: gcloud transfer agent-pools describe $AGENT_POOL
    STSAPI-->>CLI: 에이전트 연결 상태 및 대역폭 한도 반환
    end

    rect rgb(245, 240, 255)
    note right of CLI: 2단계: 사전 요건 판정 및 안전 전송 가이드 생성
    CLI->>CLI: 4대 핵심 보안 요건(PAP, CMEK, Agent 상태, 대역폭) 판정
    CLI->>CLI: gcloud transfer jobs create 안전 전송 작업 명령어 합성
    CLI->>FileSys: save_markdown_report(report.md)
    FileSys-->>CLI: 덮어쓰기 완료
    CLI-->>Engineer: 터미널 점검 현황 브리핑 및 전송 실행 가이드 출력
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- **전송 전 5대 보안 및 무결성 게이트**: 400GB 이상 대용량 영상 업로드 전 (1) 온프레미스 로컬 비식별화 전처리, (2) Storage Transfer Service(STS) 온프레미스 Docker 에이전트 풀 연결 및 대역폭 제한(기본 100 MB/s), (3) 타깃 Cloud Storage 버킷 공개 접근 차단(PAP), (4) 서울 리전 Cloud KMS CMEK 암호화, (5) 청크 단위 CRC32c 무결성 검증을 사전 점검하여 업무망 포화와 보안 사고를 예방한다.
- **최소 권한 경계 및 안전한 실행 분리**: 진단 단계에서는 버킷 및 에이전트 풀 메타데이터를 조회하며, 실제 전송 작업(`gcloud transfer jobs create`)과 버킷 보안 업데이트는 생성된 처방 명령어를 운영자가 검토 후 실행한다.
- **가상 실행 및 비대화형 복원력**: `--dry-run` 모드로 외부 GCP 호출 없이 5대 단계 시뮬레이션과 표준 `gcloud transfer` 스크립트를 즉시 검증하며, `sys.stdin.isatty()` 분기로 비대화형 자동화 환경에서 멈춤 없이 동작한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

### 비기능적 기술 요구 사항 (NFR)

- **NFR-01 (최소 IAM 권한 준수)**: 전송 사전 진단 및 작업 구성에 필요한 최소 권한(`roles/storage.admin`, `roles/storagetransfer.admin`) 범위 내에서 동작하며 진단 중 불필요한 쓰기 작업을 수행하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID, 버킷 주소, 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 `( https://... )` 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: 로컬 진단 스크립트 실행 시 산출물 저장 경로는 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 작업 디렉터리와 무관하게 안정적인 저장을 보장한다.

### 사내 거버넌스 및 리소스 표준
- **4대 표준 라벨링 규약**: Storage Transfer Service 연계 Cloud Storage 버킷 및 Cloud KMS 리소스 프로비저닝 시 아래 4대 표준 라벨을 필수로 주입한다.
  - `managed-by=google-cloud-0-to-1`
  - `scenario=storage-transfer-secure-uploader`
  - `env=sample`
  - `created-by=customer-engineer`
- **기본 리전 정책**: 타깃 Cloud Storage 버킷 및 Cloud KMS CMEK 키링의 기본 배포 리전은 대한민국 서울 리전(`asia-northeast3`)으로 고정한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 버킷/에이전트 풀 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`parse_args`, `detect_project_id`) |
| **BR-02** (PAP, CMEK, 에이전트 풀 및 대역폭 제한 정밀 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_bucket_security`, `check_agent_pool`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`) |
| **BR-04** (`gcloud transfer` 보안 전송 명령 및 콘솔 가이드 제공) | **FR-04** (직관적 콘솔 조치 가이드 및 리소스 정리 안내) | `diagnose.py` (`print_report`, `build_markdown_report`) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **FR-05** (마크다운 진단 리포트 자동 생성 및 덮어쓰기) | `diagnose.py` (`save_markdown_report`), `report.md` |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-06** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 버킷/에이전트 풀 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (PAP, CMEK, 에이전트 풀 및 대역폭 제한 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-02** (비대화형 환경 호환성) |
| **BR-04** (`gcloud transfer` 보안 전송 명령 및 콘솔 가이드 제공) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-05** (표준 마크다운 리포트 자동 생성 및 덮어쓰기) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--agent-pool`, `--bandwidth-limit`, `--bucket`, `--config`, `--dry-run`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 대상 리소스를 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: 타깃 버킷의 공개 접근 차단(PAP), 서울 리전 Cloud KMS CMEK 바인딩, STS 에이전트 풀 연결 상태 및 대역폭 제한 구성을 점검해 `PASS`, `WARN`, `FAIL` 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 표준 시뮬레이션 데이터를 기반으로 전체 진단 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리소스 정리 안내
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 결과 하단에 Google Cloud 콘솔 조치 URL(Bare URL 표준)과 `gcloud transfer jobs create` 보안 전송 명령어를 출력한다.

### FR-05: 마크다운 진단 리포트 (`report.md`) 자동 생성 및 덮어쓰기
- **연관 BR**: `BR-05`
- **구현 상세**: 진단 실행 시 터미널 출력과 동일한 5대 단계 점검 현황 및 전송 가이드를 담은 `report.md` 파일을 스크립트 디렉터리 절대 경로에 자동 기록 및 갱신한다.

### FR-06: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-06`
- **구현 상세**: STS 연계 인프라 프로비저닝 시 `managed-by=google-cloud-0-to-1`, `scenario=storage-transfer-secure-uploader`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 기본값 및 폴백 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 Google Cloud 프로젝트 ID | 미지정 시 `gcloud config get-value project` 활성 프로젝트 사용 |
| `TARGET_BUCKET` | 암호화 및 공개 접근 차단 점검 대상 Cloud Storage 버킷 이름 | `secure-media-archive` |
| `AGENT_POOL` | 온프레미스 Storage Transfer Service 에이전트 풀 이름 | `on-prem-posix-pool` |
| `BANDWIDTH_LIMIT_MB` | 아웃바운드 전송 대역폭 상한 (MB/s) | `100` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자` > `.env / 환경 변수` > `gcloud config 활성 설정` > `실시간 자동 탐지` > `기본값`
