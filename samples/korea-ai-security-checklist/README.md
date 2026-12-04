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

# Gemini & Gemini Enterprise 도입을 위한 한국형 AI 보안성 심의 체크리스트 진단기 (korea-ai-security-checklist)

사내 정보보호팀, CISO 및 금융감독원, 금융보안원의 생성형 AI 도입 보안성 심의에 대비하여, 구글의 고객 데이터 비학습(No-Training) 정책, 인적 검토 배제(No Human Review), ISO/IEC 42001 국제 인증, 개인정보보호위원회 생성형 AI 안내서, 대한민국 인공지능 기본법 및 사내 GCP 프로젝트의 실제 기술적 통제(VPC-SC, CMEK, Cloud Audit Logs) 상태를 실시간 대조하여 20대 핵심 보안 체크리스트 완제품 소명서(`report.md`)를 자동 생성하는 컴플라이언스 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 사내 업무 혁신을 위해 Gemini API(Vertex AI) 또는 Gemini Enterprise app을 도입하려 하나, 정보보호팀 및 CISO 보안성 심의 승인 장벽에 부딪혔을 때
- [ ] 보안팀으로부터 수십 개 문항의 체크리스트(데이터 재학습 여부, 전송 암호화, 인적 검토, 접근 통제 등)를 수신했으나 구글 공식 약관과 기술적 증적 작성이 막막할 때
- [ ] 금융감독원, 금융보안원 보안성 심의 또는 K-ISMS 심사를 앞두고 클라우드 프로젝트의 실제 보안 설정(CMEK, Cloud Audit Logs, Bucket Lock)을 객관적으로 입증해야 할 때
- [ ] 사내 도입 검토 초기 단계에 승인용 보안 소명 보고서를 신속하게 확보하고자 할 때

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

```text
* 본 진단 결과는 report.md 파일에 완제품 'AI 보안성 심의 소명서' 양식으로 자동 생성되었다.
  * 사내 보안팀 또는 금융감독원/금융보안원 보안성 심의 질의서 대응 시 report.md 표를 즉시 활용할 수 있다.
========================================================================================================
[안내] 복습 및 사내 보안팀 제출용 소명서가 생성(덮어쓰기)되었다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

상세 CLI 옵션(`--project`, `--region`, `--target-service`, `--json`) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 최소 IAM 권한

| 역할 (Role) | 설명 |
| :--- | :--- |
| `조직 뷰어(roles/resourcemanager.organizationViewer)` | 사내 조직 정책(`resourceLocations`, `allowedPolicyMemberDomains` 등) 조회 권한 |
| `Cloud Logging 뷰어(roles/logging.viewer)` | Cloud Audit Logs 데이터 접근 감사 로깅 활성화 상태 조회 권한 |
| `Cloud KMS 뷰어(roles/cloudkms.viewer)` | Cloud KMS 키링 및 CMEK 적용 상태 확인 권한 |

### 핵심 조치 및 참조 링크
- 실행 후 생성된 [report.md](report.md) 및 20대 문항 명세 [docs/CHECKLIST.md](docs/CHECKLIST.md)를 보안성 심의 첨부 증적으로 활용한다.
- Google Cloud 생성형 AI 데이터 거버넌스 및 CDPA ( https://cloud.google.com/terms/data-processing-addendum )
- Google Cloud ISO/IEC 42001 인증 현황 ( https://cloud.google.com/security/compliance/iso-42001 )
- 미흡(`WARN`/`FAIL`) 항목 보완 시 서울 리전(`asia-northeast3`) Cloud KMS CMEK 적용, Cloud Audit Logs(`DATA_READ`/`DATA_WRITE`) 활성화 및 `gcp.resourceLocations` 조직 정책을 설정한다.
- 통제 대상 GCP 리소스 생성 시 4대 표준 라벨을 필수로 적용한다:
  `--labels=managed-by=google-cloud-0-to-1,scenario=korea-ai-security-checklist,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~) 명세
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 런타임 토폴로지, 상호작용 시퀀스, 보안 경계 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 상세 옵션, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 순수 읽기 전용 진단 도구이므로 별도의 클라우드 인프라 자원을 생성하지 않으며, 추가 삭제 절차가 필요하지 않다.
