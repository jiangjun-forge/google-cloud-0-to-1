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

# Gemini Enterprise 도입을 위한 도메인 충돌(`domain_in_use`) 진단기

Gemini Enterprise 도입 시 사내 도메인이 기존 비관리 계정에 의해 선점되어 발생하는 도메인 충돌(`domain_in_use`)을 진단하고, Google Workspace 라이선스 구매 없이 `Cloud Identity Free`를 활용하여 독립적인 엔터프라이즈 AI 환경을 배포하도록 지원하는 진단 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

- [ ] 계열사에 Gemini Enterprise를 배포할 때 사내 도메인이 이미 사용 중이라는 에러(`domain_in_use`)로 신규 테넌트 개설이 차단된다.
- [ ] 유료 Google Workspace 라이선스 없이 무료 `Cloud Identity Free` 계정만으로 Gemini Enterprise를 독립 배포해야 한다.
- [ ] 임직원이 과거 회사 이메일로 무료 서비스에 개별 가입해 도메인이 비관리(Unmanaged) 상태로 선점되어 중앙 거버넌스로 편입해야 한다.

---

## 2. 빠른 시작 (Quickstart)

1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```
```text
Gemini Enterprise 도입을 위한 도메인 충돌(domain_in_use) 및 Cloud Identity 진단 리포트
진단 모드: 가상 실행 (Dry-run) | 점검 대상 도메인: example.com
* 충돌 증상 코드: domain_in_use (비관리 테넌트 선점, 미관리 사용자 8명)
* DNS 검증 상태: NOT VERIFIED (google-site-verification TXT 레코드 등록 필요)
* Cloud Identity Free 지원 여부: 지원 가능 (50+개 무료 라이선스 즉시 제공)
```

2) 사내 환경 대화형 설정 (선택 사항)
```bash
python diagnose.py --config
```

3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 서비스 / 영역 | 필요 역할 또는 권한 | 목적 |
| :--- | :--- | :--- |
| 사내 DNS 관리자 | DNS 레코드(TXT) 추가 및 갱신 | Google 도메인 소유권 확인 토큰 등록 |
| Google Admin Console | 슈퍼 관리자(Super Admin) | 도메인 소유권 인수, 미관리 사용자 통합 및 라이선스 할당 |

- Google Admin Console 도메인 관리 ( https://admin.google.com/ac/domains/manage )
- Google Admin Console 사용자 관리 ( https://admin.google.com/ac/users )
- Google Admin Console 결제 및 구독 ( https://admin.google.com/ac/billing/subscriptions )
- 도메인 충돌(`domain_in_use`) 해결 가이드 ( https://support.google.com/a/answer/11112794 )
- 연계 클라우드 리소스 생성 시 4대 표준 라벨 필수 적용:
```bash
--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-domain-resolver,env=sample,created-by=customer-engineer
```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스, `BR -> FR/NFR` 매핑, 기능 및 비기능 설계, 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 진단 도구는 도메인 충돌 여부 및 DNS 상태를 조회하는 진단기이므로 별도의 클라우드 인프라 자원을 생성하지 않는다. 테스트 완료 후 불필요한 DNS TXT 레코드는 DNS 공급자 관리 화면에서 삭제한다.
