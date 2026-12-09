<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 온프레미스 대용량 영상 STS 보안 전송 파이프라인 진단기 (storage-transfer-secure-uploader)

## 1. 배경 및 목적
온프레미스 파일 서버에 보관된 대용량 영상(400GB 이상)을 Storage Transfer Service(STS)를 통해 Cloud KMS 암호화 및 무결성 검증을 거쳐 Cloud Storage로 안전하게 이관하는 진단 도구다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`storage-transfer-secure-uploader`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 버킷/에이전트 풀 자동 탐지** | CLI 인자, `.env`, `gcloud config` 및 대화형 번호 선택기 순으로 대상 프로젝트, 타깃 Cloud Storage 버킷, 온프레미스 STS 에이전트 풀 및 대역폭 상한을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **PAP, CMEK, 에이전트 풀 및 대역폭 제한 정밀 진단** | 타깃 버킷 공개 접근 차단(PAP), 서울 리전 Cloud KMS CMEK 바인딩, STS 에이전트 풀 연결 상태 및 대역폭 제한 구성을 점검하여 `PASS`, `WARN`, `FAIL` 등급을 산출하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 Cloud Storage 및 Storage Transfer Service 호출 없이 `--dry-run` 모드로 5대 보안 전송 사전 점검 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **`gcloud transfer` 보안 전송 명령 및 콘솔 가이드 제공** | 운영 실무자가 검토 후 즉시 집행할 수 있는 `gcloud transfer jobs create` 보안 전송 명령어, 대역폭 제어 가이드 및 콘솔 조치 URL을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기** | 5대 단계 점검 현황 및 보안 전송 가이드를 사내 공유 및 복습용 표준 리포트(`report.md`)로 자동 기록 및 갱신하여야 한다. | 필수 (P0) |
| **BR-06** | **사내 거버넌스 4대 필수 라벨링 준수** | STS 연계 버킷, 전송 작업 및 Cloud KMS 키 링 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 온프레미스 대용량 미디어 보안 이관 및 대역폭 Throttling 표준 수립
- **클라우드 개발 및 운영 실무자**: STS 온프레미스 에이전트 풀 연결 상태 및 타깃 버킷 암호화 사전 점검
- **보안 및 비용 거버넌스 담당자**: 최소 권한 범위(`roles/storage.admin`, `roles/storagetransfer.admin`) 내 비파괴 사전 감사 및 PAP/CMEK 통제 검증
