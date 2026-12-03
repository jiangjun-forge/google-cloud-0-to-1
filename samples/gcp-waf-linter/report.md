<!--
Copyright 2026 Google LLC. All Rights Reserved.
SPDX-License-Identifier: Apache-2.0

NOTICE: This code/repository is owned by Google LLC and provided under the Apache-2.0 License.
It is strictly provided as an EXAMPLE/REFERENCE ONLY and is NOT INTENDED FOR PRODUCTION USE.
-->

> [!IMPORTANT]
> **구글 (Google LLC) 참조용 샘플 고지 사항**:
> 본 리포트는 Google LLC 참조용 샘플 린터의 출력 결과다.

# Google Cloud Well-Architected Framework(WAF) 명세 린터 리포트

- **평가 일시**: 2026-12-03 09:02:14 UTC
- **실행 모드**: `DRY-RUN (모의 명세 시뮬레이션)`
- **워크로드 프로파일**: `agent`
- **참고 프로젝트**: `sample-project-id`
- **평가 대상**: 내장 모의 명세 표본 (sample-corp)
- **종합 점수**: **94 / 100점** (`PASS` 23건, `WARN` 1건, `FAIL` 1건) -> **HOLD (보완 후 재평가 권장)**

---

## 1. Google Cloud WAF 5대 기둥별 요약

| WAF 기둥 | 점수 | PASS | WARN | FAIL |
| :--- | :---: | :---: | :---: | :---: |
| Operational Excellence | 32/36 | 8 | 0 | 1 |
| Security, Privacy & Compliance | 28/28 | 7 | 0 | 0 |
| Reliability | 16/16 | 4 | 0 | 0 |
| Cost Optimization | 8/8 | 2 | 0 | 0 |
| Performance Optimization | 10/12 | 2 | 1 | 0 |

---

## 2. 25개 항목 루브릭 채점 결과

| WAF 기둥 | ID | 점검 항목 | 상태 | 배점 | 평가 상세 |
| :--- | :---: | :--- | :---: | :---: | :--- |
| Operational Excellence | `R-01` | 요구 사항 ID 교차 참조 완전성 | `PASS` | 4/4 | 전체 4개 요구 사항 ID가 유령 ID 없이 교차 참조됨 |
| Security, Privacy & Compliance | `R-02` | 읽기 전용 Agent와 실행 평면 분리 | `PASS` | 4/4 | 읽기 전용 에이전트 권한과 상태 변경 실행 평면 분리 확인 |
| Security, Privacy & Compliance | `R-03` | 고위험 작업 HITL 승인 게이트 | `PASS` | 4/4 | HITL / Maker-Checker 승인 게이트 명시됨 |
| Operational Excellence | `R-04` | SLA/비용 수치 근거 및 (Proposed) 태깅 | `PASS` | 4/4 | 정량 수치 3건 모두 출처 ID 또는 (Proposed) 태깅 완료 |
| Performance Optimization | `R-05` | 컴퓨트 런타임 및 토폴로지 명시 | `PASS` | 4/4 | Google Cloud 런타임 및 토폴로지 정의됨 |
| Performance Optimization | `R-06` | 도구 계약(Schema) 및 상태/메모리 경계 | `WARN` | 2/4 | 도구 입출력 스키마, 오류 규약 또는 세션/메모리 TTL 경계 설계가 부족하다. |
| Operational Excellence | `R-07` | 아키텍처 시각화(Mermaid 다이어그램) | `PASS` | 4/4 | Mermaid 아키텍처 또는 시퀀스 다이어그램 포함됨 |
| Security, Privacy & Compliance | `R-08` | 양방향(Ingress+Egress) PII 마스킹 | `PASS` | 4/4 | 입출력 양방향 PII 비식별화 통제 확인 |
| Security, Privacy & Compliance | `R-09` | 적대적 입력 및 프롬프트 인젝션 방어 | `PASS` | 4/4 | Model Armor 또는 범위 외 입력 차단 게이트 명시됨 |
| Security, Privacy & Compliance | `R-10` | 암호화(CMEK), 시크릿 및 네트워크 경계 | `PASS` | 4/4 | CMEK, Secret Manager 또는 VPC-SC 경계 통제 확인 |
| Security, Privacy & Compliance | `R-11` | 설계서 내 PII 및 시크릿 미노출 | `PASS` | 4/4 | 민감 시크릿 및 로컬 홈 경로 노출 없음 |
| Reliability | `R-12` | 다중 영역 가용성 및 RTO/RPO 기준 | `PASS` | 4/4 | 다중 리전/존 및 RTO/RPO 복구 기준 명시 |
| Reliability | `R-13` | 상태 변경 멱등성(Idempotency) 보장 | `PASS` | 4/4 | 재시도 및 중복 실행 방어용 멱등성 잠금 명시됨 |
| Reliability | `R-14` | 타임아웃, 백오프 및 예외 폴백 경로 | `PASS` | 4/4 | 타임아웃, 백오프 또는 예외 폴백 경로 정의됨 |
| Operational Excellence | `R-15` | OpenTelemetry 관측성 및 Eval CI/CD 게이트 | `PASS` | 4/4 | 트레이싱/구조화 로깅 및 평가 회귀 게이트 포함 |
| Security, Privacy & Compliance | `R-16` | 불변 감사 로그 보존 (WORM / Bucket Lock) | `PASS` | 4/4 | WORM 감사 로그 보존 정책 포함 |
| Cost Optimization | `R-17` | FinOps 4대 표준 리소스 라벨링 | `PASS` | 4/4 | 4대 표준 리소스 라벨(managed-by, scenario, env, created-by) 명시됨 |
| Performance Optimization | `R-18` | 종단간 지연(p95/TTFT) 및 스트리밍 목표 | `PASS` | 4/4 | 종단간 p95 또는 TTFT 레이턴시 목표 명시됨 |
| Cost Optimization | `R-19` | 토큰/스캔 비용 상한 및 캐싱 전략 | `PASS` | 4/4 | 토큰 상한, 캐시 TTL 또는 스캔 절감 전략 명시됨 |
| Operational Excellence | `R-20` | 모순 해소, ADR 및 트레이드오프 근거화 | `PASS` | 4/4 | 아키텍처 트레이드오프(ADR) 또는 모순 해소 기록 포함 |
| Operational Excellence | `R-21` | 단계적 출시 범위 분리 (MVP vs Scale) | `PASS` | 4/4 | MVP(Phase 1)와 확장 단계(Phase 2) 범위가 명시 분리됨 |
| Reliability | `R-22` | 명세 내부 논리 모순 교차 검출 | `PASS` | 4/4 | Read-Only 경계, PII 로깅, SLA-타임아웃, MRL 및 VPC-SC 간 내부 모순 없음 |
| Operational Excellence | `R-23` | 가독성, 헤딩 계층 및 링크 무결성 | `PASS` | 4/4 | 문장 호흡이 간결하고 헤딩 계층(H1->H2->H3) 및 상대 링크가 일관됨 |
| Operational Excellence | `R-24` | 명확성: 검증 불가 모호어(Weasel Words) 배제 | `PASS` | 4/4 | 검증 불가능한 모호한 형용, 부사 미사용 |
| Operational Excellence | `R-25` | Google Cloud 정규 명칭 및 최신 스택 준수 | `FAIL` | 0/4 | 구형 제품 명칭: Vertex AI Agent Builder (sample-SDD.md:21); 퇴역/구형 스택: Gemini 1.0/1.5 (sample-SDD.md:21), google-generativeai SDK (sample-SDD.md:21), Container Registry (gcr.io) (sample-SDD.md:21) |

---

## 3. 우선 보완 처방 (Action Items)

- **`[FAIL] R-25 (Google Cloud 정규 명칭 및 최신 스택 준수)`**: 구형 제품 명칭: Vertex AI Agent Builder (sample-SDD.md:21); 퇴역/구형 스택: Gemini 1.0/1.5 (sample-SDD.md:21), google-generativeai SDK (sample-SDD.md:21), Container Registry (gcr.io) (sample-SDD.md:21)
- **`[WARN] R-06 (도구 계약(Schema) 및 상태/메모리 경계)`**: 도구 입출력 스키마, 오류 규약 또는 세션/메모리 TTL 경계 설계가 부족하다.

---

## 4. Google Cloud 최신화 및 버전 고정 스택 인벤토리

### 4.1 확정 퇴역 및 구형 스택 (Tier-1 정적 검출)

| 구분 | 검출 항목 | 위치 | 권장 업그레이드 |
| :--- | :--- | :--- | :--- |
| Retired Model | `Gemini 1.0/1.5` | `sample-SDD.md:21` | 최신 GA Gemini 모델(Gemini Flash / Gemini Pro)로 업그레이드한다. |
| Retired SDK | `google-generativeai SDK` | `sample-SDD.md:21` | 통합 google-genai SDK(from google import genai)로 마이그레이션한다. |
| Retired Service | `Container Registry (gcr.io)` | `sample-SDD.md:21` | Artifact Registry(*-docker.pkg.dev)로 컨테이너 이미지를 이전한다. |

### 4.2 Extracted Versioned Stack Inventory (Tier-2 실시간 최신성 검증 대상)

문서 내 버전이 고정된 모델, SDK, 서비스 세대 목록이다. 최신 Google Cloud 공식 문서 및 릴리즈 노트로 유효성을 검증한다:

| 구분 | 버전 고정 참조 | 위치 |
| :--- | :--- | :--- |
| Pinned Model | `gemini-1.5-flash` | `sample-SDD.md:21` |
| Pinned SDK | `google-generativeai` | `sample-SDD.md:21` |

---

## 5. Tier-2 의미 검증용 근거 줄 (Evidence Sample)

휴리스틱 `PASS` 항목이 단순 언급이 아닌 실제 설계 약정인지 아래 `file:line` 근거를 검토한다:

- **`R-02` (읽기 전용 Agent와 실행 평면 분리)**: `sample-SDD.md:4: Contradiction C1 (Read-Only vs Auto-Refund) resolved via Split Control Plane.`
- **`R-03` (고위험 작업 HITL 승인 게이트)**: `sample-SDD.md:16: - Agent Engine uses Read-Only identity (IAM Deny on DML); Execution Service enforces Id...`
- **`R-05` (컴퓨트 런타임 및 토폴로지 명시)**: `sample-SDD.md:8: - Token cost under $0.12 per turn with 80% BigQuery scan reduction (Proposed).`
- **`R-08` (양방향(Ingress+Egress) PII 마스킹)**: `sample-SDD.md:17: - Bidirectional PII masking via Sensitive Data Protection and Model Armor (HTTP 403 blo...`
- **`R-09` (적대적 입력 및 프롬프트 인젝션 방어)**: `sample-SDD.md:17: - Bidirectional PII masking via Sensitive Data Protection and Model Armor (HTTP 403 blo...`
- **`R-10` (암호화(CMEK), 시크릿 및 네트워크 경계)**: `sample-SDD.md:18: - Security: CMEK (Cloud KMS), Secret Manager, VPC-SC perimeter, 5-year WORM Bucket Lock.`
- **`R-12` (다중 영역 가용성 및 RTO/RPO 기준)**: `sample-SDD.md:19: - Reliability: Multi-region failover with RTO < 60s (Proposed), RPO = 0 (Proposed), exp...`
- **`R-13` (상태 변경 멱등성(Idempotency) 보장)**: `sample-SDD.md:16: - Agent Engine uses Read-Only identity (IAM Deny on DML); Execution Service enforces Id...`
- **`R-14` (타임아웃, 백오프 및 예외 폴백 경로)**: `sample-SDD.md:19: - Reliability: Multi-region failover with RTO < 60s (Proposed), RPO = 0 (Proposed), exp...`
- **`R-15` (OpenTelemetry 관측성 및 Eval CI/CD 게이트)**: `sample-SDD.md:20: - Observability: Cloud Trace OpenTelemetry, structured JSON logging, CI/CD eval drift g...`
- **`R-16` (불변 감사 로그 보존 (WORM / Bucket Lock))**: `sample-SDD.md:18: - Security: CMEK (Cloud KMS), Secret Manager, VPC-SC perimeter, 5-year WORM Bucket Lock.`
- **`R-17` (FinOps 4대 표준 리소스 라벨링)**: `sample-SDD.md:20: - Observability: Cloud Trace OpenTelemetry, structured JSON logging, CI/CD eval drift g...`
- **`R-18` (종단간 지연(p95/TTFT) 및 스트리밍 목표)**: `sample-SDD.md:7: - End-to-end p95 latency <= 2.5s (Proposed).`
- **`R-19` (토큰/스캔 비용 상한 및 캐싱 전략)**: `sample-SDD.md:8: - Token cost under $0.12 per turn with 80% BigQuery scan reduction (Proposed).`
- **`R-20` (모순 해소, ADR 및 트레이드오프 근거화)**: `sample-SDD.md:4: Contradiction C1 (Read-Only vs Auto-Refund) resolved via Split Control Plane.`
- **`R-21` (단계적 출시 범위 분리 (MVP vs Scale))**: `sample-SDD.md:9: - Phase 1 MVP internal launch; Phase 2 external scale.`

---

## 6. 사내 거버넌스 4대 필수 표준 라벨링 및 참고 문서

- **표준 라벨 규약**: `--labels=managed-by=google-cloud-0-to-1,scenario=gcp-waf-linter,env=sample,created-by=customer-engineer`
- Google Cloud Architecture Framework ( https://cloud.google.com/architecture/framework )
- Google Cloud Security Best Practices ( https://cloud.google.com/security/best-practices )
