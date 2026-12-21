"""Projection record mapping and atomic state persistence helpers for SimulatorRuntimeService."""

from __future__ import annotations

from contextlib import suppress
from datetime import date, datetime
from decimal import Decimal
import json
import logging
import time
from typing import Any, Dict, List, Optional

from .approval_models import ApprovalFlowBatch
from .footprint_models import EventFootprint
from .runtime_guards import FailClosedManager, HK_TZ, RateLimitFuse, SimulatorRuntimeConfig

logger = logging.getLogger(__name__)


def build_projection_record(
    construction_baseline: Any,
    event: EventFootprint,
    committed_at: datetime,
) -> Dict[str, Any]:
    """Map one successfully committed footprint to the factual SSE contract."""
    org = (
        construction_baseline.orgs.get(event.document.org_id, {})
        if construction_baseline is not None
        else {}
    )
    integration_ok = event.integration.status == "SUCCESS"
    return {
        "event_id": f"document-{event.document.id}",
        "committed_at": committed_at.isoformat(),
        "business_type": "integration_completed",
        "increments": {
            "documents": 1,
            "vouchers": 1,
            "integrations": 1,
        },
        "unit_id": event.document.org_id,
        "unit_name": org.get("name"),
        "province": org.get("region"),
        "batch_name": f"第{org.get('batch_id')}批" if org.get("batch_id") else None,
        "story_title": f"{event.document.type}完成业务入账",
        "story_desc": (
            f"{event.document.doc_no} → {event.voucher.voucher_no} · "
            f"集成{'成功' if integration_ok else '失败'}"
        ),
        "amount": str(event.document.amount),
        "badge_tone": "success" if integration_ok else "danger",
    }


def build_approval_projection_record(
    construction_baseline: Any,
    batch: ApprovalFlowBatch,
    committed_at: datetime,
) -> Optional[Dict[str, Any]]:
    """Publish factual aggregate increments for one committed staged-flow batch."""
    increments = batch.increment_counts
    if not any(increments.values()):
        return None
    first_doc = batch.submissions[0] if batch.submissions else None
    first_source = next(iter(batch.source_documents.values()), None)
    org_id = first_doc.org_id if first_doc else (first_source.org_id if first_source else None)
    org = (
        construction_baseline.orgs.get(org_id, {})
        if construction_baseline is not None and org_id is not None
        else {}
    )
    event_key = first_doc.id if first_doc else batch.vouchers[0].id
    return {
        "event_id": f"approval-flow-{event_key}",
        "committed_at": committed_at.isoformat(),
        "business_type": "approval_flow_advanced",
        "increments": increments,
        "unit_id": org_id,
        "unit_name": org.get("name"),
        "province": org.get("region"),
        "batch_name": f"第{org.get('batch_id')}批" if org.get("batch_id") else None,
        "story_title": "审批与制证链路推进",
        "story_desc": (
            f"新单 {increments['documents']} · 凭证 {increments['vouchers']} · "
            f"集成 {increments['integrations']}"
        ),
        "amount": str(sum((doc.amount for doc in batch.submissions), 0)),
        "badge_tone": "success",
    }


def restore_evolution_state(
    config: SimulatorRuntimeConfig,
    coordinator: Any,
    fail_closed_mgr: FailClosedManager,
) -> Optional[List[date]]:
    """Restore lifecycle evidence counters after a daemon restart (fail closed on corruption)."""
    path = config.lifecycle_state_path or config.status_file_path.with_name(
        "simulator_lifecycle_state.json"
    )
    if not path.exists() or coordinator is None:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("version") != 1:
            raise RuntimeError("unsupported lifecycle state version")
        advancer = coordinator.advancer
        onboarding_dates = [datetime.fromisoformat(v).date() for v in data.get("onboarding_dates", [])]
        advancer.org_status.update({int(k): str(v) for k, v in data.get("org_status", {}).items()})
        advancer.consecutive_qualified_days.update(
            {int(k): int(v) for k, v in data.get("consecutive_qualified_days", {}).items()}
        )
        advancer.stage_entered_dates.update(
            {int(k): datetime.fromisoformat(v).date() for k, v in data.get("stage_entered_dates", {}).items()}
        )
        advancer.last_qualification_dates.update(
            {
                int(k): datetime.fromisoformat(v).date()
                for k, v in data.get("last_qualification_dates", {}).items()
            }
        )
        for key, raw in data.get("unit_metrics", {}).items():
            oid = int(key)
            metrics = coordinator.unit_metrics.get(oid)
            if metrics is None:
                continue
            for field_name in (
                "current_status",
                "static_rate",
                "opening_rate",
                "dynamic_rate",
                "training_completed",
                "training_pass_rate",
                "interfaces_completed",
                "dual_run_checks_total",
                "dual_run_consistency_rate",
                "dual_run_recent_matches",
                "has_blocking_risk",
            ):
                if field_name in raw:
                    setattr(metrics, field_name, raw[field_name])
            metrics.opening_diff_amount = Decimal(str(raw.get("opening_diff_amount", "0")))
            metrics.tasks_completed = dict(raw.get("tasks_completed", metrics.tasks_completed))
            if raw.get("stage_entered_date"):
                metrics.stage_entered_date = datetime.fromisoformat(raw["stage_entered_date"]).date()
        return onboarding_dates
    except Exception as ex:
        fail_closed_mgr.trip("Lifecycle state is unreadable", {"error": str(ex)})
        raise


def save_evolution_state(
    config: SimulatorRuntimeConfig,
    coordinator: Any,
    onboarding_dates: List[date],
    fail_closed_mgr: FailClosedManager,
) -> bool:
    """Atomically persist lifecycle evidence only after the database commit succeeds."""
    if coordinator is None:
        return True
    advancer = coordinator.advancer
    data = {
        "version": 1,
        "updated_at": datetime.now(HK_TZ).isoformat(),
        "onboarding_dates": [d.isoformat() for d in onboarding_dates],
        "org_status": {str(k): v for k, v in advancer.org_status.items()},
        "consecutive_qualified_days": {str(k): v for k, v in advancer.consecutive_qualified_days.items()},
        "stage_entered_dates": {str(k): v.isoformat() for k, v in advancer.stage_entered_dates.items()},
        "last_qualification_dates": {
            str(k): v.isoformat() for k, v in advancer.last_qualification_dates.items()
        },
        "unit_metrics": {
            str(oid): {
                "current_status": metrics.current_status,
                "stage_entered_date": metrics.stage_entered_date.isoformat(),
                "static_rate": metrics.static_rate,
                "opening_rate": metrics.opening_rate,
                "opening_diff_amount": str(metrics.opening_diff_amount),
                "dynamic_rate": metrics.dynamic_rate,
                "tasks_completed": metrics.tasks_completed,
                "training_completed": metrics.training_completed,
                "training_pass_rate": metrics.training_pass_rate,
                "interfaces_completed": metrics.interfaces_completed,
                "dual_run_checks_total": metrics.dual_run_checks_total,
                "dual_run_consistency_rate": metrics.dual_run_consistency_rate,
                "dual_run_recent_matches": metrics.dual_run_recent_matches,
                "has_blocking_risk": metrics.has_blocking_risk,
            }
            for oid, metrics in coordinator.unit_metrics.items()
        },
    }
    path = config.lifecycle_state_path or config.status_file_path.with_name(
        "simulator_lifecycle_state.json"
    )
    tmp_path = path.with_name(f".tmp_{path.name}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        tmp_path.replace(path)
        return True
    except Exception as ex:
        fail_closed_mgr.trip("Lifecycle restart state could not be persisted", {"error": str(ex)})
        return False
    finally:
        if tmp_path.exists():
            with suppress(OSError):
                tmp_path.unlink()


def save_runtime_status(
    config: SimulatorRuntimeConfig,
    fail_closed_mgr: FailClosedManager,
    fuse: RateLimitFuse,
    start_time: float,
    consecutive_failures: int,
    last_status: str,
    intensity: float,
    now: datetime,
    last_error: Optional[str],
) -> None:
    """Persist structured service heartbeat status to JSON file using atomic tempfile swap."""
    tmp_path = None
    try:
        target_path = config.status_file_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if fail_closed_mgr.is_tripped():
            service_status = "HALTED"
        elif last_status == "SUCCESS":
            service_status = "RUNNING"
        elif last_status == "DRY_RUN":
            service_status = "DISABLED"
        else:
            service_status = "DEGRADED"
        status_data = {
            "service": "mod-simulator",
            "status": service_status,
            "last_cycle_status": last_status,
            "timestamp": now.isoformat(),
            "intensity": round(intensity, 4),
            "uptime_seconds": round(time.time() - start_time, 1),
            "consecutive_failures": consecutive_failures,
            "fail_closed_tripped": fail_closed_mgr.is_tripped(),
            "fuse_metrics": fuse.get_metrics(),
            "last_error": last_error,
        }
        tmp_path = target_path.with_name(f".tmp_{target_path.name}")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(status_data, f, ensure_ascii=False, indent=2)

        tmp_path.replace(target_path)
        with suppress(OSError):
            target_path.chmod(0o644)
    except Exception as ex:
        logger.warning(f"Could not persist runtime status: {ex}")
    finally:
        if tmp_path and tmp_path.exists():
            with suppress(OSError):
                tmp_path.unlink()
