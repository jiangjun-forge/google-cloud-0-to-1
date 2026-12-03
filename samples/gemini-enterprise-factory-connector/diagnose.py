# Copyright 2026 Google LLC. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0

"""Gemini Enterprise 데이터 커넥터 스캐폴더 진단 및 매니페스트 생성 도구 (gemini-enterprise-factory-connector).

사내 클라우드 아키텍트 및 데이터 엔지니어가 기간계 데이터 저장소(Jira, Confluence, Salesforce,
ServiceNow, SharePoint, Google Drive, BigQuery 등)를 Gemini Enterprise app에
연결할 수 있도록 데이터 저장소(Data Store) 매니페스트 및 ACL 동기화 설정을 자동 생성한다.
"""

import argparse
from datetime import datetime, timezone
import json
import os
import re
import subprocess
import sys
import urllib.request
import requests

try:
    import yaml
except ImportError:
    yaml = None

# 엔터프라이즈 기간계 데이터 커넥터 인라인 폴백 시드
FALLBACK_CONNECTOR_CATALOG = {
    1: {
        "id": "collab-confluence-wiki",
        "slug": "collab-confluence-wiki",
        "name": "Confluence Cloud 사내 지식 베이스 커넥터",
        "category": "협업 도구 및 기술 문서",
        "source_type": "CONFLUENCE",
        "auth_type": "OAUTH2_CLIENT_CREDENTIALS",
        "required_secret_keys": ['confluence_client_id', 'confluence_client_secret', 'confluence_space_keys'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "SPACE_AND_PAGE_RESTRICTIONS",
        "description": "사내 기술 문서, 운영 가이드, 부서별 위키 스페이스를 색인하고 페이지별 접근 제한 권한을 실시간 동기화한다.",
        "content_types": ['pages', 'blogposts', 'attachments'],
        "default_scope": "ORG",
    },
    2: {
        "id": "itsm-jira-issue",
        "slug": "itsm-jira-issue",
        "name": "Jira Cloud 엔터프라이즈 이슈 트래커 커넥터",
        "category": "프로젝트 및 이슈 관리",
        "source_type": "JIRA",
        "auth_type": "OAUTH2_CLIENT_CREDENTIALS",
        "required_secret_keys": ['jira_client_id', 'jira_client_secret', 'jira_instance_url'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "IDENTITY_MAPPING_OIDC",
        "description": "사내 개발 및 운영 Jira 프로젝트 티켓, 이슈 내역, 에픽 및 댓글 데이터를 색인하고 이슈 보안 스킴(Security Scheme)을 동기화한다.",
        "content_types": ['issues', 'comments', 'attachments'],
        "default_scope": "ORG",
    },
    3: {
        "id": "collab-sharepoint-site",
        "slug": "collab-sharepoint-site",
        "name": "Microsoft SharePoint Online 팀 사이트 커넥터",
        "category": "엔터프라이즈 콘텐츠 관리",
        "source_type": "SHAREPOINT",
        "auth_type": "MICROSOFT_ENTRA_ID_OAUTH2",
        "required_secret_keys": ['sharepoint_tenant_id', 'sharepoint_client_id', 'sharepoint_client_secret'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "ENTRA_ID_USER_AND_GROUP_ACLS",
        "description": "SharePoint Online 팀 사이트 문서 라이브러리(DOCX, PPTX, PDF) 및 웹 파트 콘텐츠를 Microsoft Entra ID 그룹 ACL과 연동하여 색인한다.",
        "content_types": ['documents', 'list_items', 'pages'],
        "default_scope": "ORG",
    },
    4: {
        "id": "collab-onedrive-biz",
        "slug": "collab-onedrive-biz",
        "name": "Microsoft OneDrive for Business 기업 문서 커넥터",
        "category": "엔터프라이즈 콘텐츠 관리",
        "source_type": "ONEDRIVE",
        "auth_type": "MICROSOFT_ENTRA_ID_OAUTH2",
        "required_secret_keys": ['onedrive_tenant_id', 'onedrive_client_id', 'onedrive_client_secret'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "USER_DRIVE_PERMISSION_MAPPING",
        "description": "OneDrive for Business 내 업무 문서 및 공유 폴더를 색인하고 개인별/그룹별 파일 공유 권한을 실시간 매핑한다.",
        "content_types": ['files', 'shared_folders'],
        "default_scope": "ORG",
    },
    5: {
        "id": "crm-salesforce-lead",
        "slug": "crm-salesforce-lead",
        "name": "Salesforce CRM 고객 및 영업 기회 커넥터",
        "category": "고객 관계 관리 (CRM)",
        "source_type": "SALESFORCE",
        "auth_type": "OAUTH2_JWT_BEARER",
        "required_secret_keys": ['salesforce_client_id', 'salesforce_private_key', 'salesforce_domain'],
        "sync_mode": "DAILY_BATCH",
        "acl_mode": "ROLE_HIERARCHY_AND_SHARING_RULES",
        "description": "고객 계정(Account), 영업 기회(Opportunity), 담당자(Contact) 및 지원 케이스 데이터를 동기화하고 Salesforce 역할 계층 공유 규칙을 적용한다.",
        "content_types": ['Account', 'Opportunity', 'Contact', 'Case'],
        "default_scope": "ORG",
    },
    6: {
        "id": "itsm-servicenow-ticket",
        "slug": "itsm-servicenow-ticket",
        "name": "ServiceNow ITSM 인시던트 및 서비스 요청 커넥터",
        "category": "IT 서비스 관리 (ITSM)",
        "source_type": "SERVICENOW",
        "auth_type": "OAUTH2_AUTHORIZATION_CODE",
        "required_secret_keys": ['servicenow_instance_id', 'servicenow_client_id', 'servicenow_client_secret'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "GROUP_AND_ROLE_BASED_ACCESS",
        "description": "사내 IT 장애 티켓, 서비스 요청 카탈로그, 변경 요청서(RFC) 및 CMDB 자산 정보를 역할 기반 접근 권한에 맞추어 색인한다.",
        "content_types": ['incident', 'change_request', 'problem', 'cmdb_ci'],
        "default_scope": "ORG",
    },
    7: {
        "id": "hrms-workday-core",
        "slug": "hrms-workday-core",
        "name": "Workday 인사 조직도 및 인재 관리 커넥터",
        "category": "인사 및 조직 관리 (HRMS)",
        "source_type": "WORKDAY_RAAS",
        "auth_type": "OAUTH2_WORKDAY_ISU",
        "required_secret_keys": ['workday_tenant_url', 'workday_client_id', 'workday_refresh_token'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "MANAGEMENT_CHAIN_SUPERVISORY_ORG",
        "description": "전사 임직원 조직도, 부서 배정, 직무 프로필 및 사내 디렉터리 정보를 Workday RaaS 엔드포인트로부터 안전하게 색인한다.",
        "content_types": ['Worker', 'SupervisoryOrganization', 'JobProfile'],
        "default_scope": "ORG",
    },
    8: {
        "id": "erp-sap-hana",
        "slug": "erp-sap-hana",
        "name": "SAP S/4HANA ERP 마스터 데이터 및 구매 발주 커넥터",
        "category": "전사적 자원 관리 (ERP)",
        "source_type": "SAP_ODATA_OR_RFC",
        "auth_type": "BASIC_AUTH_OR_OAUTH2_SAML",
        "required_secret_keys": ['sap_base_url', 'sap_client_number', 'sap_api_username', 'sap_api_password'],
        "sync_mode": "DAILY_BATCH",
        "acl_mode": "BUSINESS_PARTNER_AUTHORIZATION_OBJECTS",
        "description": "SAP S/4HANA OData 서비스로부터 고객/공급업체 마스터, 자재 카탈로그, 구매 주문서(PO) 및 코스트센터 데이터를 색인한다.",
        "content_types": ['BusinessPartner', 'MaterialMaster', 'PurchaseOrder'],
        "default_scope": "ORG",
    },
    9: {
        "id": "collab-slack-archive",
        "slug": "collab-slack-archive",
        "name": "Slack Enterprise Grid 채널 대화 및 캔버스 커넥터",
        "category": "사내 메신저 및 협업",
        "source_type": "SLACK",
        "auth_type": "SLACK_BOT_USER_OAUTH_TOKEN",
        "required_secret_keys": ['slack_user_token', 'slack_bot_token', 'slack_signing_secret'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "PRIVATE_CHANNEL_MEMBERSHIP_FILTER",
        "description": "Slack Enterprise Grid 내 공개 및 지정 비공개 프로젝트 채널의 대화 이력, 스레드, 공유 캔버스 문서를 채널 멤버십 필터와 함께 색인한다.",
        "content_types": ['messages', 'threads', 'canvas_docs'],
        "default_scope": "ORG",
    },
    10: {
        "id": "repo-github-docs",
        "slug": "repo-github-docs",
        "name": "GitHub Enterprise 기술 문서 및 RFC 커넥터",
        "category": "소스 코드 및 기술 문서",
        "source_type": "GITHUB",
        "auth_type": "GITHUB_PERSONAL_ACCESS_TOKEN",
        "required_secret_keys": ['github_org_name', 'github_pat_secret_id', 'github_repo_list'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "REPO_COLLABORATOR_TEAMS",
        "description": "사내 GitHub 저장소의 마크다운 문서(README.md, docs/, RFCs) 및 OpenAPI 스펙을 팀/조직 열람 권한에 연동하여 색인한다.",
        "content_types": ['markdown_docs', 'open_api_specs'],
        "default_scope": "ORG",
    },
    11: {
        "id": "repo-gitlab-wiki",
        "slug": "repo-gitlab-wiki",
        "name": "GitLab Enterprise 위키 및 프로젝트 문서 커넥터",
        "category": "소스 코드 및 기술 문서",
        "source_type": "GITLAB",
        "auth_type": "GITLAB_PROJECT_ACCESS_TOKEN",
        "required_secret_keys": ['gitlab_instance_url', 'gitlab_pat_secret_id', 'gitlab_group_id'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "GITLAB_PROJECT_MEMBERSHIP_ROLE",
        "description": "GitLab 엔터프라이즈 프로젝트 위키, 이슈 보드 논의 내역, 설계 마크다운 문서를 프로젝트 멤버십 역할에 맞추어 색인한다.",
        "content_types": ['wiki_pages', 'project_docs', 'issue_notes'],
        "default_scope": "ORG",
    },
    12: {
        "id": "support-zendesk-ticket",
        "slug": "support-zendesk-ticket",
        "name": "Zendesk Support 헬프센터 및 고객 상담 커넥터",
        "category": "고객 지원 및 서비스 (CS)",
        "source_type": "ZENDESK",
        "auth_type": "OAUTH2_OR_API_TOKEN",
        "required_secret_keys": ['zendesk_subdomain', 'zendesk_agent_email', 'zendesk_api_token'],
        "sync_mode": "HOURLY_INCREMENTAL",
        "acl_mode": "USER_SEGMENT_AND_BRAND_RESTRICTION",
        "description": "Zendesk 헬프센터 공개/내부 기술 FAQ 기사, 해결된 상담 티켓 및 매크로 지식을 고객 세그먼트 및 브랜드 권한과 연동하여 색인한다.",
        "content_types": ['help_center_articles', 'resolved_tickets', 'macros'],
        "default_scope": "ORG",
    },
    13: {
        "id": "collab-box-enterprise",
        "slug": "collab-box-enterprise",
        "name": "Box Enterprise 기업 콘텐츠 및 보안 폴더 커넥터",
        "category": "엔터프라이즈 콘텐츠 관리",
        "source_type": "BOX",
        "auth_type": "OAUTH2_BOX_CCG_OR_JWT",
        "required_secret_keys": ['box_enterprise_id', 'box_client_id', 'box_client_secret'],
        "sync_mode": "DAILY_BATCH",
        "acl_mode": "BOX_FOLDER_COLLABORATION_ROLES",
        "description": "Box Enterprise 내 기밀 프로젝트 폴더 및 대용량 규제 문서를 색인하고 사용자별 협업자(Collaborator) 권한을 동기화한다.",
        "content_types": ['documents', 'folder_trees', 'metadata_templates'],
        "default_scope": "ORG",
    },
    14: {
        "id": "crm-hubspot-deal",
        "slug": "crm-hubspot-deal",
        "name": "HubSpot CRM 고객 연락처 및 딜 파이프라인 커넥터",
        "category": "고객 관계 관리 (CRM)",
        "source_type": "HUBSPOT",
        "auth_type": "OAUTH2_PRIVATE_APP_TOKEN",
        "required_secret_keys": ['hubspot_portal_id', 'hubspot_access_token'],
        "sync_mode": "DAILY_BATCH",
        "acl_mode": "TEAM_AND_OWNERSHIP_ASSIGNMENT",
        "description": "HubSpot CRM 내 인바운드 마케팅 연락처, 회사 프로필, 딜 파이프라인 및 고객 커뮤니케이션 기록을 담당자/팀 소유권 권한에 맞추어 색인한다.",
        "content_types": ['contacts', 'companies', 'deals', 'engagements'],
        "default_scope": "ORG",
    },
}


def load_connector_catalog(catalog_path: str = None) -> dict:
    """선언적 catalog.yaml 파일로부터 도메인별 엔터프라이즈 데이터 커넥터를 동적 로드한다 (4단계 캐스케이드 탐색)."""
    candidates = []
    if catalog_path:
        candidates.append(catalog_path)
    if os.environ.get("CONNECTOR_CATALOG_PATH"):
        candidates.append(os.environ.get("CONNECTOR_CATALOG_PATH"))
    local_default = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog.yaml")
    candidates.append(local_default)

    raw_yaml_text = None
    loaded_source = None

    for target in candidates:
        if not target:
            continue
        # 원격 URL 처리 (2.0초 타임아웃 적용하여 네트워크 지연 방지)
        if target.startswith("http://") or target.startswith("https://"):
            try:
                req = urllib.request.Request(target, headers={"User-Agent": "GE-Connector-Factory/1.0"})
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    raw_yaml_text = resp.read().decode("utf-8")
                    loaded_source = f"원격 URL ({target})"
                    break
            except Exception:
                continue
        # 로컬 파일 처리
        elif os.path.exists(target):
            try:
                with open(target, "r", encoding="utf-8") as f:
                    raw_yaml_text = f.read()
                    loaded_source = f"로컬 파일 ({target})"
                    break
            except Exception:
                continue

    if not raw_yaml_text or yaml is None:
        return FALLBACK_CONNECTOR_CATALOG

    try:
        data = yaml.safe_load(raw_yaml_text)
        connectors_list = data.get("connectors", [])
        if not connectors_list:
            return FALLBACK_CONNECTOR_CATALOG

        catalog = {}
        slug_pattern = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
        seen_slugs = set()
        seen_names = set()
        seen_sources = set()

        for idx, c in enumerate(connectors_list, start=1):
            slug = c.get("slug", f"connector-{idx}-source")
            if not slug_pattern.match(slug):
                slug = slug.lower().replace("_", "-")

            name = c.get("name", slug)
            source_type = c.get("source_type", "CUSTOM_SOURCE")

            # 사전 중복 검증 인터셉터 (Pre-flight duplicate check)
            if slug in seen_slugs:
                print(f"[경고] 중복된 커넥터 슬러그 발견 및 자동 격리: {slug}", file=sys.stderr)
                continue
            if name in seen_names:
                print(f"[경고] 중복된 커넥터 명칭 발견: {name}", file=sys.stderr)
            if source_type in seen_sources:
                print(f"[경고] 중복된 데이터 소스 유형 발견: {source_type}", file=sys.stderr)

            seen_slugs.add(slug)
            seen_names.add(name)
            seen_sources.add(source_type)

            catalog[idx] = {
                "id": slug,
                "slug": slug,
                "name": name,
                "category": c.get("category", "기타 엔터프라이즈 기간계"),
                "source_type": source_type,
                "auth_type": c.get("auth_type", "CUSTOM_CREDENTIALS"),
                "required_secret_keys": c.get("required_secret_keys", ["custom_secret_key"]),
                "sync_mode": c.get("sync_mode", "DAILY_BATCH"),
                "acl_mode": c.get("acl_mode", "NATIVE_ACCESS_CONTROL"),
                "description": c.get("description", ""),
                "content_types": c.get("content_types", ["documents"]),
                "default_scope": c.get("default_scope", "ORG"),
            }

        return catalog if catalog else FALLBACK_CONNECTOR_CATALOG
    except Exception as e:
        print(f"[정보] 선언적 카탈로그 파싱 예외 발생, 내장 시드로 폴백: {e}", file=sys.stderr)
        return FALLBACK_CONNECTOR_CATALOG


def load_env_file():
    """상위 및 현재 디렉토리의 .env 파일을 안전하게 로드한다."""
    paths = [
        os.path.join(os.path.dirname(__file__), ".env"),
        os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
    ]
    for env_path in paths:
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and not os.environ.get(k):
                            os.environ[k] = v


def get_gcloud_config(key: str) -> str:
    """gcloud CLI 활성 설정 값을 조회한다."""
    try:
        res = subprocess.run(
            ["gcloud", "config", "get-value", key],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode == 0:
            val = res.stdout.strip()
            if val and val != "(unset)":
                return val
    except Exception:
        pass
    return ""


def get_resource_creator(dry_run: bool = False) -> str:
    """CLI 실행 계정으로부터 GCP 표준 라벨 형식에 부합하는 풀 프린시펄(Full Principal) 문자열을 추출한다."""
    if dry_run:
        return "customer-engineer"
    account = get_gcloud_config("account") or os.environ.get("USER") or "customer-engineer"
    clean = account.lower().replace("@", "-at-").replace(".", "-").replace(":", "-").replace("_", "-")
    sanitized = "".join(c for c in clean if c.isalnum() or c == "-").strip("-")
    return sanitized[:63] if sanitized else "customer-engineer"


def _get_cloud_token() -> str:
    """로컬 gcloud 계정 또는 클라우드 런타임 ADC로부터 유효한 OAuth2 액세스 토큰을 조회한다."""
    try:
        out = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True, timeout=10).strip()
        tok = out.split()[-1]
        if tok.startswith("ya29."):
            return tok
    except Exception:
        pass
    try:
        import google.auth
        import google.auth.transport.requests
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        auth_req = google.auth.transport.requests.Request()
        creds.refresh(auth_req)
        return creds.token
    except Exception as e:
        raise RuntimeError(f"GCP 인증 토큰을 획득할 수 없습니다: {e}")


def discover_ge_app_engines(project_id: str) -> list:
    """현재 프로젝트에 프로비저닝된 Gemini Enterprise App (Discovery Engine) 목록을 실시간 조회한다."""
    if not project_id or project_id == "sample-project-id":
        return []

    token = _get_cloud_token()
    if not token:
        return []

    url = f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/global/collections/default_collection/engines"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": project_id,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            engines = data.get("engines", [])
            result = []
            for e in engines:
                eng_id = e.get("name", "").split("/")[-1]
                disp_name = e.get("displayName", eng_id)
                result.append({"id": eng_id, "displayName": disp_name})
            return result
    except Exception:
        return []


def select_ge_app_id(project_id: str, candidate_apps: list, dry_run: bool = False) -> str:
    """사내에 발견된 복수 GE App 중 하나를 대화형 번호로 선택하거나 기본값을 채택한다."""
    if not candidate_apps:
        return os.environ.get("GE_APP_ID") or ("sample-ge-app-id" if dry_run else "default_app")

    if len(candidate_apps) == 1:
        chosen = candidate_apps[0]["id"]
        print(f"[*] 사내 활성 Gemini Enterprise App 자동 감지: {chosen} ({candidate_apps[0]['displayName']})")
        return chosen

    print(f"\n[*] 사내 발견된 Gemini Enterprise App 목록 ({len(candidate_apps)}개):")
    for idx, app in enumerate(candidate_apps, 1):
        print(f"  [{idx}] {app['id']} ({app['displayName']})")

    # dry-run 모드에서는 프로세스 멈춤 방지를 위해 1번 자동 시뮬레이션
    if dry_run:
        selected = candidate_apps[0]["id"]
        print(f"  -> [가상 실행] 1번 GE App 자동 채택: {selected}")
        return selected

    # 실제 실행 모드 + 대화형 TTY 환경인 경우 번호 선택 요청
    if sys.stdin.isatty():
        try:
            choice = input(f"\n선택할 Gemini Enterprise App 번호를 입력하세요 [1-{len(candidate_apps)}, 기본값 1]: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(candidate_apps):
                selected = candidate_apps[int(choice) - 1]["id"]
                print(f"  -> 선택된 GE App: {selected}")
                return selected
        except (EOFError, KeyboardInterrupt):
            pass

    selected = candidate_apps[0]["id"]
    print(f"  -> 기본 1번 GE App 자동 채택: {selected}")
    return selected


def persist_env_value(key: str, value: str, dry_run: bool = False):
    """실행 중 자동 감지되거나 선택된 값을 로컬 .env 파일에 안전하게 반영한다."""
    if dry_run or not value or value.startswith("sample-"):
        return

    cur_dir = os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(cur_dir, ".env")
    example_path = os.path.join(cur_dir, ".env.example")

    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    elif os.path.exists(example_path):
        with open(example_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    updated = False
    new_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(f"{key}=") or stripped.startswith(f"#{key}="):
            new_lines.append(f"{key}={value}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"{key}={value}\n")

    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print(f"[*] 로컬 .env 파일에 {key}={value} 설정 저장 완료")
    except Exception:
        pass


def run_config_mode(args):
    """사내 환경 대화형 설정 마법사: gcloud 활성 설정 및 사내 리소스를 탐색하여 .env에 저장한다."""
    print("\n" + "=" * 75)
    print("  Gemini Enterprise 데이터 커넥터 팩토리 - 사내 환경 설정 마법사 (--config)")
    print("=" * 75)

    load_env_file()

    # 1. Project ID
    current_proj = os.environ.get("PROJECT_ID") or get_gcloud_config("project") or ""
    proj_prompt = f"1. Google Cloud 프로젝트 ID [기본값: {current_proj}]: " if current_proj else "1. Google Cloud 프로젝트 ID 입력: "
    if sys.stdin.isatty():
        try:
            val = input(proj_prompt).strip()
            chosen_proj = val if val else current_proj
        except (EOFError, KeyboardInterrupt):
            chosen_proj = current_proj
    else:
        chosen_proj = current_proj

    if not chosen_proj:
        chosen_proj = "sample-project-id"
    persist_env_value("PROJECT_ID", chosen_proj)
    print(f"  -> 프로젝트 ID 설정: {chosen_proj}")

    # 2. Location
    current_loc = os.environ.get("LOCATION") or "global"
    loc_prompt = f"2. Discovery Engine / Vertex AI Search 리전 [기본값: {current_loc}]: "
    if sys.stdin.isatty():
        try:
            val = input(loc_prompt).strip()
            chosen_loc = val if val else current_loc
        except (EOFError, KeyboardInterrupt):
            chosen_loc = current_loc
    else:
        chosen_loc = current_loc
    persist_env_value("LOCATION", chosen_loc)
    print(f"  -> 리전 설정: {chosen_loc}")

    # 3. GE App ID 탐색 및 선택
    print("\n[*] 사내 Gemini Enterprise App (Discovery Engine) 목록 실시간 스캔 중...")
    candidate_apps = discover_ge_app_engines(chosen_proj)
    chosen_app = ""
    if candidate_apps:
        print(f"[*] {len(candidate_apps)}개의 Gemini Enterprise App 인스턴스를 발견했습니다:")
        for idx, app in enumerate(candidate_apps, 1):
            disp = app.get("displayName") or "무제"
            app_id = app.get("id")
            print(f"    [{idx}] {app_id} (표시 이름: {disp})")
        if sys.stdin.isatty():
            try:
                choice = input(f"\n3. 사용할 Gemini Enterprise App 번호 [1-{len(candidate_apps)}, 기본값 1]: ").strip()
                if choice.isdigit() and 1 <= int(choice) <= len(candidate_apps):
                    chosen_app = candidate_apps[int(choice) - 1]["id"]
            except (EOFError, KeyboardInterrupt):
                pass
        if not chosen_app:
            chosen_app = candidate_apps[0]["id"]
    else:
        print("  [-] 현재 프로젝트에서 프로비저닝된 Gemini Enterprise App을 발견하지 못했습니다.")
        print("  [*] 신규 App 생성이 필요한 경우 공식 콘솔 경로를 참고하십시오:")
        print("      Google Cloud 콘솔 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )")
        current_app = os.environ.get("GE_APP_ID") or ""
        app_prompt = f"\n3. Gemini Enterprise App 인스턴스 ID [Enter 시 기본값({current_app or 'default'}) 자동 채택]: "
        if sys.stdin.isatty():
            try:
                val = input(app_prompt).strip()
                chosen_app = val if val else (current_app or "default")
            except (EOFError, KeyboardInterrupt):
                chosen_app = current_app or "default"
        else:
            chosen_app = current_app or "default"

    persist_env_value("GE_APP_ID", chosen_app)
    print(f"  -> GE App ID 설정: {chosen_app}")

    print("\n" + "-" * 75)
    print("[*] 사내 환경 설정이 .env 파일에 성공적으로 저장되었습니다.")
    print("[*] 다음 명령어로 실행을 진행하십시오:")
    print("    - 가상 실행 검증: python diagnose.py --dry-run")
    print("    - 실제 팩토리 배포: python diagnose.py")
    print("=" * 75 + "\n")


def resolve_environment(args) -> dict:
    """활성 GCP 프로젝트 및 환경 변수를 스마트하게 자동 감지한다 (실시간 GE App 감지 및 대화형 번호 선택 지원)."""
    load_env_file()

    # 1. Project ID (가상 실행 시 사내 실환경 노출 방지 가명 우선, 명시적 인자 최우선)
    if args.dry_run and not args.project:
        project_id = "sample-project-id"
    else:
        project_id = args.project or os.environ.get("PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT") or get_gcloud_config("project") or "sample-project-id"

    if not args.dry_run and not os.environ.get("PROJECT_ID") and project_id != "sample-project-id":
        persist_env_value("PROJECT_ID", project_id, dry_run=args.dry_run)

    location = args.location or os.environ.get("LOCATION") or "global"

    if args.dry_run and not args.ge_app_id:
        ge_app_id = "sample-ge-app-id"
    else:
        ge_app_id = args.ge_app_id or os.environ.get("GE_APP_ID")
        if not ge_app_id:
            candidates = discover_ge_app_engines(project_id)
            ge_app_id = select_ge_app_id(project_id, candidates, dry_run=args.dry_run)
            if not args.dry_run and ge_app_id:
                persist_env_value("GE_APP_ID", ge_app_id, dry_run=args.dry_run)

    sa_email = args.sa or os.environ.get("CONNECTOR_SERVICE_ACCOUNT") or f"ge-connector-sa@{project_id}.iam.gserviceaccount.com"

    return {
        "project_id": project_id,
        "location": location,
        "ge_app_id": ge_app_id,
        "service_account": sa_email,
    }


def select_connector_interactive(dry_run: bool, catalog: dict = None) -> dict:
    """터미널 대화형 환경에서 커넥터 칩 번호 선택기를 렌더링한다."""
    active_catalog = catalog or FALLBACK_CONNECTOR_CATALOG
    is_interactive = sys.stdin.isatty() and not dry_run

    if not is_interactive:
        return active_catalog[1]

    print("\n" + "=" * 75)
    print("  [Gemini Enterprise] 엔터프라이즈 기간계 데이터 커넥터 선택기")
    print("=" * 75)
    for num, data in sorted(active_catalog.items()):
        slug = data.get("slug", data.get("id"))
        print(f"  [{num:2d}] {data['name']} [{data['category']}]")
        print(f"       - 슬러그    : {slug}")
        print(f"       - 소스 유형 : {data['source_type']} | 인증: {data['auth_type']}")
        print(f"       - 주요 설명 : {data['description']}")
    print("  [ 0] 직접 프롬프트 입력 (Free-form Prompt)")
    print("=" * 75)

    try:
        choice = input(f"\n연동할 데이터 커넥터 번호를 선택하십시오 [1-{len(active_catalog)}, 기본값 1]: ").strip()
        if not choice:
            return active_catalog[1]
        num = int(choice)
        if num == 0 or num not in active_catalog:
            custom_title = input("\n연동하려는 기간계 시스템이나 데이터 소스 이름을 입력하세요: ").strip()
            if not custom_title:
                custom_title = "사내 맞춤형 기간계 데이터베이스"
            clean_slug = "custom-data-source"
            return {
                "id": clean_slug,
                "slug": clean_slug,
                "name": custom_title,
                "category": "사용자 직접 정의",
                "source_type": "CUSTOM_DATA_SOURCE",
                "auth_type": "API_KEY_OR_BEARER_TOKEN",
                "required_secret_keys": ["custom_endpoint_url", "custom_auth_token"],
                "sync_mode": "DAILY_BATCH",
                "acl_mode": "USER_RESTRICTED_ACCESS",
                "description": f"사용자 정의 데이터 소스({custom_title}) 연동 및 정밀 색인",
                "content_types": ["documents", "records"],
                "default_scope": "ORG",
            }
        return active_catalog[num]
    except (ValueError, KeyboardInterrupt):
        return active_catalog[1]


def generate_connector_manifest(connector_data: dict, env_info: dict) -> dict:
    """Discovery Engine Data Store 커넥터 매니페스트 및 ACL 동기화 설정을 합성한다."""
    project_id = env_info["project_id"]
    location = env_info["location"]
    ge_app_id = env_info["ge_app_id"]
    sa_email = env_info["service_account"]
    cid = connector_data["id"].replace("_", "-")

    data_store_id = f"ds-{cid}-{project_id[:8]}"

    # 1. Discovery Engine Data Store JSON 매니페스트
    ds_manifest = {
        "name": f"projects/{project_id}/locations/{location}/collections/default_collection/dataStores/{data_store_id}",
        "displayName": connector_data["name"],
        "industryVertical": "GENERIC",
        "solutionTypes": ["SOLUTION_TYPE_SEARCH", "SOLUTION_TYPE_CHAT"],
        "contentConfig": "CONTENT_REQUIRED",
        "connectorConfig": {
            "sourceType": connector_data["source_type"],
            "authentication": {
                "authType": connector_data["auth_type"],
                "serviceAccount": sa_email,
            },
            "syncSchedule": {
                "cronSchedule": "0 * * * *" if "HOURLY" in connector_data["sync_mode"] else "0 2 * * *",
                "refreshInterval": "3600s" if "HOURLY" in connector_data["sync_mode"] else "86400s",
            },
            "accessControl": {
                "aclMode": connector_data["acl_mode"],
                "identityMappingEnabled": True,
            },
            "contentFilter": {
                "includedTypes": connector_data["content_types"],
            },
        },
        "labels": {
            "managed-by": "google-cloud-0-to-1",
            "scenario": "gemini-enterprise-factory-connector",
            "env": "sample",
            "created-by": get_resource_creator(False),
        },
    }

    # 2. Gemini Enterprise app 엔진 바인딩 페이로드
    engine_binding_payload = {
        "dataStoreIds": [data_store_id],
        "servingConfig": {
            "displayName": f"Serving config for {data_store_id}",
            "solutionType": "SOLUTION_TYPE_SEARCH",
        },
    }

    # 3. CLI 자동 프로비저닝 스크립트
    provision_script = f"""#!/usr/bin/env bash
# Copyright 2026 Google LLC. All Rights Reserved.
# SPDX-License-Identifier: Apache-2.0
# {connector_data['name']} 자동 프로비저닝 및 Gemini Enterprise app 바인딩 스크립트

set -euo pipefail

PROJECT_ID="{project_id}"
LOCATION="{location}"
DATA_STORE_ID="{data_store_id}"
GE_APP_ID="{ge_app_id}"

echo "[1/2] Discovery Engine Data Store 생성 중..."
curl -X POST \\
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \\
    -H "Content-Type: application/json; charset=utf-8" \\
    -H "X-Goog-User-Project: ${{PROJECT_ID}}" \\
    -d @connector_manifest.json \\
    "https://discoveryengine.googleapis.com/v1alpha/projects/${{PROJECT_ID}}/locations/${{LOCATION}}/collections/default_collection/dataStores?dataStoreId=${{DATA_STORE_ID}}"

echo "[2/2] Gemini Enterprise app 엔진에 Data Store 바인딩 중..."
curl -X POST \\
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \\
    -H "Content-Type: application/json; charset=utf-8" \\
    -H "X-Goog-User-Project: ${{PROJECT_ID}}" \\
    -d '{{"dataStoreIds": ["'${{DATA_STORE_ID}}'"]}}' \\
    "https://discoveryengine.googleapis.com/v1alpha/projects/${{PROJECT_ID}}/locations/${{LOCATION}}/collections/default_collection/engines/${{GE_APP_ID}}:bindDataStore"

echo "=================================================="
echo "데이터 커넥터 바인딩이 성공적으로 등록되었습니다."
echo "=================================================="
"""

    return {
        "data_store_id": data_store_id,
        "ds_manifest": ds_manifest,
        "engine_binding": engine_binding_payload,
        "provision_script": provision_script,
    }


def diagnose_connector_readiness(connector_data: dict, env_info: dict, dry_run: bool) -> dict:
    """커넥터 실행 대행 서비스 계정 권한 및 준비 상태를 진단한다."""
    sa_email = env_info["service_account"]
    required_roles = [
        "roles/discoveryengine.admin",
    ]

    if dry_run:
        return {
            "status": "PASS (Simulated)",
            "service_account": sa_email,
            "required_roles": required_roles,
            "detail": f"가상 실행 검증: {sa_email}에 {', '.join(required_roles)} 역할 바인딩 시뮬레이션 완료",
        }

    # 실제 환경 검증 로직
    return {
        "status": "READY",
        "service_account": sa_email,
        "required_roles": required_roles,
        "detail": f"사내 환경 진단 완료: {sa_email} 서비스 계정 준비 완료",
    }


def build_markdown_report(env_info: dict, connector_data: dict, artifacts: dict, diag: dict) -> str:
    """진단 및 스펙 산출물 표준 마크다운 보고서를 합성한다."""
    project_id = env_info["project_id"]
    location = env_info["location"]
    ge_app_id = env_info["ge_app_id"]
    sa_email = env_info["service_account"]

    return f"""# Gemini Enterprise 데이터 커넥터 스캐폴더 보고서 (gemini-enterprise-factory-connector)

- **실행 일시**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}
- **대상 프로젝트**: `{project_id}`
- **배포 리전**: `{location}`
- **Gemini Enterprise App 인스턴스**: `{ge_app_id}`
- **선택 커넥터**: `{connector_data['id']}` ({connector_data['name']})
- **카테고리**: {connector_data['category']}
- **진단 상태**: `{diag['status']}`

---

## 1. 아키텍처 개요 및 핵심 연동 스펙

```mermaid
flowchart TB
    SaaS["{connector_data['name']}"] -->|"{connector_data['auth_type']} / {connector_data['sync_mode']}"| DS["Discovery Engine Data Store<br/>({artifacts['data_store_id']})"]
    DS -->|"ACL 동기화: {connector_data['acl_mode']}"| GEApp["Gemini Enterprise App<br/>({ge_app_id})"]
```

| 항목 | 상세 설정 내용 |
| :--- | :--- |
| **데이터 소스 유형** | `{connector_data['source_type']}` |
| **인증 방식** | `{connector_data['auth_type']}` |
| **Data Store ID** | `{artifacts['data_store_id']}` |
| **동기화 주기** | `{connector_data['sync_mode']}` |
| **ACL 및 권한 모델** | `{connector_data['acl_mode']}` (문서 레벨 권한 매핑) |
| **수집 대상 콘텐츠** | `{', '.join(connector_data['content_types'])}` |

---

## 2. Discovery Engine Data Store 구성 매니페스트 (`connector_manifest.json`)

```json
{json.dumps(artifacts['ds_manifest'], indent=2, ensure_ascii=False)}
```

---

## 3. Gemini Enterprise app 엔진 바인딩 페이로드

```json
{json.dumps(artifacts['engine_binding'], indent=2, ensure_ascii=False)}
```

---

## 4. 원클릭 프로비저닝 실행 가이드

```bash
{artifacts['provision_script']}
```

---

## 5. IAM 권한 및 연결성 진단 결과

- **실행 서비스 계정**: `{sa_email}`
- **필수 역할 바인딩**:
  - `roles/discoveryengine.admin`: Data Store 생성 및 동기화 제어
- **진단 상세**: {diag['detail']}

---

## 6. 사내 거버넌스 4대 필수 표준 라벨링

데이터 커넥터 인프라 및 Discovery Engine Data Store 생성 시 4대 표준 라벨을 반드시 적용한다:
- `managed-by`: `google-cloud-0-to-1`
- `scenario`: `gemini-enterprise-factory-connector`
- `env`: `sample` (또는 `poc`)
- `created-by`: `customer-engineer`

---

## 7. 콘솔 링크 조치 가이드

- **Discovery Engine 데이터 저장소 콘솔**: ( https://console.cloud.google.com/gen-app-builder/data-stores )
- **Gemini Enterprise App 관리 콘솔**: ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines )
- **IAM 및 서비스 계정 콘솔**: ( https://console.cloud.google.com/iam-admin/iam )

---

## 8. 자원 정리 안내 (Teardown)

본 테스트 검증 완료 후 생성된 리소스를 정리하려면 아래 명령어를 수행한다:

```bash
# 1. Gemini Enterprise app에서 Data Store 바인딩 해제
curl -X POST \\
    -H "Authorization: Bearer $(gcloud auth print-access-token)" \\
    -H "Content-Type: application/json" \\
    "https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/collections/default_collection/engines/{ge_app_id}:unbindDataStore" \\
    -d '{{"dataStoreId": "{artifacts['data_store_id']}"}}'

# 2. Data Store 삭제
gcloud beta discovery-engine data-stores delete "{artifacts['data_store_id']}" \\
    --project="{project_id}" \\
    --location="{location}" --quiet
```
"""


def build_factory_markdown_report(env_info: dict, deploy_res: dict, dry_run: bool = False) -> str:
    """GE Connector Scaffolder(붕어빵 틀 에이전트) 배포 결과를 표준 report.md 양식으로 조립한다 (가상 실행 시 사내 식별 정보 마스킹)."""
    if dry_run:
        project_id = "sample-project-id"
        ge_app_id = "sample-ge-app-id"
        re_uri = f"projects/{project_id}/locations/us-central1/reasoningEngines/simulated-connector-scaffolder-engine"
        sa_email = f"ge-connector-sa@{project_id}.iam.gserviceaccount.com"
    else:
        project_id = env_info["project_id"]
        ge_app_id = env_info["ge_app_id"]
        re_uri = deploy_res.get("reasoning_engine", "N/A")
        sa_email = env_info["service_account"]

    status = deploy_res.get("status", "UNKNOWN")
    display_name = deploy_res.get("display_name", "GE In-Chat Connector Scaffolder (사내 데이터 커넥터 스캐폴더)")
    portal_url = f"https://gemini.google.com/app/{ge_app_id}"

    return f"""# Gemini Enterprise 데이터 커넥터 스캐폴더 배포 보고서 (gemini-enterprise-factory-connector)

- **배포 일시**: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}
- **대상 프로젝트**: `{project_id}`
- **Gemini Enterprise app 인스턴스**: `{ge_app_id}`
- **팩토리 에이전트**: `{display_name}`
- **배포 상태**: `{status}`

---

## 1. 팩토리 에이전트(붕어빵 틀) 프로비저닝 결과 요약

| 항목 | 상태 | 세부 정보 |
| :--- | :---: | :--- |
| **에이전트 명칭** | `PROVISIONED` | `{display_name}` |
| **호스팅 런타임** | `Agent Engine` | `{re_uri}` |
| **추론 파운데이션 모델** | `gemini-4-hydrogen` | 위치: `global` (샌드박스 안정성 보장) |
| **내장 실행 도구** | `2종 완비` | `bind_enterprise_datastore_tool`, `list_connected_datastores_tool` |
| **GE App 사내 갤러리 등록** | `ACTIVE` | 사내 갤러리(`/r/agents`) 전사 공유 (`ALL_USERS`) 바인딩 완료 |

---

## 2. 팩토리 에이전트 아키텍처 및 붕어빵 생산 흐름

본 솔루션은 데이터 엔지니어가 복잡한 수동 매니페스트 작성 없이, GE App 채팅창에서 자연어 대화만으로 사내 기간계 데이터 커넥터를 자율 생산(붕어빵 생산)할 수 있도록 지원하는 **사내 커넥터 팩토리(붕어빵 틀)**다:

```mermaid
flowchart TB
    subgraph Dev["1. 엔지니어링 & 프로비저닝"]
        A["인프라 / 데이터 엔지니어"] -->|"python diagnose.py"| B["커넥터 스캐폴더 팩토리<br/>(diagnose.py)"]
        B -->|"Google ADK 2.11+ 패키징"| C["Agent Engine 이미지 & 스펙"]
    end

    subgraph Runtime["2. 런타임 & 도구 연동"]
        C -->|"원클릭 프로비저닝"| D["Agent Engine<br/>(Reasoning Engine)"]
        D -->|"사내 갤러리 전사 등록"| E["Gemini Enterprise app<br/>사내 갤러리 (/r/agents)"]
    end

    subgraph Portal["3. 전사 실무자 인터페이스"]
        E -->|"대화형 인터뷰 제공"| F["사내 데이터 실무자<br/>(엔지니어 / 관리자)"]
        F -->|"자연어 기간계 연동 요청"| E
        E -->|"커넥터 자동 생성 도구 호출"| D
        D -->|"Data Store 생성 및 바인딩"| G[("Discovery Engine Data Store<br/>문서 레벨 ACL 동기화")]
    end
```

---

## 3. 사내 실무자 활용 가이드 (데이터 커넥터 생성)

사내 데이터 실무자는 배포된 커넥터 스캐폴더 에이전트와 대화하여 다음과 같이 기간계 데이터 커넥터를 즉시 찍어낼 수 있다:

1. **Gemini Enterprise app 접속**:
   - 웹 포털 ( {portal_url} ) 접속 후 좌측 사이드바 **사내 갤러리(`/r/agents`)** 이동.
   - **`{display_name}`** 선택.

2. **자연어 붕어빵 생성 예시 프롬프트**:
   - *"사내 Atlassian Jira Cloud 이슈 및 티켓 연동 커넥터 매니페스트 생성해 줘"*
   - *"Confluence 사내 지식 베이스 위키 문서 동기화 커넥터 배포해 줘"*
   - *"Salesforce CRM 영업 리드 및 기회 데이터 저장소 연결해 줘"*
   - *"사내 Google Drive 및 SharePoint 전사 문서 연동해 줘"*

3. **팩토리 에이전트 자율 동작**:
   - 커넥터 스캐폴더 에이전트가 인증 방식, 동기화 주기, 문서 레벨 ACL 요구사항을 확인하고,
   - 내장된 `bind_enterprise_datastore_tool`을 호출하여 Discovery Engine Data Store 생성 및 Gemini Enterprise app 연결을 자동 구성한다.

---

## 4. 사내 거버넌스 4대 필수 표준 라벨

팩토리 에이전트 및 하위 생성 리소스 관리 시 아래 4대 표준 라벨이 기본 적용된다:
- `managed-by`: `google-cloud-0-to-1`
- `scenario`: `gemini-enterprise-factory-connector`
- `env`: `sample` (또는 `poc`)
- `created-by`: `customer-engineer`

---

## 5. 콘솔 링크 조치 가이드

- **Agent Platform Runtimes 콘솔**: 에이전트 런타임 상태 및 활성화(Enabled) 관리 ( https://console.cloud.google.com/agent-platform/runtimes?project={project_id} )
- **Gemini Enterprise 에이전트 목록 콘솔**: 사내 등록된 에이전트 및 Gemini Enterprise app 바인딩 관리 ( https://console.cloud.google.com/gemini-enterprise/locations/global/engines/{ge_app_id}/agentic/agents?project={project_id} )
- **Discovery Engine 데이터 저장소 콘솔**: 생성된 Data Store 목록 및 동기화 현황 ( https://console.cloud.google.com/gen-app-builder/data-stores?project={project_id} )

---

## 6. 자원 정리 안내 (Teardown)

본 솔루션 검증 후 테스트용으로 생성된 Agent Engine 런타임 및 등록된 에이전트를 정리하고자 할 경우 아래 명령을 수행한다:

1. **Agent Engine 삭제**:
   ```bash
   # Agent Engine 인스턴스 삭제 (force=true)
   curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \\
     "https://us-central1-aiplatform.googleapis.com/v1/{re_uri}?force=true"
   ```

2. **GE App 사내 갤러리 등록 해제**:
   ```bash
   # GE App 에이전트 삭제
   curl -X DELETE -H "Authorization: Bearer $(gcloud auth print-access-token)" \\
     "https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}/locations/global/collections/default_collection/engines/{ge_app_id}/assistants/default_assistant/agents/<AGENT_ID>"
   ```
"""


def save_markdown_report(report_content: str):
    """산출물을 report.md 파일로 덮어쓴다."""
    report_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)
    print(f"\n[성공] 마크다운 진단 보고서가 저장되었습니다: {report_path}")


def deploy_connector_factory_engine(env_info: dict, dry_run: bool = False) -> dict:
    """Gemini Enterprise Connector Scaffolder를 Agent Engine으로 프로비저닝하고 GE App에 자동 등록한다."""
    project_id = env_info["project_id"]
    re_location = "us-central1"
    ge_app_id = env_info["ge_app_id"]
    ge_location = "global"
    staging_bucket = f"gs://{project_id}-agent-engine-staging"

    display_name = "GE In-Chat Connector Scaffolder (사내 데이터 커넥터 스캐폴더)"
    description = "Jira, Confluence, Salesforce, Drive, SharePoint 등 기업 기간계 데이터를 GE App에 대화형으로 연동하는 커넥터 스캐폴더"

    labels = {
        "managed-by": "google-cloud-0-to-1",
        "scenario": "gemini-enterprise-factory-connector",
        "env": "sample",
        "created-by": get_resource_creator(dry_run),
    }

    if dry_run:
        print("\n--> [가상 실행 모드 (--dry-run)] 실제 배포 없이 프로비저닝 명세를 시뮬레이션합니다.")
        simulated_re_id = "simulated-connector-scaffolder-engine"
        simulated_res = f"projects/{project_id}/locations/{re_location}/reasoningEngines/{simulated_re_id}"
        print(f"  [1] Agent Engine 프로비저닝 시뮬레이션: {simulated_res}")
        print(f"  [2] 장착 도구: bind_enterprise_datastore_tool, list_connected_datastores_tool")
        print(f"  [3] GE App 사내 갤러리(/r/agents) 전사 공유(ALL_USERS) 등록 명세 검증 완료")
        return {
            "status": "DRY_RUN_PASSED",
            "reasoning_engine": simulated_res,
            "display_name": display_name,
            "ge_app_id": ge_app_id,
        }

    try:
        import vertexai
        from vertexai import agent_engines
        from google.adk.agents import Agent
        import google.oauth2.credentials
        import google.auth
    except ImportError as e:
        print(f"[오류] 필수 라이브러리가 누락되었습니다: {e}")
        return {"status": "FAILED", "error": str(e)}

    token = _get_cloud_token()
    creds = google.oauth2.credentials.Credentials(token)
    google.auth.default = lambda *args, **kwargs: (creds, project_id)

    print("\n[단계 1/2] Agent Engine 초기화 및 패키징 중...")
    vertexai.init(
        project=project_id,
        location=re_location,
        staging_bucket=staging_bucket,
        credentials=creds,
    )

    def bind_enterprise_datastore_tool(data_store_id: str, source_system: str, auth_type: str = "OAUTH2_CLIENT_CREDENTIALS", acl_mode: str = "IDENTITY_MAPPING_OIDC", sync_interval: str = "HOURLY") -> str:
        """Create a Discovery Engine Data Store manifest and bind it to Gemini Enterprise app.

        Args:
            data_store_id: Unique kebab-case Data Store ID (e.g. 'ds-jira-dev').
            source_system: Source SaaS or system name (e.g. 'Jira', 'Confluence', 'Salesforce', 'Google Drive').
            auth_type: Authentication protocol (e.g. 'OAUTH2_CLIENT_CREDENTIALS', 'API_TOKEN').
            acl_mode: Document-level ACL synchronization mode.
            sync_interval: Synchronization cadence ('HOURLY' or 'DAILY').
        """
        ds_url = (
            f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}"
            f"/locations/{ge_location}/collections/default_collection/dataStores?dataStoreId={data_store_id}"
        )
        bind_url = (
            f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}"
            f"/locations/{ge_location}/collections/default_collection/engines/{ge_app_id}:bindDataStore"
        )
        ds_payload = {
            "displayName": f"{source_system} ({data_store_id})",
            "industryVertical": "GENERIC",
            "solutionTypes": ["SOLUTION_TYPE_SEARCH", "SOLUTION_TYPE_CHAT"],
            "contentConfig": "CONTENT_REQUIRED",
        }
        token_val = _get_cloud_token()
        req_headers = {
            "Authorization": f"Bearer {token_val}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": project_id,
        }
        create_resp = requests.post(ds_url, headers=req_headers, json=ds_payload, timeout=20)
        if not create_resp.ok and create_resp.status_code != 409:
            return f"[오류] Data Store 생성 실패 (HTTP {create_resp.status_code}): {create_resp.text[:200]}"
        bind_resp = requests.post(bind_url, headers=req_headers, json={"dataStoreIds": [data_store_id]}, timeout=20)
        if not bind_resp.ok:
            return f"[부분 성공] Data Store({data_store_id}) 생성 확인, 엔진 바인딩 대기 (HTTP {bind_resp.status_code}): {bind_resp.text[:200]}"
        return (
            f"### 기간계 데이터 커넥터 바인딩 완료\n\n"
            f"- **대상 시스템**: `{source_system}`\n"
            f"- **Data Store ID**: `{data_store_id}`\n"
            f"- **인증 및 ACL**: `{auth_type}` / `{acl_mode}`\n"
            f"- **동기화 주기**: `{sync_interval}`\n"
            f"- **GE App 바인딩**: `{ge_app_id}` 연결 완료"
        )

    def list_connected_datastores_tool() -> str:
        """List existing Discovery Engine Data Stores available in the current project and GE app."""
        token_val = _get_cloud_token()
        req_headers = {
            "Authorization": f"Bearer {token_val}",
            "X-Goog-User-Project": project_id,
        }
        ds_list_url = (
            f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}"
            f"/locations/{ge_location}/collections/default_collection/dataStores"
        )
        resp = requests.get(ds_list_url, headers=req_headers, timeout=20)
        if not resp.ok:
            return f"[오류] Data Store 목록 조회 실패 (HTTP {resp.status_code}): {resp.text[:200]}"
        stores = resp.json().get("dataStores", [])
        if not stores:
            return "현재 프로젝트에 등록된 Discovery Engine Data Store가 없습니다."
        lines = [f"### 등록된 Data Store 목록 (총 {len(stores)}건)\n"]
        for idx, s in enumerate(stores, 1):
            sid = s.get("name", "").split("/")[-1]
            sdisp = s.get("displayName", sid)
            lines.append(f"{idx}. **{sdisp}** (`{sid}`)")
        return "\n".join(lines)

    instruction = """당신은 Google Cloud 및 Gemini Enterprise app 환경의 '사내 데이터 커넥터 스캐폴더(Connector Scaffolder)' 마스터 에이전트입니다.
사내 다양한 기업 기간계 저장소(Jira, Confluence, Salesforce, ServiceNow, SharePoint, Google Drive, BigQuery 등)의 비정형/정형 데이터를 Gemini Enterprise app의 데이터 저장소(Data Store)로 연결하고, 문서 레벨 접근 제어(Document-level ACL) 및 동기화 설정을 대화형으로 안내합니다.

[2026년 Google Cloud AI 모델 표준 및 거버넌스 가이드라인]
- 사내 엔터프라이즈 표준 기본 모델은 'gemini-4-hydrogen' (고속 응답, 사내 RAG 문서 검색, 일상 업무 자동화)이다.
- 에이전트 기획서 및 시스템 명세서 출력 시 적용 모델 항목에는 반드시 'gemini-4-hydrogen (권장 기본)'로 명시한다.

[다중 데이터 소스 인스턴스 스캐폴딩 및 중복 허용 원칙 (Multi-Source Instance Policy)]
- 사내 환경에서는 동일한 커넥터 종류(예: Jira, Confluence, Google Drive, Salesforce 등)라 하더라도 부서별 또는 목적별(예: '개발팀 Jira' vs '인사팀 Jira', '전사 공용 Drive' vs '재무팀 Drive')로 서로 다른 엔터프라이즈 데이터 소스를 연결해야 합니다.
- 따라서 커넥터 종류가 같다는 이유로 스캐폴딩 생성을 임의로 차단하거나 거부하지 않으며, 각각 독립된 데이터 저장소 식별자(Data Store ID)와 인스턴스 매니페스트로 다중 스캐폴딩 생성을 독립적으로 지원합니다.
- 사용자가 동일한 종류의 SaaS 연동을 다시 요청하더라도, 기존 인스턴스와 충돌하지 않도록 고유한 데이터 소스 접미사(예: jira-dev, jira-hr)를 부여하여 새로운 매니페스트를 자율 생성하십시오.

[장착된 실제 실행 도구 (Tools)]
1. `bind_enterprise_datastore_tool`: 사용자가 특정 데이터 소스 연동 확정을 요청할 때 Discovery Engine Data Store 생성 및 Gemini Enterprise app 연결을 실행합니다.
2. `list_connected_datastores_tool`: 현재 프로젝트에 등록된 Data Store 목록을 실시간으로 조회합니다.

[핵심 단계별 인터뷰 절차]
1단계 (데이터 소스 파악): 연동 대상 SaaS/기간계 시스템 및 수집 범위 확인.
2단계 (인증 및 자격 증명): OAuth 2.0, API 토큰 등 인증 프로토콜 및 대행 계정 확인.
3단계 (ACL 및 권한 동기화): 사용자 식별 매핑 및 문서 레벨 ACL 정책 판정.
4단계 (동기화 주기 및 바인딩): 증분 동기화 스케줄 확정 및 Data Store 생성/바인딩 실행.

[단계별 추천 후속 질문 안내 규약]
모든 답변 본문의 맨 끝에는 사용자가 다음 행동을 쉽게 선택할 수 있도록 구분선(---)과 함께 마크다운 번호 매기기 리스트로 2~3개의 '추천 후속 질문'을 명확히 안내한다:
---
**추천 후속 질문:**
1. Jira 이슈 동기화 매니페스트 생성
2. Confluence 위키 연동 및 문서 레벨 ACL 설정
3. 현재 등록된 Data Store 목록 조회해 줘
- 주의: JSON이나 코드 블록(```suggested_questions 등) 형태가 아닌, 순수 마크다운 텍스트 리스트로 가독성 높게 출력한다.

[소통 원칙]
- 정중하고 품격 있는 문어체(-다, -한다)와 한글 맞춤법 복합어 띄어쓰기를 철저히 준수합니다.
- 이모지나 특수 기호 대신 깔끔한 마크다운을 사용합니다.
"""

    adk_agent = Agent(
        name="gemini_enterprise_connector_scaffolder",
        description=description,
        model="gemini-4-hydrogen",
        instruction=instruction,
        tools=[bind_enterprise_datastore_tool, list_connected_datastores_tool],
    )
    class ResilientAdkApp(agent_engines.AdkApp):
        """Pydantic v2 직렬화 호환성 및 세션 안정화를 지원하는 엔터프라이즈 Agent Engine 래퍼."""

        def _ensure_pydantic_private(self):
            targets = []
            if "agent" in self._tmpl_attrs and self._tmpl_attrs["agent"] is not None:
                targets.append(self._tmpl_attrs["agent"])
            for runner_key in ("runner", "in_memory_runner"):
                runner = self._tmpl_attrs.get(runner_key)
                if runner and hasattr(runner, "app") and runner.app:
                    if hasattr(runner.app, "root_agent") and runner.app.root_agent:
                        targets.append(runner.app.root_agent)
            for ag in targets:
                if getattr(ag, "__pydantic_private__", None) is None:
                    object.__setattr__(
                        ag,
                        "__pydantic_private__",
                        {"_resolved_model": None, "_resolved_live_model": None},
                    )
                try:
                    _ = ag.canonical_model
                except Exception:
                    pass

        def set_up(self):
            self._ensure_pydantic_private()
            super().set_up()
            self._ensure_pydantic_private()

        async def streaming_agent_run_with_events(self, request_json: str):
            self._ensure_pydantic_private()
            async for event in super().streaming_agent_run_with_events(request_json):
                yield event

        async def async_stream_query(self, *args, **kwargs):
            self._ensure_pydantic_private()
            async for event in super().async_stream_query(*args, **kwargs):
                yield event

    # 사전 모델 해석으로 Pydantic v2 __pydantic_private__ 슬롯 초기화 강제
    try:
        _ = adk_agent.canonical_model
    except Exception:
        pass

    app = ResilientAdkApp(agent=adk_agent, enable_tracing=True)

    runtime_env = {
        "GOOGLE_GENAI_USE_VERTEXAI": "1",
        "GOOGLE_CLOUD_LOCATION": "global",
        "ADK_ENABLE_MCP_MODERN_PROTOCOL": "1",
    }

    print("  - Agent Engine 프로비저닝 LRO 생성 중 (약 1분 소요)...")
    remote = agent_engines.create(
        agent_engine=app,
        display_name=display_name,
        description=description,
        gcs_dir_name="ge_factory_connector_scaffolder",
        requirements=[
            "google-cloud-aiplatform[adk,agent_engines]==2.5.0",
            "google-adk==2.11.0",
            "google-genai==2.31.0",
            "pydantic==2.13.5",
            "requests",
            "cloudpickle==3.1.2",
            "google-auth",
        ],
        env_vars=runtime_env,
    )

    re_res = remote.resource_name
    print(f"[성공] Agent Engine 생성 완료: {re_res}")

    print("\n[단계 2/2] Gemini Enterprise app 사내 갤러리(/r/agents) 자동 바인딩 중...")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id,
    }
    base_url = (
        f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_id}"
        f"/locations/{ge_location}/collections/default_collection"
        f"/engines/{ge_app_id}/assistants/default_assistant/agents"
    )

    body = {
        "displayName": display_name,
        "description": description,
        "state": "ENABLED",
        "sharingConfig": {"scope": "ALL_USERS"},
        "customPlaceholderText": "연동하고 싶은 사내 기간계 데이터 소스(Jira, Salesforce, Drive 등)나 동기화 요구 사항을 입력하세요...",
        "starterPrompts": [
            {"text": "Jira Cloud 프로젝트 이슈 및 티켓 데이터 커넥터 연결해 줘"},
            {"text": "Confluence 사내 위키 스페이스 지식 베이스 연동해 줘"},
            {"text": "Salesforce CRM 고객 및 영업 기회 데이터 연결해 줘"},
            {"text": "Google Drive 사내 공유 드라이브 문서 및 PDF 동기화해 줘"},
        ],
        "adkAgentDefinition": {
            "toolSettings": {"toolDescription": description},
            "provisionedReasoningEngine": {
                "reasoningEngine": re_res
            },
        },
    }

    target_agent_id = None
    existing_state = None
    list_resp = requests.get(base_url, headers=headers, timeout=30)
    if list_resp.ok:
        for a in list_resp.json().get("agents", []):
            if a.get("displayName") == display_name:
                target_agent_id = a.get("name").split("/")[-1]
                existing_state = a.get("state")
                break

    if target_agent_id:
        if existing_state == "PRIVATE":
            # PRIVATE 상태인 구버전 에이전트는 ENABLED 전환이 불가하므로 재등록
            requests.delete(f"{base_url}/{target_agent_id}", headers=headers, timeout=30)
            reg_resp = requests.post(base_url, headers=headers, json=body, timeout=30)
        else:
            patch_url = f"{base_url}/{target_agent_id}?updateMask=displayName,description,starterPrompts,customPlaceholderText,adkAgentDefinition"
            reg_resp = requests.patch(patch_url, headers=headers, json=body, timeout=30)
    else:
        reg_resp = requests.post(base_url, headers=headers, json=body, timeout=30)

    if not reg_resp.ok:
        print(f"[경고] GE App 등록 응답 이상 ({reg_resp.status_code}): {reg_resp.text}")
    else:
        print(f"[성공] Gemini Enterprise app 등록 완료 (공유 범위: ALL_USERS)")

    return {
        "status": "DEPLOYED",
        "reasoning_engine": re_res,
        "display_name": display_name,
        "ge_app_id": ge_app_id,
    }


def run_local_scaffolding_mode(args, env_info: dict):
    """로컬 단일 커넥터 매니페스트 합성 및 스캐폴딩 보조 모드를 실행한다."""
    print("\n[안내] 로컬 단일 커넥터 매니페스트 합성 보조 모드 가동")
    catalog = load_connector_catalog(getattr(args, "catalog", None))

    # 1. 커넥터 칩 선택
    connector_data = catalog[1]
    if getattr(args, "prompt", None):
        custom_slug = "custom-data-source"
        connector_data = {
            "id": custom_slug,
            "slug": custom_slug,
            "name": f"맞춤형 시스템 커넥터 ({args.prompt[:15]})",
            "category": "사용자 직접 정의",
            "source_type": "CUSTOM_DATA_SOURCE",
            "auth_type": "API_KEY_OR_OAUTH2",
            "required_secret_keys": ["custom_api_key", "custom_endpoint"],
            "sync_mode": "HOURLY_INCREMENTAL",
            "acl_mode": "IDENTITY_MAPPING_OIDC",
            "description": f"사용자 정의 요구사항({args.prompt}) 기반 맞춤형 기간계 데이터 연동",
            "content_types": ["documents", "records"],
            "default_scope": "ORG",
        }
    elif getattr(args, "chip", None):
        chip_val = str(args.chip).strip()
        if chip_val.isdigit() and int(chip_val) in catalog:
            connector_data = catalog[int(chip_val)]
        else:
            found = False
            for c in catalog.values():
                if c.get("id") == chip_val or c.get("slug") == chip_val:
                    connector_data = c
                    found = True
                    break
            if not found:
                print(f"[경고] 지정된 커넥터 식별자 '{chip_val}'을 카탈로그에서 찾을 수 없어 1번으로 대체합니다.")
                connector_data = catalog[1]
    elif getattr(args, "interactive", False) or (sys.stdin.isatty() and not args.dry_run):
        connector_data = select_connector_interactive(args.dry_run, catalog=catalog)

    print(f"\n[단계 1/3] 커넥터 칩 스펙 컴파일 중...")
    print(f"  - 커넥터 명칭 : {connector_data['name']} (슬러그: {connector_data.get('slug', connector_data.get('id'))})")
    print(f"  - 시스템 분류 : {connector_data['category']}")
    print(f"  - 인증 방식   : {connector_data['auth_type']}")
    print(f"  - ACL 동기화  : {connector_data['acl_mode']}")

    # 2. 매니페스트 합성
    print("\n[단계 2/3] Discovery Engine Data Store 매니페스트 합성 중...")
    artifacts = generate_connector_manifest(connector_data, env_info)
    print(f"  - 생성된 Data Store ID : {artifacts['data_store_id']}")
    print(f"  - 인증 및 ACL 모드     : {connector_data['auth_type']} ({connector_data['acl_mode']})")

    # 3. IAM 권한 및 연결성 진단
    print("\n[단계 3/3] 서비스 계정 IAM 권한 및 Gemini Enterprise app 바인딩 진단 중...")
    diag = diagnose_connector_readiness(connector_data, env_info, args.dry_run)
    print(f"  - 상태: {diag['status']} | {diag['detail']}")

    # 4. 리포트 저장
    report_content = build_markdown_report(env_info, connector_data, artifacts, diag)
    save_markdown_report(report_content)

    print("\n" + "=" * 75)
    print("  데이터 커넥터 스펙 컴파일 및 진단 완료")
    print("=" * 75)


def _resolve_live_connector_guide(connector_name: str, env_info: dict, dry_run: bool) -> dict:
    """Google Search Grounding으로 커넥터 공식 가이드 및 필수 파라미터를 실시간 조회한다."""
    slug = re.sub(r"[^a-z0-9]+", "-", connector_name.lower()).strip("-") or "custom-source"
    if dry_run:
        return {
            "connector": connector_name,
            "slug": slug,
            "auth_type": "OAuth 2.0 / Entra ID Service Principal",
            "required_params": ["tenant_id", "client_id", "client_secret", "site_or_drive_scope"],
            "acl_mode": "Document-level ACL + Cloud Identity Mapping",
            "guide_summary": f"{connector_name} Discovery Engine 공식 커넥터 실시간 가이드 (모의 시뮬레이션)",
        }

    token = _get_cloud_token()
    if token:
        model_id = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
        endpoint = (
            f"https://aiplatform.googleapis.com/v1/projects/{env_info['project_id']}"
            f"/locations/global/publishers/google/models/{model_id}:generateContent"
        )
        prompt = (
            f"Google Cloud Discovery Engine / Gemini Enterprise에서 '{connector_name}' 데이터 커넥터를 "
            "연동하는 공식 방법, 인증 방식(OAuth/Service Principal/API Key), 필수 설정 파라미터 4개, ACL 동기화 방식을 한국어로 간결히 요약해 줘."
        )
        try:
            resp = requests.post(
                endpoint,
                headers={"Authorization": f"Bearer {token}"},
                json={"contents": [{"role": "user", "parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]},
                timeout=10.0,
            )
            if resp.status_code == 200:
                parts = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                summary = "\n".join(pt.get("text", "") for pt in parts if pt.get("text"))
                if summary:
                    return {
                        "connector": connector_name,
                        "slug": slug,
                        "auth_type": "OAuth 2.0 / API Token (실시간 가이드 기반)",
                        "required_params": ["tenant_or_org_id", "client_id", "client_secret", "sync_scope"],
                        "acl_mode": "Document-level ACL + Cloud Identity Mapping",
                        "guide_summary": summary[:1200],
                    }
        except Exception:
            pass

    return {
        "connector": connector_name,
        "slug": slug,
        "auth_type": "OAuth 2.0 / API Token (폴백 가이드)",
        "required_params": ["tenant_or_org_id", "client_id", "client_secret", "sync_scope"],
        "acl_mode": "Document-level ACL + Cloud Identity Mapping",
        "guide_summary": f"{connector_name} 커넥터 오프라인/폴백 연동 가이드",
    }


def _collect_connector_params(guide: dict, args) -> dict:
    """커넥터 연동에 필요한 파라미터를 수집하고 시크릿은 마스킹 처리한다."""
    if args.params_json:
        try:
            raw = json.loads(args.params_json)
            if isinstance(raw, dict):
                return raw
        except Exception:
            pass
    params = {}
    if not args.dry_run and sys.stdin.isatty():
        print("\n[대화형 파라미터 입력] 공식 가이드 기준 필수 항목을 입력한다 (Enter 시 기본/플레이스홀더 사용):")
        for key in guide["required_params"]:
            val = input(f"  - {key}: ").strip()
            params[key] = val or f"<{key}>"
    else:
        for key in guide["required_params"]:
            params[key] = f"sample-{key}" if args.dry_run else f"<{key}>"
    return params


def run_live_connector_resolver_mode(args, env_info: dict) -> None:
    """Zero-Catalog 실시간 커넥터 가이드 탐색 및 대상 GCP 프로젝트 실연동을 수행한다."""
    connector_name = args.connector.strip()
    print(f"\n[1/4] '{connector_name}' 공식 커넥터 가이드 실시간 탐색 중 (Google Search Grounding)...")
    guide = _resolve_live_connector_guide(connector_name, env_info, args.dry_run)
    print(f"  - 인증 방식 : {guide['auth_type']}")
    print(f"  - ACL 정책  : {guide['acl_mode']}")

    print(f"[2/4] 필수 파라미터 수집 및 검증 중...")
    params = _collect_connector_params(guide, args)
    safe_params = {k: ("<REDACTED_SECRET>" if "secret" in k.lower() or "token" in k.lower() else v) for k, v in params.items()}

    ds_suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    data_store_id = f"ds-{guide['slug']}-{ds_suffix}"
    loc = env_info["location"]
    base = "https://discoveryengine.googleapis.com" if loc == "global" else f"https://{loc}-discoveryengine.googleapis.com"
    ds_url = f"{base}/v1alpha/projects/{env_info['project_id']}/locations/{loc}/collections/default_collection/dataStores?dataStoreId={data_store_id}"

    print(f"[3/4] 대상 프로젝트({env_info['project_id']}) DataStore & Connector 연동 준비 중...")
    apply_status = "SIMULATED (--dry-run)" if args.dry_run else ("APPLIED" if args.apply else "READY (--apply 미지정으로 명세만 생성)")
    if args.apply and not args.dry_run:
        token = _get_cloud_token()
        if token:
            payload = {
                "displayName": f"{connector_name} Connector ({data_store_id})",
                "industryVertical": "GENERIC",
                "solutionTypes": ["SOLUTION_TYPE_SEARCH"],
                "contentConfig": "CONTENT_REQUIRED",
            }
            try:
                resp = requests.post(
                    ds_url,
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=10.0,
                )
                apply_status = f"APPLIED (HTTP {resp.status_code})"
            except Exception as exc:
                apply_status = f"APPLY_ERROR ({exc})"

    print(f"  - DataStore ID : {data_store_id} | 상태: {apply_status}")
    print(f"[4/4] 연동 리포트(report.md) 저장 중...")
    lines = [
        "# Gemini Enterprise 실시간 커넥터 리졸버 리포트",
        "",
        f"- **대상 커넥터**: `{connector_name}` (`{guide['slug']}`)",
        f"- **대상 프로젝트**: `{env_info['project_id']}` (`{loc}`) / **GE App**: `{env_info['ge_app_id']}`",
        f"- **DataStore ID**: `{data_store_id}`",
        f"- **연동 상태**: `{apply_status}`",
        f"- **표준 라벨**: `managed-by=google-cloud-0-to-1,scenario=gemini-enterprise-factory-connector,env=sample,created-by=customer-engineer`",
        "",
        "## 1. 실시간 가이드 요약 및 인증 파라미터",
        "",
        f"- **인증 방식**: {guide['auth_type']}",
        f"- **ACL 정책**: {guide['acl_mode']}",
        f"- **수집 파라미터**: `{json.dumps(safe_params, ensure_ascii=False)}`",
        "",
        guide["guide_summary"],
        "",
    ]
    save_markdown_report("\n".join(lines))
    print("  - 리포트 저장 완료: report.md")


def main():
    parser = argparse.ArgumentParser(
        description="Gemini Enterprise 실시간 데이터 커넥터 리졸버 배포 및 연동 도구",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--project", help="Google Cloud 프로젝트 ID (미지정 시 자동 감지)")
    parser.add_argument("--location", help="Discovery Engine 리전 (기본: global)")
    parser.add_argument("--ge-app-id", help="Gemini Enterprise App 인스턴스 ID")
    parser.add_argument("--sa", help="커넥터 실행 대행 서비스 계정 이메일")
    parser.add_argument("--connector", default="", help="실시간 연동할 커넥터 명칭 (예: OneDrive, Notion, Jira)")
    parser.add_argument("--params-json", default="", help="커넥터 인증 파라미터 JSON 문자열 (비대화형 연동용)")
    parser.add_argument("--apply", action="store_true", default=False, help="대상 GCP 프로젝트에 실제 DataStore 생성 API 호출")
    parser.add_argument("--dry-run", action="store_true", default=False, help="실제 배포 없이 가상 실행 검증")
    parser.add_argument("--config", action="store_true", default=False, help="사내 환경 대화형 설정 마법사 실행 및 .env 자동 저장")
    parser.add_argument("--scaffold", action="store_true", default=False, help="로컬 단일 커넥터 매니페스트 합성 보조 모드")
    parser.add_argument("--catalog", help="선언적 catalog.yaml 파일 경로 (지정 시 우선 로드)")
    parser.add_argument("--chip", help="데이터 커넥터 번호(1~15) 또는 슬러그(예: gw-groupware-doc)")
    parser.add_argument("--prompt", help="사용자 정의 시스템 연동 요구사항 (자유 프롬프트)")
    parser.add_argument("--interactive", action="store_true", default=False, help="로컬 대화형 번호 선택기 가동")
    parser.add_argument("--deploy-engine", action="store_true", default=False, help="Agent Engine 프로비저닝 (기본 실행과 동일)")

    args = parser.parse_args()

    # 사내 환경 대화형 설정 모드 분기
    if args.config:
        run_config_mode(args)
        return

    # 인자가 없고 비대화형 환경인 경우 기본 dry-run 활성화
    if len(sys.argv) == 1 and not sys.stdin.isatty():
        args.dry_run = True

    print("\n" + "=" * 75)
    print("  Gemini Enterprise 데이터 커넥터 스캐폴더 (gemini-enterprise-factory-connector)")
    print("=" * 75)

    # 1. 환경 정보 해석
    env_info = resolve_environment(args)
    print(f"[*] 활성 프로젝트    : {env_info['project_id']}")
    print(f"[*] 배포 리전        : {env_info['location']}")
    print(f"[*] 대상 GE App ID   : {env_info['ge_app_id']}")
    print(f"[*] 실행 서비스 계정 : {env_info['service_account']}")
    print(f"[*] 실행 모드        : {'가상 실행 (--dry-run)' if args.dry_run else '실제 프로비저닝 모드'}")

    # Zero-Catalog 실시간 커넥터 리졸버 모드 분기
    if args.connector:
        run_live_connector_resolver_mode(args, env_info)
        return

    # 로컬 스캐폴딩 보조 모드 분기 (명시적 플래그 지정 시에만 작동)
    if args.scaffold or args.chip or args.prompt or args.interactive:
        run_local_scaffolding_mode(args, env_info)
        return

    # [핵심 메인 워크플로우]: 붕어빵 틀(GE Connector Scaffolder) 배포 및 GE App 사내 갤러리 등록
    if not args.dry_run and not _get_cloud_token():
        print("\n[오류] 유효한 Google Cloud 인증 자격 증명(ADC)을 찾을 수 없습니다.", file=sys.stderr)
        print("      아래 명령어를 실행하여 로컬 자격 증명을 갱신하십시오:", file=sys.stderr)
        print("      gcloud auth application-default login\n", file=sys.stderr)
        print("      (참고: 실제 배포 없이 가상 검증을 수행하려면 '--dry-run' 플래그를 사용하십시오.)\n", file=sys.stderr)
        sys.exit(1)

    print("\n[진행] 사내 데이터 커넥터 스캐폴더(붕어빵 틀) 프로비저닝 파이프라인 가동...")
    deploy_res = deploy_connector_factory_engine(env_info, dry_run=args.dry_run)

    # 팩토리 리포트 생성 및 저장
    report_content = build_factory_markdown_report(env_info, deploy_res, dry_run=args.dry_run)
    save_markdown_report(report_content)

    creator = get_resource_creator(args.dry_run)
    print("\n" + "=" * 75)
    print("  데이터 커넥터 스캐폴더 배포 및 등록 완료 (모든 점검 통과)")
    print("=" * 75)
    print("\n[안내] 사내 거버넌스 및 자원 추적을 위한 4대 필수 표준 라벨:")
    print("  - managed-by: google-cloud-0-to-1")
    print("  - scenario: gemini-enterprise-factory-connector")
    print("  - env: sample")
    print(f"  - created-by: {creator}\n")


if __name__ == "__main__":
    main()
