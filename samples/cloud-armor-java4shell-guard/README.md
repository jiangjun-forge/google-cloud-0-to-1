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

# Cloud Armor 기반 Java4Shell (CVE-2026-114938) 가상 패치 및 노출 진단기

OpenJDK `17.0.6+` AVX-512 VBMI 취약점(`CVE-2026-114938`, 보안 공지 `GCP-2026-082`)에 노출된 Compute Engine, GKE, Cloud Run 워크로드를 식별하고, Cloud Armor Custom CEL 기반 가상 패치(Virtual Patching) 규칙과 실환경 4대 설정 함정을 1분 만에 교차 진단하는 도구다. (As of 2026-12-04)

---

## 1. 발생 증상 및 진단 대상 체크리스트

사내 운영 환경에서 아래 항목에 해당한다면 즉시 진단 대상이다:
- [ ] GKE, Compute Engine(`N2`, `C3`, `C4`, `N4`, `M3`, `M4` 등 AVX-512 VBMI 지원 시리즈) 또는 Cloud Run 1세대/커스텀 컨테이너에서 OpenJDK `17.0.6+`, `21.x`, `25.x`, `27.x`를 운영 중이다.
- [ ] Cloud Armor 기본 제공 WAF 규칙(`java-v422-stable` 등)만으로는 `CVE-2026-114938` 비정상 Base64 패딩(`L % 4 != 0` + `=`) 공격을 차단할 수 없어 L7 가상 패치가 필요하다.
- [ ] `base64Decode() == ''` 부분 디코딩 우회, `request.body`/`request.params` 정책 선연결 순서 오류, `.urlDecode()`의 `+` 공백 치환 오탐 여부를 자동 점검하고자 한다.

---

## 2. 빠른 시작 (Quickstart)

### 1) 모의 데이터 가상 실행 (Dry-Run)
```bash
python diagnose.py --dry-run
```

**터미널 진단 출력 미리보기:**
```text
========================================================================
Cloud Armor Java4Shell (CVE-2026-114938) 노출 및 WAF 진단 결과
========================================================================
- 대상 프로젝트: sample-project-id
- 점검 워크로드 수: 3개 | AVX-512 VBMI 미완화 추정: 2개
- 점검 Cloud Armor 정책 수: 1개
  * 정책 [prod-java-waf-policy] -> FAIL 2건, WARN 2건 (본문 검사: 8KB)
[완료] 상세 진단 및 처방 리포트가 저장되었다: report.md
```

### 2) 사내 환경 대화형 설정 (Config Wizard, 선택 사항)
```bash
python diagnose.py --config
```

### 3) 실제 사내 인프라 실시간 진단
```bash
python diagnose.py
```

세부 CLI 호출 옵션(`--policy`, `--backend-service`, `-r/--region` 등) 및 환경 변수 규격은 [기술 상세 설계서 (TDD)](docs/TDD.md)를 참고한다.

---

## 3. 필요 IAM 권한 및 조치 가이드

### 진단 실행 최소 IAM 권한

| 서비스 | 필요 역할 (Role) | 최소 IAM 권한 | 용도 |
| :--- | :--- | :--- | :--- |
| `Compute Engine` | `roles/compute.viewer` | `compute.instances.list`, `compute.backendServices.list`, `compute.securityPolicies.list` | VM, Backend Service, Cloud Armor 정책 조회 |
| `GKE` | `roles/container.viewer` | `container.clusters.list` | 노드풀 머신 시리즈 조회 |
| `Cloud Run` | `roles/run.viewer` | `run.services.list` | 서비스 및 환경 변수 조회 |
| `Cloud Logging` | `roles/logging.viewer` | `logging.entries.list` | Preview 매칭 로그 확인 |

### 주요 조치 및 관리 콘솔
- **배포 순서 준수**: 정책 생성 및 64KB 본문 검사 상한 설정 -> External ALB Backend Service 선연결 -> Custom CEL 규칙 `--preview` 선배포 및 Cloud Logging 확인 -> `--no-preview` Enforce 전환.
- **워크로드 근본 완화**: `JDK_JAVA_OPTIONS="-XX:+IgnoreUnrecognizedVMOptions -XX:UseAVX=2"` 적용 또는 패치된 OpenJDK로 업그레이드.
- **Cloud Armor 콘솔**: Security Policies 관리 ( https://console.cloud.google.com/net-security/securitypolicies/list )
- **리소스 생성 4대 필수 라벨**: 테스트용 정책 및 백엔드 리소스 생성 시 아래 라벨을 필수로 주입한다.
  ```bash
  --labels=managed-by=google-cloud-0-to-1,scenario=cloud-armor-java4shell-guard,env=sample,created-by=customer-engineer
  ```

---

## 4. 상세 설계 문서 (BRD / SDD / TDD)

- [비즈니스 요구 사항 명세서 (BRD)](docs/BRD.md): 비즈니스 배경, 성공 지표 및 요구 사항(`BR-01`~)
- [시스템 설계서 (SDD)](docs/SDD.md): 4계층 시스템 런타임 토폴로지, 종단간 시퀀스 다이어그램, 설계 원리 및 비기능 요구 사항(`NFR-01`~)
- [기술 상세 설계서 (TDD)](docs/TDD.md): 요구 사항 추적성 매핑, CLI 호출 옵션 상세, 환경 변수 폴백 및 기능 구현 명세(`FR-01`~)

---

## 5. 리소스 정리 (Teardown) 안내

OpenJDK 보안 패치 및 검증을 완료한 뒤 테스트용 Cloud Armor 정책을 수동으로 정리하려면 아래 명령어를 실행한다:

```bash
gcloud compute backend-services update <BACKEND_SERVICE_NAME> --no-security-policy --global
gcloud compute security-policies delete java4shell-waf-policy
```
