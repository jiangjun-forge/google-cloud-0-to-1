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

# 시스템 설계서 (SDD): Cloud KMS CMEK 키 순환 및 구버전 비활성화 장애 예방기 (`kms-key-rotation-outage-guard`)

본 문서는 `kms-key-rotation-outage-guard`의 4계층 시스템 런타임 토폴로지, 종단간 제어 시퀀스, CMEK 키 버전 종속성 및 무중단 재암호화 설계 원리, 보안 경계, 요구 사항 추적성(`BR-* -> FR-* / NFR-*`), 기능 요구 사항(`FR-01`~) 및 환경 변수 폴백 규격을 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md)를 참고한다.

---

## 1. 시스템 런타임 토폴로지 (4-Layer Architecture)

Cloud KMS CMEK 키 버전 라이프사이클(`Primary`, `ENABLED`, `DISABLED`, `DESTROY_SCHEDULED`)과 Cloud Storage 버킷 객체별 암호화 키 버전 태그를 대조하고 온라인 `rewrite` 재암호화 워크플로를 안내하는 4계층 토폴로지다.

```mermaid
flowchart TB
    subgraph Layer1["Layer 1: User & Application Ingress (호출 계층)"]
        WorkloadApp["엔터프라이즈 애플리케이션 / 데이터 파이프라인"]
        SecOps["보안 관리자 / CISO 거버넌스 팀"]
    end

    subgraph Layer2["Layer 2: Key Lifecycle & Encryption Boundary (암호화 정책 경계)"]
        KeyRing["Cloud KMS 키링 (CMEK)"]
        CryptoKey["CryptoKey (90일 자동 순환 주기)"]
        PrimaryVer["최신 주 버전 (Primary: Version 3)"]
        OldVerActive["구버전 활성 키 (Version 2 - ENABLED)"]
        OldVerDisabled["[위험] 구버전 비활성/파기 키 (Version 1 - DISABLED)"]
    end

    subgraph Layer3["Layer 3: Serving & Diagnostic Runtime (런타임 분석 및 재암호화)"]
        RewriteEngine["Cloud Storage 온라인 rewrite 재암호화 엔진"]
        GuardCLI["diagnose.py 구버전 종속성 전수 검사기"]
        ReportOutput["복습용 진단 리포트 (report.md)"]
    end

    subgraph Layer4["Layer 4: Target Backend & CMEK Data Assets (암호화 데이터셋)"]
        BucketObjects["Cloud Storage 버킷 객체 (CMEK 바인딩)"]
        BQDatasets["BigQuery 암호화 테이블"]
        DecryptionFail["[장애] 400/403 KMS 복호화 거부 (Outage)"]
    end

    WorkloadApp -->|데이터 복호화 요청| CryptoKey
    CryptoKey --> PrimaryVer
    CryptoKey --> OldVerActive
    CryptoKey -.->|"비활성화 시 복호화 불가"| OldVerDisabled
    OldVerDisabled -.->|"서비스 장애 발생"| DecryptionFail
    PrimaryVer --> BucketObjects
    OldVerActive --> BucketObjects
    SecOps --> GuardCLI
    GuardCLI --> CryptoKey
    GuardCLI --> BucketObjects
    GuardCLI --> RewriteEngine
    RewriteEngine -->|"객체 무중단 최신 키 갱신"| BucketObjects
    GuardCLI --> ReportOutput
```

---

## 2. 종단간 런타임 상호작용 시퀀스 (Runtime Sequence)

Cloud KMS CryptoKey 버전 상태와 Cloud Storage 객체별 암호화 키 버전을 교차 조회해 구버전 비활성화 시 발생하는 복호화 실패 장애를 사전 탐지하고, 온라인 `rewrite` 재암호화 처방을 제시한다.

```mermaid
sequenceDiagram
    actor SecOps as 보안 관리자 / CISO 팀
    participant KMS as Cloud KMS (CMEK 키 버전 관리)
    participant GCS as Cloud Storage (버킷 객체)
    participant CLI as 진단 CLI (diagnose.py)
    participant Report as 진단 리포트 생성기 (report.md)

    KMS->>KMS: 90일 주기 자동 키 순환 (신규 Primary 버전 생성)
    Note over SecOps,KMS: 구버전 키 비활성화 검토 단계

    rect rgb(240, 245, 255)
    note right of CLI: 1단계: 키 버전 및 스토리지 객체 버전 분포 역추적
    SecOps->>CLI: python diagnose.py --dry-run
    CLI->>KMS: cryptoKeyVersions.list(keyRing, cryptoKey)
    KMS-->>CLI: VersionList (상태: ENABLED, DISABLED, DESTROY_SCHEDULED)
    CLI->>GCS: objects.list(bucketName, projection="full")
    GCS-->>CLI: ObjectMetadata (객체별 kmsKeyName 버전 태그)
    CLI->>CLI: 구버전 키 종속성 및 장애 위험도 판정
    end

    rect rgb(245, 255, 240)
    note right of Report: 2단계: 온라인 Rewrite 재암호화 처방 및 리포트 작성
    CLI->>Report: generate_markdown_report()
    Report->>Report: gcloud storage objects rewrite 일괄 갱신 명령 조립
    Report-->>SecOps: 버전별 객체 분포 표, rewrite 가이드 및 report.md 생성
    end
```

---

## 3. 아키텍처 설계 원리 및 보안 경계 (Design Rationale & Security Boundary)

### 핵심 설계 원칙 (Core Design Rationale)
- Cloud KMS 자동 순환(Rotation)은 신규 작성 데이터에만 새 Primary 버전을 적용할 뿐, 기존 Cloud Storage 아카이브 및 백업 객체의 암호화 키 버전을 자동 재암호화하지 않는다.
- 구버전 키를 비활성화(`DISABLED`) 또는 파기 예정(`DESTROY_SCHEDULED`)으로 전환하기 전에 버킷 내 객체별 `kmsKeyName` 버전을 전수 대조하고, `gcloud kms keys versions restore` 긴급 복구 -> `gcloud storage objects rewrite` 온라인 재암호화 -> 최종 구버전 비활성화 3단계 안전 절차를 강제한다.

### 보안 경계 및 복원력 설계
- **읽기 전용 감사 경계**: `roles/cloudkms.viewer`와 `roles/storage.objectViewer` 최소 권한으로 키 메타데이터 및 객체 암호화 태그만 조회하며 키 상태나 객체 데이터를 변조하지 않는다.
- **비대화형 및 가상 실행 복원력**: `sys.stdin.isatty()` 검증으로 자동화 환경 입력 대기를 차단하고, `--dry-run` 모드에서 외부 GCP 호출 없이 버전별 객체 분포 표와 재암호화 절차를 1초 내에 검증한다.

---

## 4. 비기능 요구 사항 및 거버넌스 규약 (NFR & Governance)

- **NFR-01 (최소 IAM 권한 준수)**: 진단에 필요한 최소 권한(`roles/cloudkms.viewer`, `roles/storage.objectViewer`)만을 요구하며, 불필요한 쓰기 권한을 강제하지 않는다.
- **NFR-02 (비대화형 환경 호환성 (CI/CD Ready))**: `sys.stdin.isatty()` 검증을 통해 백그라운드 태스크나 CI/CD 파이프라인 실행 시 입력 대기(Hang) 없이 안전하게 기본 후보를 채택한다.
- **NFR-03 (민감 정보 비식별화 및 보안 규약)**: 소스 코드 및 문서 내에 실제 프로젝트 ID나 개인 식별 정보(PII)를 하드코딩하지 않으며, 모든 외부 참조 링크는 Bare URL 괄호 병기 원칙을 준수한다.
- **NFR-04 (리포트 절대 경로 저장 보장)**: `report.md` 저장 시 스크립트 실행 작업 디렉터리(`cwd`)와 무관하게 스크립트 파일이 위치한 디렉터리의 절대 경로를 기준으로 저장하여 파일 유실을 방지한다.

### 거버넌스 및 리전 정책
- **4대 필수 표준 라벨**: 연계 Cloud KMS 키 및 Cloud Storage 버킷 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=kms-key-rotation-outage-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.
- **기본 배포 리전**: Cloud KMS 및 Cloud Storage 일반 인프라 기본 리전은 `asia-northeast3`을 적용한다.

---

## 5. 요구 사항 추적성 매핑 (Traceability Matrix: BRD -> SDD)

### 5.1 비즈니스 → 기능 요구 사항 매핑 (`BR` → `FR`, `1:N`)

| 비즈니스 요구 사항 (`BR`) | 기능 요구 사항 (`FR`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- |
| **BR-01** (계층형 환경 설정 및 KMS 키/버킷 자동 탐지) | **FR-01** (계층형 환경 설정 및 리소스 자동 탐지) | `diagnose.py` (`get_default_project`, `parse_args`) |
| **BR-02** (KMS 버전 및 객체 암호화 분포 교차 정밀 진단) | **FR-02** (핵심 운영 지표 및 설정 상태 정밀 진단) | `diagnose.py` (`check_key_versions`, `scan_bucket_objects`) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **FR-03** (가상 실행 스모크 테스트 모드) | `diagnose.py` (`get_mock_data`, `--dry-run`) |
| **BR-04** (3단계 온라인 재암호화 처방 및 리포트 생성) | **FR-04** (직관적 콘솔 조치 가이드 및 리포트 자동 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **FR-05** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

### 5.2 비즈니스 → 비기능 요구 사항 매핑 (`BR` → `NFR`, `M:N`)

| 비즈니스 요구 사항 (`BR`) | 비기능 요구 사항 (`NFR`) |
| :--- | :--- |
| **BR-01** (계층형 환경 설정 및 KMS 키/버킷 자동 탐지) | **NFR-02** (비대화형 환경 호환성) |
| **BR-02** (KMS 버전 및 객체 암호화 분포 교차 정밀 진단) | **NFR-01** (최소 IAM 권한 준수) |
| **BR-03** (가상 실행 기반 무중단 사전 검증) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |
| **BR-04** (3단계 온라인 재암호화 처방 및 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) |
| **BR-05** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (민감 정보 비식별화 및 보안 규약) |

---

## 6. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 계층형 환경 설정 및 리소스 자동 탐지
- **연관 BR**: `BR-01`
- **구현 상세**: CLI 인자(`--bucket`, `--config`, `--dry-run`, `--key-name`, `--keyring`, `--location`, `--project`) > `.env` > `gcloud config` 활성 설정 > 대화형 번호 선택기 순으로 KMS 키 및 버킷을 자동 확정한다.

### FR-02: 핵심 운영 지표 및 설정 상태 정밀 진단
- **연관 BR**: `BR-02`
- **구현 상세**: Cloud KMS 키 버전별 라이프사이클 상태와 Cloud Storage 객체별 암호화 키 버전 분포를 교차 대조해 `OK`, `WARNING`, `CRITICAL` 위험 등급을 산출한다.

### FR-03: 가상 실행(`--dry-run`) 스모크 테스트 모드
- **연관 BR**: `BR-03`
- **구현 상세**: `--dry-run` 플래그 입력 시 외부 GCP API 호출을 우회하고 내장된 모의 키 버전(v1~v3) 및 1,250개 객체 분포 데이터를 기반으로 전체 리포트를 1초 내에 출력한다.

### FR-04: 직관적 콘솔 조치 가이드 및 리포트 자동 생성
- **연관 BR**: `BR-04`
- **구현 상세**: 진단 완료 시 `report.md`를 자동 생성(덮어쓰기)하고, `gcloud kms keys versions restore`, `gcloud storage objects rewrite`, `gcloud kms keys versions disable` 3단계 복구 명령어와 콘솔 URL(Bare URL 표준)을 출력한다.

### FR-05: 사내 거버넌스 4대 필수 라벨링 적용
- **연관 BR**: `BR-05`
- **구현 상세**: 연계 Cloud KMS 키 및 Cloud Storage 리소스 구성 시 `managed-by=google-cloud-0-to-1`, `scenario=kms-key-rotation-outage-guard`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 7. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `KMS_LOCATION` | Cloud KMS 키 링 리전 | `asia-northeast3` |
| `KMS_KEY_RING` | 점검 대상 Cloud KMS 키 링 이름 | `prod-keyring` |
| `KMS_KEY_NAME` | 점검 대상 Cloud KMS 암호화 키 이름 | `customer-data-key` |
| `GCS_BUCKET_NAME` | CMEK 객체 분포 점검 대상 Cloud Storage 버킷명 | `""` (KMS 연동 버킷 자동 탐색) |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`
