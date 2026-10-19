"""External integrations package (AI connector auth + service layer)."""

from .mcp_server import router as mcp_router
from .oauth import (
    OAuthError,
    authorize,
    exchange,
    exchange_pkce,
    has_scope,
    refresh,
    revoke,
    revoke_user_grants,
    validate_token,
)
from .services import (
    svc_add_contact,
    svc_add_followup,
    svc_create_application,
    svc_generate_cover_letter,
    svc_generate_resume,
    svc_get_applications,
    svc_get_digest,
    svc_scan_library_resume,
    svc_scan_resume,
    svc_search_jobs,
    svc_send_digest,
)
from .tools import TOOL_REGISTRY, get_tool, list_tools, tools_for_scopes

__all__ = [
    "OAuthError",
    "TOOL_REGISTRY",
    "authorize",
    "exchange",
    "exchange_pkce",
    "get_tool",
    "has_scope",
    "list_tools",
    "mcp_router",
    "refresh",
    "revoke",
    "revoke_user_grants",
    "svc_add_contact",
    "svc_add_followup",
    "svc_create_application",
    "svc_generate_cover_letter",
    "svc_generate_resume",
    "svc_get_applications",
    "svc_get_digest",
    "svc_scan_library_resume",
    "svc_scan_resume",
    "svc_search_jobs",
    "svc_send_digest",
    "tools_for_scopes",
    "validate_token",
]
