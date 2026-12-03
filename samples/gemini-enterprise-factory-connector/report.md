# Gemini Enterprise 실시간 커넥터 리졸버 리포트

- **대상 커넥터**: `OneDrive` (`onedrive`)
- **대상 프로젝트**: `sample-project-id` (`global`) / **GE App**: `sample-ge-app-id`
- **DataStore ID**: `ds-onedrive-20261203100941`
- **연동 상태**: `SIMULATED (--dry-run)`
- **표준 라벨**: `managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-connector,env=sample,created-by=customer-engineer`

## 1. 실시간 가이드 요약 및 인증 파라미터

- **인증 방식**: OAuth 2.0 / Entra ID Service Principal
- **ACL 정책**: Document-level ACL + Cloud Identity Mapping
- **수집 파라미터**: `{"tenant_id": "sample-tenant_id", "client_id": "sample-client_id", "client_secret": "<REDACTED_SECRET>", "site_or_drive_scope": "sample-site_or_drive_scope"}`

OneDrive Discovery Engine 공식 커넥터 실시간 가이드 (모의 시뮬레이션)
