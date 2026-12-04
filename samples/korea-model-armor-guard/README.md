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

# 서울 리전 Model Armor 기능 제약 및 한국형 가드레일 하이브리드 보완 진단기 (korea-model-armor-guard)

대한민국 서울 리전(`asia-northeast3`) 환경에서 엄격한 데이터 레지던시(Strict Data Residency Enforcement) 활성화 시 Model Armor가 Sensitive Data Protection(SDP) 필터만 네이티브 지원하고 프롬프트 인젝션, 악성 URL, RAI 필터는 글로벌 처리 허용 시에만 작동하는 스펙으로 인해 발생하는 보안 사각지대와 데이터 국외 이전 위험을 진단하고, 한국형 민감 정보(Korea-specific InfoTypes) 및 온소일(On-Soil) 하이브리드 가드레일 파이프라인을 처방하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 금융감독원 혁신 금융 서비스 지정 또는 개인 정보 보호법 준수를 위해 생성형 AI 데이터 처리를 서울 리전(`asia-northeast3`) 내에서만 완결해야 할 때
- [ ] Model Armor 콘솔에서 프롬프트 인젝션 및 악성 URL 차단 필터를 활성화했으나 서울 리전 로컬 엔진 부재로 검사 누락 또는 국외 이전 위험이 우려될 때
- [ ] 서울 리전에서 SDP만 지원되는 제약을 보완하기 위해 로컬 온소일 가드레일 계층을 함께 설계해야 할 때
- [ ] SDP 템플릿에 `KOREA_RRN`, `KOREA_PASSPORT`, `KOREA_DRIVERS_LICENSE_NUMBER`, `KOREA_ARN`, `KOREA_BRN`, `KOREA_NHI_NUMBER` 등 한국 전용 민감 정보가 누락되었을 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
Model Armor 서울 리전 규제 준수 정합성 진단 시작 (프로젝트: sample-project-id, 리전: asia-northeast3)
--> 가상 실행 모드 (--dry-run) 활성화: 사전 시뮬레이션 Model Armor 템플릿 데이터를 분석한다.
=========================================================================================================
템플릿 이름                           리전                 인포타입 수       프롬프트인젝션            심각도
---------------------------------------------------------------------------------------------------------
ma-template-seoul-finance        asia-northeast3    3            ENABLED (지원불가)     CRITICAL
ma-template-global-uncompliant   us-central1        6            ENABLED            CRITICAL
ma-template-hybrid-hardened      asia-northeast3    6            DISABLED           HEALTHY
=========================================================================================================
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--location`, `--template`, `--json`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 설명 |
| :--- | :--- |
| `Model Armor 뷰어(roles/modelarmor.viewer)` | Model Armor 템플릿 읽기 권한 (`modelarmor.templates.get`, `modelarmor.templates.list`) |
| `DLP 리더(roles/dlp.reader)` | Sensitive Data Protection 검사 템플릿 조회 권한 (`dlp.inspectTemplates.get`) |

### 핵심 조치 및 참조 링크
- Model Armor 제품 개요 및 리전 가용성 ( https://cloud.google.com/security/products/model-armor )
- Model Armor 템플릿 구성 가이드 ( https://docs.cloud.google.com/model-armor/overview )
- Sensitive Data Protection 리전 위치 ( https://cloud.google.com/sensitive-data-protection/docs/locations )
- 서울 리전 SDP 전용 템플릿 및 한국 6대 InfoTypes 생성 후, 로컬 온소일 살균기(패턴 코드는 [SDD](docs/SDD.md) 참조)와 직렬 연동한다.
- Model Armor 및 Sensitive Data Protection 리소스 배포 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=korea-model-armor-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 온소일 하이브리드 가드레일 설계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 읽기 전용 진단 스크립트이므로 자체적으로 리소스를 생성하지 않는다. 테스트 목적으로 생성한 Model Armor 또는 SDP 템플릿은 아래 명령어로 삭제한다:
```bash
gcloud beta model-armor templates delete [TEMPLATE_NAME] --location=asia-northeast3 --quiet
gcloud dlp inspect-templates delete [DLP_TEMPLATE_NAME] --location=asia-northeast3 --quiet
```
