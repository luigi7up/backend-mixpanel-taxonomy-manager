#!/usr/bin/env python3
"""
API service exposing Mixpanel schema analysis via FastAPI.

Endpoint:
  - GET /analyze
    Returns a JSON array with event name, validity, naming issues, property issues,
    description and owner (if available).
"""

import os
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from dotenv import load_dotenv

# Reuse logic from existing analyzer
from mixpanel_schema_analyzer import (
    get_mixpanel_schema,
    call_gpt_for_validation,
    get_validation_config,
)


app = FastAPI(title="Mixpanel Schema Analysis API")

# Allow CORS for front-end apps (adjust origins as needed)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_event_description(schema: Dict[str, Any]) -> str:
    """Best-effort extraction of description from schema payload."""
    schema_json = schema.get("schemaJson") or {}
    # Prefer description inside schemaJson if available, else top-level
    description = schema_json.get("description") or schema.get("description") or ""
    return description


def _extract_event_owner(schema: Dict[str, Any]) -> Optional[str]:
    """Best-effort extraction of an owner from schema metadata if available."""
    schema_json = schema.get("schemaJson") or {}
    metadata = schema_json.get("metadata") or {}
    mixpanel_meta = metadata.get("com.mixpanel") or {}
    # Owner field naming may vary; try a few likely keys
    for key in ("owner", "Owner", "ownedBy", "owned_by"):
        if key in mixpanel_meta and mixpanel_meta[key]:
            return str(mixpanel_meta[key])
    # Fallback to tags that might encode ownership like team:xyz
    tags = mixpanel_meta.get("tags") or []
    if isinstance(tags, list):
        owner_like = next((t for t in tags if isinstance(t, str) and t.lower().startswith("owner:")), None)
        if owner_like:
            return owner_like.split(":", 1)[-1].strip() or None
    return None


def _build_property_issues(schema: Dict[str, Any]) -> Dict[str, str]:
    """Validate required properties and values, return issues keyed by property name."""
    config = get_validation_config()
    required_props: List[str] = config["required_properties"]
    valid_values: Dict[str, Any] = config["valid_property_values"]

    schema_json = schema.get("schemaJson") or {}
    properties: Dict[str, Any] = schema_json.get("properties") or {}

    issues: Dict[str, str] = {}

    # Missing required properties
    for prop in required_props:
        if prop not in properties:
            if prop == "application":
                issues[prop] = "There should be application property on every event"
            elif prop == "brand":
                issues[prop] = "There should be brand property on every event"
            elif prop == "page":
                issues[prop] = "There should be page property on every event"

    # Validate brand
    if "brand" in properties:
        valid_brands = valid_values.get("brand") or []
        brand_prop = properties["brand"] or {}
        examples = brand_prop.get("examples") or []
        brand_value = examples[0] if examples else ""
        if not brand_value:
            issues["brand"] = "The brand must have a value"
        elif brand_value not in valid_brands:
            issues[
                "brand"
            ] = f"The brand is not from the allowed list: {', '.join(valid_brands)}"

    # Validate application
    if "application" in properties:
        valid_apps = valid_values.get("application") or []
        app_prop = properties["application"] or {}
        examples = app_prop.get("examples") or []
        app_value = examples[0] if examples else ""
        if not app_value:
            issues["application"] = "The application must have a value"
        elif app_value not in valid_apps:
            issues[
                "application"
            ] = f"The application is not from the allowed list: {', '.join(valid_apps)}"

    # Validate page has any value
    if "page" in properties:
        page_prop = properties["page"] or {}
        examples = page_prop.get("examples") or []
        if not examples or not (examples[0] or "").strip():
            issues["page"] = "The page must have a value"

    return issues


def _status_from_validation(valid: bool, warnings: List[str]) -> str:
    if not valid:
        return "invalid"
    if warnings:
        return "warning"
    return "valid"


@app.get("/analyze")
def analyze(
    project_id: Optional[str] = Query(None, description="Mixpanel project ID"),
    include_dollar_events: bool = Query(False, description="Whether to include $-prefixed events in validation"),
):
    """Fetch schemas from Mixpanel, validate names via GPT, and return normalized results."""
    load_dotenv()

    username = os.getenv("MIXPANEL_USERNAME")
    password = os.getenv("MIXPANEL_PASSWORD")
    env_project_id = os.getenv("MIXPANEL_PROJECT_ID")
    project_id = project_id or env_project_id

    if not username or not password or not project_id:
        raise HTTPException(status_code=400, detail="Missing MIXPANEL credentials or project_id")

    schema_url = f"https://eu.mixpanel.com/api/app/projects/{project_id}/schemas"
    data = get_mixpanel_schema(username, password, schema_url)
    if not data or "results" not in data:
        raise HTTPException(status_code=502, detail="Failed to retrieve schemas from Mixpanel")

    results: List[Dict[str, Any]] = data["results"]

    # Gather event names, optionally skipping system ($) events
    event_names: List[str] = []
    for schema in results:
        name = schema.get("name", "")
        if not name or not name.strip():
            continue
        if not include_dollar_events and name.startswith("$"):
            continue
        event_names.append(name)

    # Validate names via GPT
    validation_results = call_gpt_for_validation(event_names)

    # Index validation by event name
    validation_by_event: Dict[str, Dict[str, Any]] = {
        v.get("event", ""): v for v in (validation_results or [])
    }

    # Build normalized response
    response: List[Dict[str, Any]] = []
    for schema in results:
        event_name = schema.get("name", "")
        if not event_name or (not include_dollar_events and event_name.startswith("$")):
            continue

        desc = _extract_event_description(schema)
        owner = _extract_event_owner(schema)

        validation = validation_by_event.get(event_name, {})
        name_is_valid_flag = bool(validation.get("valid", False))
        naming_errors: List[str] = validation.get("errors", []) or []
        naming_warnings: List[str] = validation.get("warnings", []) or []

        properties_issues = _build_property_issues(schema)

        # Combined validity: event name valid (no errors) AND no property issues
        name_valid = name_is_valid_flag and len(naming_errors) == 0
        props_valid = len(properties_issues) == 0
        combined_valid = name_valid and props_valid

        status = (
            "invalid"
            if not combined_valid
            else ("warning" if naming_warnings else "valid")
        )

        response.append(
            {
                "event": event_name,
                "status": status,
                "valid": combined_valid,
                "naming_issues": naming_errors,
                "naming_warnings": naming_warnings,
                "properties_issues": properties_issues,
                "description": desc,
                "owner": owner,
            }
        )

    return response


if __name__ == "__main__":
    # Optional: allow running via `python api_service.py` in development
    import uvicorn

    uvicorn.run("api_service:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=True)


