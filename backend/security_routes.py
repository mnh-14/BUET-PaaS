"""Receives security incident notifications from the Deployer
(deployer/routes/security.py) and stores them for the dashboard.

IMPORTANT: this is downstream, not the primary alert handler. The Deployer
receives raw Falco/Falcosidekick alerts directly and performs mitigation
(scaling the offending Deployment to 0, or deleting the offending build Job)
using its own k8s ClusterRole — this endpoint only records what already
happened, for the dashboard to show.

Mirrors the pattern in github_routes.py: a factory function returning an
APIRouter, registered in main.py via app.include_router(...).
"""

import hmac
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.errors import DuplicateKeyError

from auth import require_user
from db import security_events_col
from deployment_config import kubernetes_name


SECURITY_NOTIFY_TOKEN = os.getenv("SECURITY_NOTIFY_TOKEN")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_security_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/security", tags=["security"])

    @router.post("/incident", status_code=202)
    async def receive_incident(request: Request):
        if not SECURITY_NOTIFY_TOKEN:
            # Fail closed: without a configured token nobody can write events.
            raise HTTPException(status_code=503, detail="Incident token is not configured")
        provided = request.headers.get("x-security-token") or ""
        if not hmac.compare_digest(provided, SECURITY_NOTIFY_TOKEN):
            raise HTTPException(status_code=401, detail="Invalid or missing token")

        payload: dict[str, Any] = await request.json()

        doc = {
            "alert_uuid": payload.get("alert_uuid"),
            "rule": payload.get("rule"),
            "priority": payload.get("priority"),
            "tier": payload.get("tier"),
            "output": payload.get("output"),
            "k8s_namespace": payload.get("k8s_namespace"),
            "k8s_pod_name": payload.get("k8s_pod_name"),
            "target_kind": payload.get("target_kind"),
            "target_name": payload.get("target_name"),
            "action_taken": payload.get("action_taken"),
            "hostname": payload.get("hostname"),
            "event_time": payload.get("event_time"),
            "notified_at": payload.get("notified_at"),
            "received_at": _now(),
        }

        try:
            security_events_col().insert_one(doc)
        except DuplicateKeyError:
            pass  # already recorded, not an error

        return {"status": "received"}

    @router.get("/events")
    def list_events(
        limit: int = Query(default=50, ge=1, le=200),
        user: dict = Depends(require_user),
    ):
        # A student only ever sees events from their own namespace.
        namespace = kubernetes_name(str(user.get("namespace") or user["user_id"]))
        query: dict[str, Any] = {"k8s_namespace": namespace}

        cursor = (
            security_events_col()
            .find(query, {"_id": 0})
            .sort("received_at", -1)
            .limit(limit)
        )
        return {"events": list(cursor)}

    return router
