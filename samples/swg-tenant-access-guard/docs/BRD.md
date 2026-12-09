<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 사내 관문 SWG 헤더 주입 및 Context-Aware Access 단말기 인가 진단 (swg-tenant-access-guard)

## 1. 배경 및 목적
금융권 및 엔터프라이즈 환경에서 사내 관문 프록시(SWG)의 테넌트 제한 HTTP 헤더 주입 상태와 Context-Aware Access(CAA) 인가 단말기 접근 통제 정책을 종합 진단하여, 금융보안원 생성형 AI 보안대책 이행서 준수 및 외부 비인가 조직으로의 데이터 유출을 효과적으로 방어한다.

사내 클라우드 운영 환경에서 인프라 담당자와 보안 및 아키텍처 실무자가 수동 콘솔 점검에 의존할 경우 설정 누락, 장애 인지 지연, 불필요한 비용 누수가 발생할 수 있다. 본 미니 프로젝트(`swg-tenant-access-guard`)는 현장 실무에서 즉시 실행 가능한 자동화 진단 및 조치 가이드를 제공하여 운영 안정성을 체계적으로 확보한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 조직/프록시 정보 자동 탐지** | CLI 인자, `.env`, `gcloud config` 순으로 대상 Google Cloud 조직 ID, 허용 사내 도메인, 인가 관리자 보안 그룹 이메일 및 사내 SWG 프록시 URL을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **SWG 2대 헤더 및 Context-Aware Access 단말기 정책 진단** | 사내 SWG 프록시의 `X-GoogApps-Allowed-Domains` 및 `X-Goog-Allowed-Resources` 헤더 주입 상태와 Access Context Manager 단말기 접근 레벨 및 보안 그룹 바인딩을 점검하여 `PASS`, `WARNING`, `FAIL`을 판정하여야 한다. | 필수 (P0) |
| **BR-03** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 SWG 프록시 연결 및 GCP API 호출 없이 `--dry-run` 모드로 4대 통제 점검과 base64url 헤더 계산 로직을 안전하게 검증하여야 한다. | 필수 (P0) |
| **BR-04** | **base64url 헤더 권장값, ACM 복구 명령 및 콘솔 가이드 제공** | 보안 및 네트워크 관리자가 즉시 반영할 수 있는 `X-Goog-Allowed-Resources` base64url 인코딩 문자열, Squid/Envoy 설정 스니펫, Access Context Manager 복구 명령 및 콘솔 URL을 제시하여야 한다. | 필수 (P0) |
| **BR-05** | **표준 마크다운 리포트(`report.md`) 자동 생성 및 덮어쓰기** | 금융보안원 보안대책 이행서 소명용 진단 결과와 설정 가이드를 표준 마크다운 리포트(`report.md`)로 자동 기록 및 갱신하여야 한다. | 필수 (P0) |
| **BR-06** | **사내 거버넌스 4대 필수 라벨링 준수** | Access Context Manager 정책 및 인가 연계 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해 관계자 (Target Audience)
- **인프라 및 플랫폼 아키텍트**: 사내 관문 SWG 테넌트 제한 및 단말기 인가(CAA) 보안 경계 표준 수립
- **클라우드 개발 및 운영 실무자**: 개인 계정 차단 및 외부 조직 우회 차단 헤더 주입 상태 신속 점검
- **보안 및 비용 거버넌스 담당자**: 최소 읽기 권한(`roles/accesscontextmanager.policyReader`, `roles/resourcemanager.organizationViewer`) 기반 비파괴 규제 감사 수행
