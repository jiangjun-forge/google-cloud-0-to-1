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

# Cloud KMS CMEK 키 순환 및 구버전 비활성화 장애 예방기 (`kms-key-rotation-outage-guard`)

Cloud KMS 암호화 키(CMEK) 자동 순환 후 구버전(CryptoKeyVersion) 키를 비활성화하거나 삭제할 때 Cloud Storage 객체 및 영구 데이터의 복호화 실패로 인한 서비스 장애를 사전 탐지하고 안전한 데이터 재암호화(`rewrite`) 워크플로를 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] Cloud KMS CMEK 키를 90일 주기로 자동 순환(Rotation) 설정한 뒤 구버전 키를 안전하게 정리하려는 경우
- [ ] 구버전 키를 비활성화(`DISABLED`) 또는 파기 예정(`DESTROY_SCHEDULED`)으로 전환하기 전 잔존 암호화 객체 여부를 검증해야 하는 경우
- [ ] 구버전 키 비활성화로 Cloud Storage 다운로드 또는 BigQuery 조회 시 400/403 KMS 복호화 거부 장애가 발생하는 사태를 방지하려는 경우
- [ ] 최신 주 버전(Primary Version) 키로 기존 Cloud Storage 객체들을 무중단 온라인 재암호화(`rewrite`)하려는 경우

---

## 2. 빠른 시작 (Quickstart)

```bash
# 1단계: 모의 데이터 가상 실행 (GCP 과금 및 권한 불필요)
python diagnose.py --dry-run

# 2단계: 대화형 환경 설정 마법사 실행 (선택 사항, .env 자동 생성)
python diagnose.py --config

# 3단계: 환경 변수 및 gcloud 활성 설정 기반 실시간 진단
python diagnose.py
```

**터미널 진단 출력 미리보기:**
```text
================================================================================
Cloud KMS CMEK 키 순환 및 구버전 비활성화 장애 예방 리포트
진단 모드: 가상 실행 (Dry-run) | 대상 프로젝트: sample-project-id
현재 주 버전(Primary): 버전 3 | 자동 순환 주기: 90일 (7,776,000초)
================================================================================
[1단계] Cloud KMS CryptoKey 버전별 라이프사이클 상태 점검
v3 (Primary, ENABLED) -> OK | v2 (ENABLED) -> WARNING | v1 (DESTROY_SCHEDULED) -> CRITICAL
```

세부 CLI 옵션(`--location`, `--keyring`, `--key-name`, `--bucket` 등)과 환경 변수 폴백 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참조한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 |
| :--- | :--- | :--- |
| Cloud KMS | `roles/cloudkms.viewer` | `cloudkms.cryptoKeys.get`, `cloudkms.cryptoKeyVersions.list` |
| Cloud Storage | `roles/storage.objectViewer` | `storage.buckets.get`, `storage.objects.get`, `storage.objects.list` |

- Cloud KMS 콘솔 ( https://console.cloud.google.com/security/kms )
- Cloud KMS 키 순환 및 버전 관리 ( https://cloud.google.com/kms/docs/key-rotation )
- Cloud Storage 고객 관리 암호화 키(CMEK) 관리 ( https://cloud.google.com/storage/docs/encryption/customer-managed-keys )
- 4대 필수 표준 라벨 플래그: `--labels=managed-by=google-cloud-0-to-1,scenario=kms-key-rotation-outage-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 종단간 시퀀스, CMEK 종속성 설계 원리 및 비기능 규약(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 추적성 매핑, 전체 CLI 옵션, 환경 변수 규격 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 읽기 전용으로 동작하므로 클라우드 자원을 생성하지 않는다. 실습용 테스트 버킷을 생성한 경우 아래 명령으로 정리한다:

```bash
gcloud storage rm -r gs://BUCKET_NAME --quiet
```
