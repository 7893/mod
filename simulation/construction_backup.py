"""Backup, rotation, and audit trail helpers for ConstructionWriter."""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
import gzip
import json
import logging
import os
from pathlib import Path
import shutil
import time
from typing import Any, Callable, Dict, List, Optional
import uuid

import pymysql.cursors

logger = logging.getLogger(__name__)

ALLOWED_BACKUP_TABLES = frozenset(
    {
        "org_unit",
        "sys_user",
        "construction_task",
        "rollout_batch",
        "rollout_status_snapshot",
        "data_readiness",
        "training",
        "dual_run_result",
        "daily_stats",
    }
)


def rotate_construction_backups(
    backup_dir: Optional[Path],
    max_backups: int = 3,
    retention_days: int = 7,
    max_total_bytes: int = 200 * 1024 * 1024,
) -> None:
    """Enforce 3-fold bounds on backups: copies, retention days, and total directory bytes."""
    if not backup_dir or not backup_dir.exists():
        return

    existing = [
        p
        for p in backup_dir.iterdir()
        if p.is_file()
        and p.name.startswith("construction_backup_")
        and (p.name.endswith(".json") or p.name.endswith(".json.gz"))
    ]
    if not existing:
        return

    existing.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    now_ts = time.time()
    cutoff_ts = now_ts - (retention_days * 86400.0)
    for old_path in list(existing[1:]):
        try:
            if old_path.stat().st_mtime < cutoff_ts:
                old_path.unlink()
                existing.remove(old_path)
                logger.info(f"Rotated expired backup beyond {retention_days} days: {old_path.name}")
        except Exception as ex:
            raise RuntimeError(f"Failed to delete expired backup {old_path}: {ex}") from ex

    if max_backups > 0 and len(existing) > max_backups:
        to_delete = existing[max_backups:]
        for old_path in to_delete:
            if len(existing) <= 1:
                break
            try:
                old_path.unlink()
                existing.remove(old_path)
                logger.info(f"Rotated excess backup beyond {max_backups} copies: {old_path.name}")
            except Exception as ex:
                raise RuntimeError(f"Failed to delete excess backup {old_path}: {ex}") from ex

    if max_total_bytes > 0:
        total_bytes = sum(p.stat().st_size for p in existing)
        while total_bytes > max_total_bytes and len(existing) > 1:
            oldest = existing[-1]
            try:
                oldest.unlink()
                existing.pop()
                logger.info(
                    f"Rotated backup {oldest.name} to enforce max_total_bytes ({max_total_bytes} bytes)"
                )
            except Exception as ex:
                raise RuntimeError(
                    f"Failed to delete backup to enforce capacity limit {oldest}: {ex}"
                ) from ex
            total_bytes = sum(p.stat().st_size for p in existing)

    final_count = len(existing)
    final_bytes = sum(p.stat().st_size for p in existing)
    if max_backups > 0 and final_count > max_backups:
        raise RuntimeError(f"Backup capacity breach: {final_count} copies exceed max_backups {max_backups}")
    if max_total_bytes > 0 and final_bytes > max_total_bytes:
        raise RuntimeError(
            f"Backup capacity breach: {final_bytes} bytes exceed max_total_bytes {max_total_bytes}"
        )


def backup_construction_tables(
    backup_dir: Path,
    get_connection: Callable[[], Any],
    close_connection: bool,
    tables: List[str],
    rotate_fn: Callable[[int, int, int], None],
    compress: bool = True,
    max_backups: Optional[int] = None,
    retention_days: Optional[int] = None,
    max_total_bytes: Optional[int] = None,
    min_free_bytes: Optional[int] = None,
    now: Optional[datetime] = None,
) -> str:
    """Create a safety snapshot backup of target tables before writing."""
    backup_dir.mkdir(parents=True, exist_ok=True)

    if max_backups is None:
        max_backups = int(os.getenv("MOD_BACKUP_MAX_COPIES", "3"))
    if retention_days is None:
        retention_days = int(os.getenv("MOD_BACKUP_RETENTION_DAYS", "7"))
    if max_total_bytes is None:
        max_total_bytes = int(os.getenv("MOD_BACKUP_MAX_TOTAL_BYTES", str(200 * 1024 * 1024)))
    if min_free_bytes is None:
        min_free_bytes = int(os.getenv("MOD_BACKUP_MIN_FREE_BYTES", str(5 * 1024 * 1024 * 1024)))

    usage = shutil.disk_usage(backup_dir)
    if usage.free < min_free_bytes:
        raise RuntimeError(
            f"BLOCKED: Insufficient disk space for backup ({usage.free / (1024**3):.2f} GiB free, "
            f"{min_free_bytes / (1024**3):.2f} GiB required)."
        )

    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    ext = ".json.gz" if compress else ".json"
    filename = f"construction_backup_{timestamp}{ext}"
    backup_path = backup_dir / filename
    temp_path = backup_dir / f".tmp_{filename}"

    conn = get_connection()
    backup_data: Dict[str, List[Dict[str, Any]]] = {}
    try:
        with conn.cursor(pymysql.cursors.DictCursor) as cursor:
            for table in tables:
                if table not in ALLOWED_BACKUP_TABLES:
                    raise ValueError(f"Unauthorized table backup request: {table}")
                cursor.execute(f"SELECT * FROM {table};")  # noqa: S608
                rows = cursor.fetchall()
                serialized_rows = []
                for r in rows:
                    sr = {k: (str(v) if v is not None else None) for k, v in r.items()}
                    serialized_rows.append(sr)
                backup_data[table] = serialized_rows

        if compress:
            with gzip.open(temp_path, "wt", encoding="utf-8") as f:
                json.dump(backup_data, f, ensure_ascii=False)
        else:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(backup_data, f, ensure_ascii=False, indent=2)

        temp_path.replace(backup_path)
        logger.info(f"Backup created successfully: {backup_path}")

        try:
            rotate_fn(max_backups, retention_days, max_total_bytes)
        except Exception as rot_ex:
            if backup_path.exists():
                with suppress(OSError):
                    backup_path.unlink()
            raise RuntimeError(f"Backup rotation enforcement failed (fail-closed): {rot_ex}") from rot_ex

        return str(backup_path)
    finally:
        if temp_path.exists():
            with suppress(OSError):
                temp_path.unlink()
        if close_connection:
            conn.close()


def build_success_audit(result: Any, run_id: Optional[str] = None) -> Dict[str, Any]:
    return {
        "run_id": run_id or f"c_sim_{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now().isoformat(),
        "event_count": getattr(result, "event_count", 0),
        "rows_written": getattr(result, "rows_written", {}),
        "backup_file": getattr(result, "backup_file", None),
        "status": "SUCCESS",
        "duration_ms": getattr(result, "duration_ms", 0.0),
    }


def build_failure_audit(
    error: str,
    event_count: int = 0,
    run_id: Optional[str] = None,
    backup_file: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        "run_id": run_id or f"c_sim_{uuid.uuid4().hex[:12]}",
        "timestamp": datetime.now().isoformat(),
        "event_count": event_count,
        "rows_written": {
            "org_unit": 0,
            "sys_user": 0,
            "rollout_status_snapshot": 0,
            "data_readiness": 0,
            "training": 0,
            "dual_run_result": 0,
            "construction_task": 0,
            "rollout_batch": 0,
            "daily_stats": 0,
        },
        "backup_file": backup_file,
        "status": "FAILED",
        "error": error,
        "duration_ms": 0.0,
    }


def append_audit_record(audit_log_path: Optional[Path], audit: Dict[str, Any]) -> None:
    """Write structured audit record to local JSONL log file."""
    if not audit_log_path:
        return
    try:
        audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(audit_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(audit, ensure_ascii=False) + "\n")
    except Exception as ex:  # noqa: BLE001
        logger.warning(f"Failed to write construction audit log: {ex}")
