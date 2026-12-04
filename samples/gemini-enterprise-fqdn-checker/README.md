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

# Gemini Enterprise 사내망 방화벽 FQDN 연결 진단기 (gemini-enterprise-fqdn-checker)

사내망 보안 정책상 와일드카드 도메인 등록이 불가한 환경에서 Gemini Enterprise App 정상 구동에 필요한 필수 코어 API, 인증, 정적 에셋 FQDN의 아웃바운드 443 및 DNS 연결성을 1분 만에 일괄 진단하고 방화벽 허용 명세를 자동 생성하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 증상이 발생한다면 즉시 진단 대상이다:
- [ ] 사내 보안 방화벽 규정상 와일드카드 도메인(`*.googleapis.com`, `*.gstatic.com`) 일괄 허용이 금지되어 있다.
- [ ] 사내 PC 또는 VDI 환경에서 Gemini Enterprise App 접속 시 흰 화면(Blank Page)만 표시되거나 스타일이 깨진다.
- [ ] 텍스트 질의는 동작하나 Deep Research, 멀티모달 이미지 생성 및 UI 렌더링 시 통신 에러가 발생한다 (`discoveryengine.clients6.google.com` 차단).
- [ ] Google Cloud 계정 인증(`accounts.google.com`, `auth.cloud.google.com`) 단계에서 세션이 만료되거나 무한 리다이렉트가 발생한다.
- [ ] Private Service Connect(PSC) 내부망 구성 후 필수 공개 FQDN의 외부 DNS 해독 또는 TCP 443 아웃바운드가 누락되어 있다.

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
Gemini Enterprise 필수 FQDN 사내망 연결성 진단 시작
--> 가상 실행 모드 (--dry-run) 활성화: 모의 방화벽 차단 시나리오를 분석한다.
카테고리         FQDN                                   DNS   TLS/443  지연(ms)  결과
---------------------------------------------------------------------------------------
Core API         discoveryengine.googleapis.com         OK    OK       32.5      [정상]
Core API         global-discoveryengine.googleapis.com  OK    OK       32.5      [정상]
Core API         discoveryengine.clients6.google.com    OK    FAIL     -         [차단]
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

| 역할 (Role) | 부여 대상 | 용도 |
| :--- | :--- | :--- |
| 권한 불필요 (Zero IAM) | 로컬 진단 실행 계정 | 사내 PC, VDI, VM, Cloud Shell에서 아웃바운드 TCP 443 소켓 진단 |
| `roles/compute.securityAdmin` | 네트워크 관리자 (선택) | Cloud Next Generation Firewall 아웃바운드 허용 규칙 생성 시 |

- **최우선 허용 코어 FQDN**: `discoveryengine.googleapis.com`, `discoveryengine.clients6.google.com`, `global-discoveryengine.googleapis.com`, `content-discoveryengine.googleapis.com`, `vertexaisearch.cloud.google.com`
- **인증 및 정적 자산 FQDN**: `accounts.google.com`, `auth.cloud.google.com`, `apis.google.com`, `www.gstatic.com`, `fonts.gstatic.com`
- **VPC 방화벽 콘솔**: 아웃바운드 규칙 확인 및 구성 ( https://console.cloud.google.com/networking/firewalls/list )
- **필수 4대 라벨 플래그**: `--labels=managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-fqdn-checker,env=sample,created-by=customer-engineer`

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 도입 배경, 성공 지표 및 비즈니스 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 네트워크 토폴로지, 병렬 DNS/TLS 시퀀스, `BR -> FR/NFR` 매핑, 보안 경계 및 환경 변수 규격
- [테스트 설계서 (TDD)](docs/TDD.md): 테스트 전략, `FR/NFR -> TC` 매핑, 테스트 케이스(`TC-01`~) 및 세부 CLI 호출 옵션 명세

---

## 5. 리소스 정리 (Teardown) 안내

본 도구는 클라우드 자원을 생성하지 않는 읽기 전용 네트워크 소켓 진단 유틸리티다. 진단 과정에서 발생하는 추가 과금이나 자원 잔류가 없다.
