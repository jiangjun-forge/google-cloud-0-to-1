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

# 비즈니스 요구 사항 명세서 (BRD): Cloud Armor 기반 Java4Shell (CVE-2026-114938) 가상 패치 및 노출 진단기 (As of 2026-11-18)

## 1. 배경 및 목적
OpenJDK `17.0.6+`, `21.x`, `25.x`, `27.x`가 AVX-512 VBMI 명령어를 지원하는 x86-64 프로세서에서 실행될 때 발생하는 `CVE-2026-114938` (Java4Shell, 보안 공지 `GCP-2026-082`) 원격 코드 실행(RCE) 및 서비스 거부(DoS) 취약점은 고정 문자열 시그니처가 없어 Cloud Armor 기본 제공 WAF 규칙(`java-v422-stable` 등)으로 탐지하거나 차단할 수 없다. 또한 OpenJDK 보안 패치나 `JDK_JAVA_OPTIONS` JVM 플래그 적용 전까지 외부 노출 면적을 줄이기 위해 Cloud Armor Custom CEL 기반 가상 패치(Virtual Patching)를 적용하려 할 때, `base64Decode() == ''` 부분 디코딩 우회, `request.body`/`request.params` 정책 선연결 순서 오류, `.urlDecode()`의 `+` 공백 치환 오탐 등 실환경 제약으로 장애나 보안 공백이 발생하기 쉽다.

본 미니 프로젝트(`cloud-armor-java4shell-guard`)는 사내 GCP 프로젝트 내 AVX-512 VBMI 해당 머신 시리즈(Compute Engine, GKE) 및 Cloud Run 런타임 노출 현황과 Cloud Armor Security Policy의 Custom CEL 방어 구성을 1분 만에 교차 진단하고, 즉시 적용 가능한 가상 패치 CLI 명령어 및 워크로드 근본 조치 가이드를 제공한다.

---

## 2. 핵심 비즈니스 요구 사항 (Business Requirements, 1 BR = 1 Atomic Concern)

| 요구 사항 ID | 요구 사항 명칭 | 상세 설명 | 우선순위 |
| :--- | :--- | :--- | :--- |
| **BR-01** | **계층형 환경 설정 및 대상 정책 자동 확정** | CLI 인자, `.env`, `gcloud config` 활성 설정 및 대화형 번호 선택기를 통해 점검 대상 프로젝트, 리전, Cloud Armor 정책을 자동 확정하여야 한다. | 필수 (P0) |
| **BR-02** | **AVX-512 VBMI 노출 워크로드 식별** | 사내 프로젝트 내 AVX-512 VBMI 지원 x86-64 머신 시리즈(Compute Engine, GKE 노드풀) 및 Cloud Run 런타임의 `JDK_JAVA_OPTIONS` 완화 적용 여부를 식별하여야 한다. | 필수 (P0) |
| **BR-03** | **Backend Service 정책 연결 및 본문 검사 상한 점검** | External ALB Backend Service의 Cloud Armor Security Policy 연결 상태와 `request-body-inspection-size` 64KB 설정 여부를 점검하여야 한다. | 필수 (P0) |
| **BR-04** | **Cloud Armor CEL 4대 실환경 함정 정적 감사** | `base64Decode() == ''` 부분 디코딩 우회, `Cookie`/JSON/XML 내 `.urlDecode()` 오탐, `application/x-www-form-urlencoded` 미분리 및 정규식 캡처 그룹 오류를 자동 검출하여야 한다. | 필수 (P0) |
| **BR-05** | **가상 실행(Dry-run) 기반 무중단 사전 검증** | 실제 GCP API 조회나 정책 변경 없이 `--dry-run` 플래그로 안전하게 진단 로직과 출력 서식을 검증할 수 있어야 한다. | 필수 (P0) |
| **BR-06** | **순서 보장 배포 CLI 및 근본 조치 가이드 제공** | Backend Service 선연결, 64KB 본문 검사 상한 설정, `--preview` 선적용 후 `--no-preview` 전환 명령 및 `JDK_JAVA_OPTIONS` 근본 조치 가이드를 제공하여야 한다. | 필수 (P0) |
| **BR-07** | **마크다운 진단 리포트(`report.md`) 자동 생성** | 진단 완료 시 사내 공유 및 복습용 표준 마크다운 리포트(`report.md`)를 스크립트 경로에 자동 기록 및 갱신하여야 한다. | 권장 (P1) |
| **BR-08** | **사내 거버넌스 4대 표준 리소스 라벨링 준수** | 테스트용 Cloud Armor 및 로드 밸런싱 리소스 생성 가이드에서 4대 표준 라벨(`managed-by=google-cloud-0-to-1`, `scenario=cloud-armor-java4shell-guard`, `env=sample`, `created-by=customer-engineer`)을 누락 없이 안내하여야 한다. | 필수 (P0) |

---

## 3. 대상 독자 및 이해관계자 (Target Audience)
- **클라우드 보안 및 SecOps 엔지니어 (`#SecOps`)**: 긴급 CVE 대응용 L7 WAF 가상 패치 정책 감사 및 Preview 로그 기반 무오탐 검증
- **인프라 및 플랫폼 아키텍트 (`#Architect`)**: GKE, Compute Engine, Cloud Run 워크로드의 AVX-512 VBMI 하드웨어 노출 범위 파악 및 근본 패치 계획 수립
- **애플리케이션 및 DevOps 실무자 (`#Developer`)**: `JDK_JAVA_OPTIONS` 임시 우회 플래그 적용 및 OpenJDK 베이스 이미지 업그레이드 이행
