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

# Gemini Enterprise 에이전트 마켓플레이스 차단 및 사내 거버넌스 진단기 (gemini-enterprise-governance-guard)

Gemini Enterprise 환경에서 외부 공개 에이전트 마켓플레이스 접근 차단, 사내 승인 커스텀 에이전트 강제 정책, 미승인 스킬 체이닝 위험 및 Microsoft Entra ID(Workforce Identity Federation) SSO 400 인증 오류를 1분 만에 자동 진단하고 복구 처방을 제공하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 전사 임직원이 외부 공개 마켓플레이스 에이전트에 접근해 사내 기밀 데이터를 전송할 위험이 있다.
- [ ] 마켓플레이스 구매/조달 담당자 미지정으로 인해 에이전트 승인 요청에 혼선이 생기거나 임의 활성화된다.
- [ ] 일반 사용자가 검증되지 않은 외부 서드파티 스킬을 워크플로우에 임의 연결하지 못하도록 차단해야 한다.
- [ ] Microsoft Entra ID와 Google Cloud Workforce Identity Federation(WIF) SSO 로그인 시 클레임 매핑 누락으로 HTTP 400 Bad Request 에러가 발생한다.

---

## 2. 빠른 시작 (Quickstart)

> [!TIP]
> Cloud Shell 접속 환경 구성 및 저장소 클론(`git clone`) 방법은 루트의 [메인 README](../../README.md)를 참고한다.

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
Gemini Enterprise 에이전트 거버넌스 및 SSO 상태 진단 시작 (sample-project-id)
--> 가상 실행 모드 (--dry-run) 활성화: 사전 시뮬레이션 거버넌스 및 WIF 데이터를 분석한다.
거버넌스 점검 범주          상태      진단 내용
-----------------------------------------------------------------------------------------
에이전트 마켓플레이스 통제  CRITICAL  공개 에이전트 마켓플레이스 접근 허용 상태 감지
사내 스킬 거버넌스          CRITICAL  미검증 외부 스킬/에이전트 활성화 감지
Workforce Identity SSO 인증 CRITICAL  WIF 속성 매핑 필수 클레임 누락 (HTTP 400 오류 원인)
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

기본 실행 모드 외의 세부 CLI 호출 옵션 및 테스트 케이스는 [테스트 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

| 역할 (Role) | 용도 |
| :--- | :--- |
| `roles/discoveryengine.viewer` | Gemini Enterprise 앱 마켓플레이스 정책 및 등록 스킬 조회 |
| `roles/iam.workforcePoolViewer` | Workforce Identity Federation 풀 및 속성 매핑 조회 |

- **마켓플레이스 차단 및 스킬 일시 중지**: Gemini Enterprise 관리 콘솔 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )에서 승인 에이전트만 노출하고 미승인 외부 스킬을 `Suspend` 처리한다.
- **Workforce Identity Federation 콘솔**: OIDC/SAML 풀 및 공급업체 속성 매핑 점검 ( https://console.cloud.google.com/iam-admin/workforce-pools )
- **Entra ID WIF 400 오류 복구 CLI**:
  ```bash
  gcloud iam workforce-pools providers update-oidc [PROVIDER_ID] \
      --workforce-pool=[POOL_ID] --location=global \
      --attribute-mapping="google.subject=assertion.sub,attribute.user_email=assertion.email,attribute.display_name=assertion.name"
  ```
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-governance-guard,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 거버넌스 토폴로지, 감사 시퀀스, `BR -> FR/NFR` 매핑, 보안 경계 및 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 읽기 전용 진단 스크립트이므로 자체적으로 리소스를 생성하지 않는다. 테스트 목적으로 생성한 Workforce Identity 풀은 다음 명령어로 삭제한다:
```bash
gcloud iam workforce-pools delete [WORKFORCE_POOL_ID] --location=global --quiet
```
