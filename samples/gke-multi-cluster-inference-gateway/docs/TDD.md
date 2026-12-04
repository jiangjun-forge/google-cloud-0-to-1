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

# 기술 상세 설계서 (TDD): Multi-Cluster GKE Inference Gateway 라우팅 진단기 (`gke-multi-cluster-inference-gateway`)

본 문서는 `gke-multi-cluster-inference-gateway`의 요구 사항 추적성, CLI 호출 옵션 상세, 환경 변수 폴백 규격 및 기능 구현 명세를 정의한다. 비즈니스 요구 사항은 [BRD](BRD.md), 시스템 아키텍처와 비기능 규약은 [SDD](SDD.md)를 참조한다.

---

## 1. 요구 사항 추적성 매핑 (Traceability Matrix)

| BRD (`BR-*`) | SDD (`NFR-*`) | TDD (`FR-*`) | 구현 파일 및 모듈 |
| :--- | :--- | :--- | :--- |
| **BR-01** (멀티 클러스터 라우팅 토폴로지 자동 진단) | **NFR-01** (최소 IAM 권한 준수) | **FR-01** (글로벌 L7 로드 밸런서 및 URL Map 라우팅 감사) | `diagnose.py` (`audit_alb_and_url_maps`) |
| **BR-02** (GPU 인퍼런스 가중치 및 부하 분산 점검) | **NFR-01** (최소 IAM 권한 준수) | **FR-02**, **FR-03** (백엔드 서비스, KV-Cache, 서킷 브레이커 감사) | `diagnose.py` (`audit_backend_services`) |
| **BR-03** (지연 시간 단축 및 라이선스 비용 소명) | **NFR-02** (가상 실행 모드) | **FR-04**, **FR-05** (Hybrid/Internet NEG 검증 및 리포트 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-04** (CISO 및 아키텍트용 완제품 리포트 생성) | **NFR-04** (리포트 절대 경로 저장 보장) | **FR-05** (원클릭 완제품 리포트 및 복구 처방 생성) | `diagnose.py` (`generate_markdown_report`), `report.md` |
| **BR-05** (공식 3대 제약 준수 및 우회 처방) | **NFR-03** (크로스 플랫폼 단일 실행) | **FR-06** (공식 3대 제약 조건 감사) | `diagnose.py` (`audit_official_constraints`) |
| **BR-06** (사내 거버넌스 4대 필수 라벨링 준수) | **NFR-03** (보안 규약 준수) | **FR-07** (사내 거버넌스 4대 필수 라벨링 적용) | `README.md`, `diagnose.py` |

---

## 2. CLI 호출 옵션 상세 명세 (CLI Reference)

실행 진입점: `python diagnose.py [OPTIONS]`

| 옵션 (Flags) | 타입 | 기본값 | 설명 |
| :--- | :--- | :--- | :--- |
| `--dry-run` | `bool` (flag) | `False` | 실제 GCP 호출 없이 17개 분산 클러스터 모의 데이터로 완제품 리포트를 즉시 생성한다 |
| `--config` | `bool` (flag) | `False` | 사내 환경 대화형 설정 마법사 실행 및 `.env` 자동 저장 |
| `-p`, `--project` | `str` | `""` (`PROJECT_ID`) | 진단 대상 GCP 프로젝트 ID (미지정 시 `gcloud` 활성 프로젝트 자동 감지) |
| `--inference-path` | `str` | `/v1/chat/completions` (`INFERENCE_PATH`) | 진단 대상 인퍼런스 엔드포인트 경로 |
| `--json` | `bool` (flag) | `False` | 진단 결과를 JSON 포맷으로 표준 출력한다 |
| `-m`, `--url-map` | `str` | `""` (`URL_MAP_NAME`) | 진단 대상 Global ALB URL Map 이름 (미지정 시 자동 탐지) |

### 실전 호출 예시

```bash
# 1. 가상 시뮬레이션 실행 (17개 분산 클러스터 모의 데이터 기반 8대 항목 감사)
python diagnose.py --dry-run

# 2. 특정 프로젝트와 Global ALB URL Map 지정 진단
python diagnose.py --project sample-project-id --url-map ai-inference-gw

# 3. 커스텀 인퍼런스 경로 지정 및 JSON 형식 출력 (CI/CD 연동)
python diagnose.py -p sample-project-id -m ai-inference-gw --inference-path /v1/responses --json

# 4. 대화형 환경 설정 저장 후 기본 실행
python diagnose.py --config && python diagnose.py
```

---

## 3. 환경 변수 및 계층형 폴백 규격 (Environment Variables & Fallback)

| 환경 변수 키 | 용도 | 폴백 및 기본값 |
| :--- | :--- | :--- |
| `PROJECT_ID` | 진단 대상 GCP 프로젝트 ID | 미지정 시 `gcloud config get-value project` 자동 감지 |
| `URL_MAP_NAME` | 진단 대상 Global External ALB URL Map 이름 | 미지정 시 프로젝트 내 URL Map 자동 탐지 |
| `INFERENCE_PATH` | L7 경로 매칭 감사 대상 추론 엔드포인트 경로 | `/v1/chat/completions` |

### 5단계 계층형 탐색 우선순위 (Cascade Fallback)
`CLI 인자 > .env / 환경 변수 > gcloud config 활성 설정 > 실시간 자동 탐지 > 기본값`

---

## 4. 기능적 기술 요구 사항 및 구현 명세 (FR-01~)

### FR-01: 글로벌 L7 로드 밸런서 및 URL Map 라우팅 규칙 감사
- `gcloud compute url-maps list` 및 `describe`를 통해 분산 GPU 클러스터 대상 라우팅 정책(RouteRules / PathMatchers)을 감사한다.
- 가중치 기반 라우팅(Weight-based Split) 설정 여부 및 가중치 합계(100% 일치성)를 검증한다.

### FR-02: 백엔드 서비스 및 로드 밸런싱 알고리즘 검사
- 각 GPU 백엔드 서비스의 `localityLbPolicy`가 `LEAST_REQUEST`(최소 활성 요청 기반 동적 분배)로 구성되었는지 점검한다.
- 긴 컨텍스트 및 에이전트 워크로드의 VRAM 고갈을 방지하기 위해 GKE Inference Gateway의 실시간 KV-cache 사용률 신호(임계치 40% 도달 시 건강한 타 리전 클러스터로 자동 오버플로) 연동 여부를 점검한다.
- 긴 스트리밍 LLM 추론 연결을 지원하기 위한 백엔드 타임아웃(`timeoutSec >= 600`) 설정 여부를 확인한다.

### FR-03: 서킷 브레이커 및 이상치 탐지(Outlier Detection) 감사
- 특정 GPU 클러스터의 연속 에러(5xx) 또는 지연 발생 시 트래픽을 즉시 안전한 타 클러스터로 넘기는 서킷 브레이커 및 이상치 탐지 정책 구성 여부를 점검한다.

### FR-04: 하이브리드 및 인터넷 NEG(Network Endpoint Group) 구성 무결성 검증
- 타 클라우드(EKS, 온프레미스 GPU 팜 등) 엔드포인트를 GKE Fleet 라이선스 비용 없이 Anycast VIP로 직결 수용하기 위한 Hybrid 및 Internet NEG 상태를 점검한다.

### FR-05: 원클릭 완제품 리포트(`report.md`) 및 복구 처방 생성
- 아키텍처 전환 전후 지연 시간(TTFT) 및 라이선스 비용 비교 조견표를 포함한 표준 마크다운 리포트(`report.md`)와 실행 가능한 `gcloud` 최적화 명령어를 자동 생성한다.

### FR-06: 공식 3대 제약 조건 감사 (Same VPC, 50 NEG Limit, Model Armor)
- 동일 VPC 요건(`CHK-06`), 백엔드 서비스당 최대 50개 NEG 제한(`CHK-07`), Model Armor 미지원 구간에 대한 Cloud Armor WAF 보완책(`CHK-08`)을 정밀 감사한다.

### FR-07: 사내 거버넌스 4대 필수 라벨링 적용
- GKE 클러스터 및 Global ALB 백엔드 서비스 생성 시 `managed-by=google-cloud-0-to-1`, `scenario=gke-multi-cluster-inference-gateway`, `env=sample`, `created-by=customer-engineer` 라벨을 필수로 주입한다.

---

## 5. 산출물 및 검증 기준 (Outputs & Verification)

- **표준 산출물 (`report.md`)**: 스크립트 디렉터리 절대 경로에 `report.md`를 자동 생성하며, 8대 항목(`CHK-01`~`CHK-08`) 판정 표, As-Is 대비 To-Be 아키텍처 비교표 및 `gcloud` 최적화 명령어를 포함한다.
- **스모크 검증**: `python diagnose.py --help`로 전체 옵션을 확인하고, `python diagnose.py --dry-run` 및 `python diagnose.py --dry-run --json`이 외부 API 호출 없이 정상 종료(`0`)되는지 검증한다.
