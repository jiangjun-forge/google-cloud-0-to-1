<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
All contents, designs, and code examples are subject to change, modification, or removal at any time without notice.

[고지 사항] 본 저장소 및 문서는 구글 (Google LLC) 소유이며 Apache 2.0 라이선스 하에 예시 (Sample) 용도로 제공된다.
프로덕션 환경용이 아니며, 사전 통지 없이 언제든지 수정, 변경 또는 삭제될 수 있다.
-->

# 비즈니스 요구 사항 명세서 (BRD): 국가 핵심 기술(NCT) 생성형 AI 보안 통제 및 데이터 주권 진단기 (korea-nct-compliance-checker)

---

## 1. 비즈니스 개요 및 프로젝트 목적 (Executive Summary)

### 1.1 배경 및 추진 배경
대한민국 첨단 제조업(반도체, 디스플레이, 이차전지, 자동차, 조선 등)은 국가 안보와 국민 경제에 직결되는 「국가 핵심 기술(National Core Technology)」을 보유하고 있다. 생성형 AI를 활용한 R&D 설계 지원 및 제조 공정 혁신 수요가 급증하고 있으나, 퍼블릭 클라우드 도입 시 산업기술보호법상 데이터의 국외 이전 및 무허가 기술 수출에 대한 법적 처벌 위험이 최대 장애물로 작용하고 있다.

### 1.2 비즈니스 난제 (Pain Points)
1. **무허가 기술 수출 형사 처벌 위험**: 산업기술보호법 제11조에 따라 국가 핵심 기술을 해외로 이전하거나 외국 기업에 접근을 허용하는 경우 "기술 수출"로 간주되며, 승인 또는 신고 없이 해외 리전에 데이터를 저장할 경우 제36조에 따라 3년 이상의 유기징역 및 최대 5배 징벌적 손해배상 처벌 대상이 된다.
2. **클라우드 제공자(CSP) 접근에 대한 보안 불신**: 클라우드 사업자 엔지니어가 평문 데이터에 접근하거나, 해외 데이터센터로 백업 데이터가 무단 복제될 수 있다는 사내 보안 부서의 우려가 존재한다.
3. **RAG 벡터 데이터의 사외 유출 우려**: 임직원이 사내 R&D 기밀 도면이나 공정 파라미터를 LLM RAG(검색 증강 생성) 벡터 데이터베이스에 적재하는 과정에서 통제권을 상실할 위험이 존재한다.

### 1.3 프로젝트 목표
산자부 및 한국산업기술보호협회(KAITS) 보안 관리 안내서의 7대 핵심 기술 통제 전수를 자동 감사하고, 결격 항목별 복구 명령어를 처방하여 국가 기밀 유출 리스크를 예방한다.

---

## 2. 규제 및 법적 프레임워크 사실 관계 (Regulatory Framework)

본 명세서는 현행 대한민국 산업기술보호법 및 주무 부처 행정 지침을 근거로 삼는다.

| 법령 및 지침 | 핵심 규제 요건 |
| :--- | :--- |
| **산업기술보호법 제2조 제2호** | 해외 유출 시 국가 안보 및 국민 경제에 악영향을 주는 산업기술을 국가 핵심 기술로 지정한다. |
| **산업기술보호법 제10조** | 보유 기관의 보호 구역 설정, 출입 통제, 암호화 및 데이터 접근 기록 관리 의무를 규정한다. |
| **산업기술보호법 제11조** | 국외 이전 및 외국 기업 제공을 기술 수출로 규정하며, 정부 R&D 기술은 사전 승인, 자체 개발 기술은 사전 신고를 요구한다. |
| **산자부 및 KAITS 보안 관리 안내서** | 국내 물리적 위치 한정(`asia-northeast3`), 자체 키(CMEK) 이중 암호화, 외국 기업 및 CSP 임의 접근 차단, 접근 기록 보존을 요구한다. |

---

## 3. 이해 관계자 및 대상 페르소나 (Stakeholders & Personas)

| 페르소나 | 주요 관심사 및 목표 | 본 솔루션을 통한 비즈니스 혜택 |
| :--- | :--- | :--- |
| **제조 대기업 CISO / 보안 임원** | 산업기술 유출 혐의 방어 및 산자부 실사 소명 | 7대 기술 통제 전수 리포트를 통해 데이터 해외 무단 이전 결격 사유 해소 |
| **특허 및 지식재산권(IP) 법무팀** | 산업기술보호법 제11조 기술 수출 위반 과징금/처벌 예방 | 서울 리전 국소화 증빙을 통해 적법한 R&D 클라우드 활용 근거 확보 |
| **정부 감사관 (산자부 / 국정원 NISC)** | 국가 핵심 기술 보안 관리 안내서 기술 기준 준수 감사 | 표준화된 객관적 진단 결과 표를 통해 현장 실사 시간 단축 |
| **첨단 R&D 클라우드 인프라 리드** | 반도체/배터리 엔지니어링 환경에 안전한 AI 플랫폼 제공 | 인프라 거버넌스 템플릿(Org Policy, CMEK, IAM Deny) 즉시 확보 |

---

## 4. 프로젝트 범위 및 경계 정의 (Scope & Boundary)

### 4.1 In-Scope (클라우드 인프라 기술적 통제 전수)
- Google Cloud 환경에서 자동 검증 가능한 7대 핵심 기술적 통제 전수:
  1. `gcp.resourceLocations` 서울 리전 강제 (물리적 위치 국내 한정)
  2. RAG 벡터 인덱스 사외 적재 차단 IAM Deny (`aiplatform.indexes.*`)
  3. Cloud KMS 자체 관리 암호화 키(CMEK) 이중 암호화
  4. Vertex AI 서울 리전 엔드포인트 격리 (`asia-northeast3-aiplatform`)
  5. Cloud Audit Logs 데이터 접근 감사 로깅 (`DATA_READ`, `DATA_WRITE`)
  6. 사외/외국 계정 공유 차단 조직 정책 (`iam.allowedPolicyMemberDomains`)
  7. 클라우드 제공자 임의 접근 사전 승인 강제 (`Access Approval` / `Access Transparency`)

### 4.2 Out-of-Scope (관리적, 물리적 통제)
- 산업통상자원부 장관 대상 사전 수출 승인 및 신고 행정 절차 신청
- 연구원 대상 보안 서약서 징구 및 퇴직자 영업비밀 유지 교육
- 연구소 및 팹(Fab) 물리적 보안 게이트 출입 통제

---

## 5. 상세 비즈니스 요구 사항 명세 (Business Requirements)

| 요구 사항 ID | 통제 영역 | 법적/안내서 근거 | 상세 요구 사항 및 비즈니스 목적 |
| :--- | :--- | :--- | :--- |
| **BR-01** | 물리적 국내 위치 | 법 제11조, 안내서 제1장 | 조직 정책 `constraints/gcp.resourceLocations`를 서울 리전(`asia-northeast3`)으로 강제하여, 비인가 해외 리전 생성을 차단하고 불법 기술 수출을 방어하여야 한다. |
| **BR-02** | 사외 유출 차단 | 법 제10조, 안내서 제3장 | 미승인 RAG 벡터 인덱스 생성 권한(`aiplatform.indexes.*`)을 IAM Deny 정책으로 차단하여 핵심 설계 도면의 사외 벡터화를 차단하여야 한다. |
| **BR-03** | 이중 암호화 의무 | 안내서 제2장 | 기업이 자체 관리하는 Cloud KMS CMEK 키로 1차 암호화하고 CSP가 2차 암호화하는 Dual Encryption 체계를 수립하여 CSP의 평문 접근을 배제하여야 한다. |
| **BR-04** | 국내 격리 추론 | 안내서 제1장 | AI 추론 엔드포인트를 대한민국 서울 리전(`asia-northeast3-aiplatform.googleapis.com`)으로 국소화하여 국외 추론 경유를 차단하여야 한다. |
| **BR-05** | 감사 추적 | 법 제10조 | Cloud Audit Logs 데이터 접근 로그(`DATA_READ`, `DATA_WRITE`)를 실시간 수집하고 안전하게 보관하여 산자부 감사 증빙을 확보하여야 한다. |
| **BR-06** | 외국 기업 배제 | 안내서 제3장 | 조직 정책 `constraints/iam.allowedPolicyMemberDomains`를 적용하여 사전 승인된 사내 Google Workspace 도메인 외 외부 개인 계정 바인딩을 차단하여야 한다. |
| **BR-07** | 제공자 임의 접근 차단 | 안내서 제2장 | Google Cloud 엔지니어가 장애 지원 등을 위해 데이터에 접근하려 할 때 사내 사전 승인을 강제하는 `Access Approval`을 활성화하여야 한다. |
| **BR-08** | 사내 거버넌스 4대 필수 라벨링 준수 | 사내 클라우드 거버넌스 규정 | 국가 핵심 기술 워크로드 리소스 프로비저닝 시 4대 표준 라벨(`managed-by`, `scenario`, `env`, `created-by`)을 필수로 주입하여 FinOps 비용 추적성을 확보하여야 한다. |

---

## 6. 검증 및 인수 판정 기준 (Acceptance Criteria)

- [x] 7대 기술 통제 항목이 누락 없이 진단 결과 표에 출력되는가?
- [x] 각 결격 항목 발생 시 법 제10조, 제11조 및 안내서 조항과 해결 CLI 명령어가 제시되는가?
- [x] `--dry-run` 모드가 정상 작동하는가?
- [x] 산자부 및 국정원 조사관에게 즉시 제출 가능한 공적 감사 보고서 양식을 충족하는가?
