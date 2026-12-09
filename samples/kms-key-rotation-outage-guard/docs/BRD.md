<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): Cloud KMS CMEK 키 순환 및 구버전 비활성화 장애 예방기 (kms-key-rotation-outage-guard)

## 1. 배경 및 목적
Cloud KMS 암호화 키(CMEK) 자동 순환 후 구버전(CryptoKeyVersion) 키를 비활성화하거나 삭제할 때 Cloud Storage 객체 및 영구 데이터의 복호화 실패로 인한 대형 서비스 장애(Outage)를 사전 탐지하고 안전한 데이터 재암호화(Rewrite) 워크플로우를 처방하는 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`kms-key-rotation-outage-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 KMS 키/버킷 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, Cloud KMS 리전, 키 링, 암호화 키 및 연동 Cloud Storage 버킷을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **KMS 버전 및 객체 암호화 분포 교차 정밀 진단** | Cloud KMS 키 버전별 라이프사이클 상태(`ENABLED`, `DISABLED`, `DESTROY_SCHEDULED`)와 Cloud Storage 객체별 암호화 키 버전 분포를 교차 대조하여 `OK`, `WARNING`, `CRITICAL` 장애 위험 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud KMS 및 Cloud Storage 조회 없이 `--dry-run` 모드로 내장 모의 키 버전(v1~v3) 및 객체 분포 진단 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **3단계 온라인 재암호화(`rewrite`) 처방 및 리포트 생성** | 보안 및 운영 실무자가 구버전 키 비활성화 전 안전하게 집행할 수 있는 `restore` -> `rewrite` -> `disable` 3단계 복구 명령어, 콘솔 URL 및 표준 리포트(`report.md`)를 자동 생성하여야 한다. | 필수 (P0) |
| **BR-05** | **사내 거버넌스 4대 필수 라벨링 준수** | 연계 Cloud KMS 키 링 및 Cloud Storage 버킷 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: CMEK 키 순환 수명 주기 및 무중단 재암호화 표준 수립
- **클라우드 개발 및 운영 실무자**: 구버전 키 비활성화 전 Cloud Storage 객체 복호화 종속성 사전 점검
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/cloudkms.viewer`, `roles/storage.objectViewer`) 준수 및 암호화 키 장애 예방
