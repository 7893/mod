"""Read-only governance issues and lifecycle API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.engine import Connection

from .db import connection

governance_router = APIRouter()


@governance_router.get("/governance/issues")
def governance_issues_list(
    status: str | None = None,
    batch_id: int | None = None,
    issue_type: str | None = None,
    unit_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    conn: Connection | None = Depends(connection),
) -> dict:
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    from .services.governance import list_governance_issues

    return list_governance_issues(
        conn,
        status=status,
        batch_id=batch_id,
        issue_type=issue_type,
        unit_id=unit_id,
        page=page,
        page_size=page_size,
    )


@governance_router.get("/governance/issues/{issue_id}")
def governance_issue_detail(
    issue_id: str,
    conn: Connection | None = Depends(connection),
) -> dict:
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    from .services.governance import get_governance_issue

    issue = get_governance_issue(conn, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    return issue


@governance_router.get("/governance/issues/{issue_id}/timeline")
def governance_issue_timeline(
    issue_id: str,
    conn: Connection | None = Depends(connection),
) -> list[dict]:
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    from .services.governance import get_issue_timeline

    return get_issue_timeline(conn, issue_id)


@governance_router.get("/governance/ai-quota")
def governance_ai_quota(
    conn: Connection | None = Depends(connection),
) -> dict:
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    from .services.governance import get_ai_quota_status

    return get_ai_quota_status(conn)


@governance_router.get("/governance/recent-activities")
def governance_recent_activities(
    limit: int = 10,
    conn: Connection | None = Depends(connection),
) -> list[dict]:
    """Retrieve recent governance timeline activities for live broadcast ticker."""
    if conn is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    from .services.governance import get_recent_governance_activities

    return get_recent_governance_activities(conn, limit=min(max(1, limit), 50))
