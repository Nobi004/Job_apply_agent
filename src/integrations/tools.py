"""Tool catalog for AI connectors.

Each tool declares the OAuth scope required to invoke it and the JSON
argument schema (shared by ChatGPT Actions and Claude MCP).
"""

from __future__ import annotations

from typing import Any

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

# Scope constants
JOBS_READ = "jobs:read"
JOBS_WRITE = "jobs:write"
ATS_SCAN = "ats:scan"
APPLICATIONS_READ = "applications:read"
APPLICATIONS_WRITE = "applications:write"
DOCUMENTS_GENERATE = "documents:generate"
DIGEST_READ = "digest:read"
DIGEST_WRITE = "digest:write"
OUTREACH_WRITE = "outreach:write"


class ToolDef:
    """Single tool definition with scope and JSON-schema arguments."""

    def __init__(
        self,
        name: str,
        description: str,
        scope: str,
        handler: Any,
        input_schema: dict,
    ):
        self.name = name
        self.description = description
        self.scope = scope
        self.handler = handler
        self.input_schema = input_schema

    def to_dict(self) -> dict:
        title, read_only, destructive = TOOL_ANNOTATIONS[self.name]
        return {
            "name": self.name,
            "title": title,
            "description": self.description,
            "scope": self.scope,
            "inputSchema": self.input_schema,
            "annotations": {
                "title": title,
                "readOnlyHint": read_only,
                "destructiveHint": destructive,
                "openWorldHint": False,
            },
        }


# MCP tool annotations: (title, readOnlyHint, destructiveHint).
# search_jobs writes a SearchRun row, so it is not read-only.
# send_digest sends a message to the user's connected channel: destructive.
TOOL_ANNOTATIONS: dict[str, tuple[str, bool, bool]] = {
    "search_jobs": ("Search jobs", False, False),
    "scan_resume": ("Scan resume text", True, False),
    "scan_library_resume": ("Scan stored resume", True, False),
    "get_applications": ("List applications", True, False),
    "create_application": ("Create application", False, False),
    "generate_resume": ("Generate resume", False, False),
    "generate_cover_letter": ("Generate cover letter", False, False),
    "get_digest": ("Get digest", True, False),
    "send_digest": ("Send digest", False, True),
    "add_contact": ("Add contact", False, False),
    "add_followup": ("Add follow-up", False, False),
}


# ── Tool registry ───────────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, ToolDef] = {}

TOOL_REGISTRY["search_jobs"] = ToolDef(
    name="search_jobs",
    description="Search and match jobs based on a query. Returns a shortlist of matching jobs.",
    scope=JOBS_READ,
    handler=svc_search_jobs,
    input_schema={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Job search query (role, skills, keywords)"},
            "limit": {"type": "integer", "description": "Maximum results", "default": 10, "minimum": 1, "maximum": 50},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["scan_resume"] = ToolDef(
    name="scan_resume",
    description="Scan resume text for ATS compatibility, keyword matching, and improvement suggestions.",
    scope=ATS_SCAN,
    handler=svc_scan_resume,
    input_schema={
        "type": "object",
        "properties": {
            "resume_text": {"type": "string", "description": "Plain text content of the resume"},
            "job_description": {"type": "string", "description": "Target job description for matching (optional)"},
            "candidate_skills": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Candidate's known skills (optional)",
            },
        },
        "required": ["resume_text"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["scan_library_resume"] = ToolDef(
    name="scan_library_resume",
    description="Scan a stored library resume by ID for ATS compatibility.",
    scope=ATS_SCAN,
    handler=svc_scan_library_resume,
    input_schema={
        "type": "object",
        "properties": {
            "resume_id": {"type": "integer", "description": "Library resume ID to scan"},
            "job_description": {"type": "string", "description": "Target job description (optional)"},
        },
        "required": ["resume_id"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["get_applications"] = ToolDef(
    name="get_applications",
    description="List the user's job applications, optionally filtered by status.",
    scope=APPLICATIONS_READ,
    handler=svc_get_applications,
    input_schema={
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "description": "Filter by application status (e.g. applied, interview, offer, rejected)",
            }
        },
        "required": [],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["create_application"] = ToolDef(
    name="create_application",
    description="Create a new job application tracking record.",
    scope=APPLICATIONS_WRITE,
    handler=svc_create_application,
    input_schema={
        "type": "object",
        "properties": {
            "job_id": {"type": "integer", "description": "ID of the job to apply to"},
            "notes": {"type": "string", "description": "Optional notes about the application"},
            "resume_id": {"type": "integer", "description": "Library resume ID to use as source (optional)"},
        },
        "required": ["job_id"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["generate_resume"] = ToolDef(
    name="generate_resume",
    description="Generate a tailored resume PDF for an application.",
    scope=DOCUMENTS_GENERATE,
    handler=svc_generate_resume,
    input_schema={
        "type": "object",
        "properties": {
            "application_id": {"type": "integer", "description": "Application ID"},
            "resume_id": {"type": "integer", "description": "Library resume ID to use as source (optional)"},
        },
        "required": ["application_id"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["generate_cover_letter"] = ToolDef(
    name="generate_cover_letter",
    description="Generate a tailored cover letter PDF for an application.",
    scope=DOCUMENTS_GENERATE,
    handler=svc_generate_cover_letter,
    input_schema={
        "type": "object",
        "properties": {
            "application_id": {"type": "integer", "description": "Application ID"},
            "resume_id": {"type": "integer", "description": "Library resume ID to use as source (optional)"},
            "engine": {"type": "string", "description": "Generation engine", "default": "template"},
        },
        "required": ["application_id"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["get_digest"] = ToolDef(
    name="get_digest",
    description="Get the latest completed job-search digest.",
    scope=DIGEST_READ,
    handler=svc_get_digest,
    input_schema={
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["send_digest"] = ToolDef(
    name="send_digest",
    description="Send the latest job digest to the user's connected channel.",
    scope=DIGEST_WRITE,
    handler=svc_send_digest,
    input_schema={
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["add_contact"] = ToolDef(
    name="add_contact",
    description="Add a networking contact to the outreach CRM.",
    scope=OUTREACH_WRITE,
    handler=svc_add_contact,
    input_schema={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Contact name"},
            "role": {"type": "string", "description": "Contact role/title (optional)"},
            "company": {"type": "string", "description": "Contact company (optional)"},
            "email": {"type": "string", "description": "Contact email (optional)"},
        },
        "required": ["name"],
        "additionalProperties": False,
    },
)

TOOL_REGISTRY["add_followup"] = ToolDef(
    name="add_followup",
    description="Schedule a follow-up with a networking contact.",
    scope=OUTREACH_WRITE,
    handler=svc_add_followup,
    input_schema={
        "type": "object",
        "properties": {
            "contact_id": {"type": "integer", "description": "Contact ID"},
            "company": {"type": "string", "description": "Company name (optional)"},
            "job_title": {"type": "string", "description": "Job title (optional)"},
            "priority": {"type": "string", "description": "Priority: low, medium, high", "default": "medium"},
        },
        "required": ["contact_id"],
        "additionalProperties": False,
    },
)


def get_tool(name: str) -> ToolDef:
    """Get a tool definition by name."""
    tool = TOOL_REGISTRY.get(name)
    if not tool:
        raise KeyError(f"Unknown tool: {name}")
    return tool


def list_tools() -> list[dict]:
    """Return all tool definitions as dicts."""
    return [t.to_dict() for t in TOOL_REGISTRY.values()]


def tools_for_scopes(scopes: str) -> list[dict]:
    """Return tool definitions whose scope is granted by the given scope string."""
    granted = {s for s in scopes.split(",") if s}
    return [t.to_dict() for t in TOOL_REGISTRY.values() if t.scope in granted]
