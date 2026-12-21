"""Safety guards, rate-limit fuse, self-check assertions, and config for SimulatorRuntimeService."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from .construction_models import validate_construction_event
from .footprint_models import EventFootprint

logger = logging.getLogger(__name__)
HK_TZ = ZoneInfo("Asia/Hong_Kong")


@dataclass
class SimulatorRuntimeConfig:
    """Configuration for simulation runtime service."""

    max_events_per_minute: int = 20
    max_events_per_day: int = 10000
    consecutive_failure_threshold: int = 3
    fail_closed_flag_path: Path = field(default_factory=lambda: Path("output/simulator_fail_closed.flag"))
    fuse_state_path: Path = field(default_factory=lambda: Path("output/simulator_fuse_state.json"))
    status_file_path: Path = field(default_factory=lambda: Path("output/simulator_status.json"))
    audit_log_path: Path = field(default_factory=lambda: Path("output/simulation_audit.log"))
    lifecycle_state_path: Optional[Path] = None
    slow_movie_interval_cycles: int = 6
    min_wait_seconds: float = 2.5
    max_wait_seconds: float = 90.0
    dry_run: bool = False
    approval_pipeline_enabled: bool = False


class FailClosedManager:
    """Manages persistent fail-closed flag file on disk."""

    def __init__(self, flag_path: Path, audit_log_path: Path):
        self.flag_path = flag_path
        self.audit_log_path = audit_log_path

    def is_tripped(self) -> bool:
        return self.flag_path.exists()

    def trip(self, reason: str, details: Optional[Dict[str, Any]] = None) -> None:
        self.flag_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "tripped": True,
            "timestamp": datetime.now(HK_TZ).isoformat(),
            "reason": reason,
            "details": details or {},
            "status": "HALTED",
        }
        with open(self.flag_path, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)

        logger.critical(f"[FAIL-CLOSED TRIPPED] {reason}")
        self._record_critical_audit(reason, details)

    def clear(self) -> bool:
        if self.flag_path.exists():
            try:
                self.flag_path.unlink()
                logger.info("[FAIL-CLOSED CLEARED] Flag removed by operator.")
                return True
            except Exception as ex:
                logger.error(f"Failed to clear fail-closed flag: {ex}")
                return False
        return False

    def get_trip_info(self) -> Optional[Dict[str, Any]]:
        if not self.flag_path.exists():
            return None
        try:
            with open(self.flag_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"tripped": True, "reason": "Unreadable flag file"}

    def _record_critical_audit(self, reason: str, details: Optional[Dict[str, Any]]) -> None:
        try:
            self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            entry = {
                "timestamp": datetime.now(HK_TZ).isoformat(),
                "level": "CRITICAL",
                "action": "FAIL_CLOSED_TRIPPED",
                "reason": reason,
                "details": details or {},
            }
            with open(self.audit_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as ex:
            logger.warning(f"Could not record critical audit: {ex}")


class RateLimitFuse:
    """Minute/day hard caps with an atomic, cross-process reservation ledger."""

    def __init__(
        self,
        max_per_minute: int = 20,
        max_per_day: int = 10000,
        state_file_path: Optional[Path] = None,
    ):
        self.max_per_minute = max_per_minute
        self.max_per_day = max_per_day
        self.state_file_path = Path(state_file_path) if state_file_path else None
        self._current_minute = ""
        self._minute_count = 0
        self._current_day = ""
        self._day_count = 0
        self._corruption_error: Optional[str] = None
        self._mutex = threading.Lock()
        self._lock_file_path = (
            self.state_file_path.with_suffix(".lock") if self.state_file_path else None
        )
        self._init_persisted_state()

    def _init_persisted_state(self) -> None:
        if not self.state_file_path or not self.state_file_path.exists():
            return
        try:
            with open(self.state_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or "business_date" not in data or "day_count" not in data:
                raise RuntimeError(f"Invalid schema in rate limit state file: {self.state_file_path}")
            self._current_day = str(data["business_date"])
            self._day_count = int(data["day_count"])
            self._current_minute = str(data.get("minute_key", ""))
            self._minute_count = int(data.get("minute_count", 0))
        except Exception as ex:
            logger.error(f"Failed to load rate limit state file: {ex}")
            self._corruption_error = f"Corrupted rate limit state file: {ex}"

    def _sync_persisted_state(self, day_key: str) -> None:
        if self._corruption_error:
            raise RuntimeError(self._corruption_error)
        if not self.state_file_path or not self.state_file_path.exists():
            if self._current_day != day_key:
                self._current_day = day_key
                self._day_count = 0
            return

        try:
            with open(self.state_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or "business_date" not in data or "day_count" not in data:
                raise RuntimeError(f"Invalid schema in rate limit state file: {self.state_file_path}")
            file_date = str(data["business_date"])
            if file_date == day_key:
                self._current_day = day_key
                self._day_count = int(data["day_count"])
            elif file_date < day_key:
                self._current_day = day_key
                self._day_count = 0
            else:
                raise RuntimeError(
                    f"Rate limit business date {file_date} is ahead of local date {day_key}"
                )
        except (json.JSONDecodeError, RuntimeError) as ex:
            self._corruption_error = f"Corrupted rate limit state file: {self.state_file_path}: {ex}"
            raise RuntimeError(self._corruption_error) from ex

    def can_produce(self, now: datetime, count: int = 1) -> Tuple[bool, str]:
        if self._corruption_error:
            return False, f"Rate limit state error (fail-closed): {self._corruption_error}"

        now_hkt = now.astimezone(HK_TZ) if now.tzinfo else now.replace(tzinfo=HK_TZ)
        minute_key = now_hkt.strftime("%Y-%m-%d %H:%M")
        day_key = now_hkt.strftime("%Y-%m-%d")

        try:
            self._sync_persisted_state(day_key)
        except Exception as ex:
            return False, f"Rate limit state error (fail-closed): {ex}"

        minute_count = self._minute_count if minute_key == self._current_minute else 0
        day_count = self._day_count if day_key == self._current_day else 0

        if minute_count + count > self.max_per_minute:
            return False, f"Minute hard cap reached ({minute_count}/{self.max_per_minute})"

        if day_count + count > self.max_per_day:
            return False, f"Daily hard cap reached ({day_count}/{self.max_per_day})"

        return True, ""

    def reserve(self, now: datetime, count: int = 1, persist: bool = True) -> Tuple[bool, str]:
        """Atomically reserve capacity before writing a simulation batch."""
        if count < 0:
            return False, "Reservation count cannot be negative"
        now_hkt = now.astimezone(HK_TZ) if now.tzinfo else now.replace(tzinfo=HK_TZ)
        minute_key = now_hkt.strftime("%Y-%m-%d %H:%M")
        day_key = now_hkt.strftime("%Y-%m-%d")

        def reserve_locked() -> Tuple[bool, str]:
            if self._corruption_error:
                return False, f"Rate limit state error (fail-closed): {self._corruption_error}"

            day_count = self._day_count if self._current_day == day_key else 0
            minute_count = self._minute_count if self._current_minute == minute_key else 0
            if self.state_file_path and persist and self.state_file_path.exists():
                try:
                    with open(self.state_file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if not isinstance(data, dict):
                        raise RuntimeError("state is not a JSON object")
                    file_date = str(data.get("business_date", ""))
                    if file_date > day_key:
                        raise RuntimeError(
                            f"business date {file_date} is ahead of local date {day_key}"
                        )
                    if file_date == day_key:
                        day_count = int(data.get("day_count", 0))
                        minute_count = (
                            int(data.get("minute_count", 0))
                            if str(data.get("minute_key", "")) == minute_key
                            else 0
                        )
                    else:
                        day_count = 0
                        minute_count = 0
                except Exception as ex:
                    self._corruption_error = f"Corrupted rate limit state file: {ex}"
                    return False, f"Rate limit state error (fail-closed): {ex}"

            if minute_count + count > self.max_per_minute:
                return False, f"Minute hard cap reached ({minute_count}/{self.max_per_minute})"
            if day_count + count > self.max_per_day:
                return False, f"Daily hard cap reached ({day_count}/{self.max_per_day})"

            self._current_minute = minute_key
            self._minute_count = minute_count + count
            self._current_day = day_key
            self._day_count = day_count + count
            if self.state_file_path and persist:
                self._write_state(now_hkt)
            return True, ""

        with self._mutex:
            if not self.state_file_path or not persist:
                return reserve_locked()
            import fcntl

            self.state_file_path.parent.mkdir(parents=True, exist_ok=True)
            lock_file = self._lock_file_path or self.state_file_path.with_suffix(".lock")
            with open(lock_file, "w") as lock_fd:
                fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX)
                try:
                    return reserve_locked()
                finally:
                    fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)

    def _write_state(self, now_hkt: datetime) -> None:
        if not self.state_file_path:
            return
        state_data = {
            "business_date": self._current_day,
            "day_count": self._day_count,
            "minute_key": self._current_minute,
            "minute_count": self._minute_count,
            "timezone": "Asia/Hong_Kong",
            "updated_at": now_hkt.isoformat(),
        }
        tmp_path = self.state_file_path.with_name(f".tmp_{self.state_file_path.name}")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state_data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        tmp_path.replace(self.state_file_path)
        with suppress(OSError):
            self.state_file_path.chmod(0o644)

    def release(self, now: datetime, count: int, persist: bool = True) -> None:
        """Release a reservation after rollback or when the committed batch was smaller."""
        if count <= 0:
            return
        now_hkt = now.astimezone(HK_TZ) if now.tzinfo else now.replace(tzinfo=HK_TZ)
        minute_key = now_hkt.strftime("%Y-%m-%d %H:%M")
        day_key = now_hkt.strftime("%Y-%m-%d")

        def release_locked() -> None:
            if self.state_file_path and persist and self.state_file_path.exists():
                with open(self.state_file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if str(data.get("business_date", "")) != day_key:
                    return
                self._current_day = day_key
                self._day_count = max(0, int(data.get("day_count", 0)) - count)
                self._current_minute = str(data.get("minute_key", ""))
                current_minute_count = int(data.get("minute_count", 0))
                self._minute_count = (
                    max(0, current_minute_count - count)
                    if self._current_minute == minute_key
                    else current_minute_count
                )
                self._write_state(now_hkt)
                return
            if self._current_day == day_key:
                self._day_count = max(0, self._day_count - count)
            if self._current_minute == minute_key:
                self._minute_count = max(0, self._minute_count - count)

        with self._mutex:
            if not self.state_file_path or not persist:
                release_locked()
                return
            import fcntl

            lock_file = self._lock_file_path or self.state_file_path.with_suffix(".lock")
            with open(lock_file, "w") as lock_fd:
                fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX)
                try:
                    release_locked()
                finally:
                    fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)

    def record(self, now: datetime, count: int = 1, persist: bool = True) -> None:
        ok, reason = self.reserve(now, count=count, persist=persist)
        if not ok:
            raise RuntimeError(reason)

    def get_metrics(self) -> Dict[str, Any]:
        return {
            "minute_count": self._minute_count,
            "max_per_minute": self.max_per_minute,
            "day_count": self._day_count,
            "max_per_day": self.max_per_day,
            "business_date": self._current_day,
        }


class PostCycleSelfChecker:
    """In-transaction or post-commit self-check assertions verifying zero regressions."""

    @staticmethod
    def check_fast_movie_events(conn: Any, events: List[EventFootprint]) -> Tuple[bool, str]:
        for ev in events:
            line_sum = sum(line.amount for line in ev.document.lines)
            if line_sum != ev.document.amount:
                return False, f"Line sum mismatch for doc {ev.document.id}: {line_sum} != {ev.document.amount}"

            total_debit = sum(vl.debit for vl in ev.voucher.lines)
            total_credit = sum(vl.credit for vl in ev.voucher.lines)
            if total_debit != total_credit or total_debit != ev.document.amount:
                return False, f"Voucher lines unbalanced for doc {ev.document.id}: D={total_debit}, C={total_credit}"

            if ev.document.approve_time is not None and ev.document.approve_time < ev.document.submit_time:
                return False, f"Time inversion for doc {ev.document.id}: approve < submit"

            if conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT COUNT(*) FROM sys_user WHERE org_id = %s AND name = %s;",
                        (ev.document.org_id, ev.document.applicant),
                    )
                    if cur.fetchone()[0] == 0:
                        return False, f"Applicant {ev.document.applicant} not found in org {ev.document.org_id}"

        return True, ""

    @staticmethod
    def check_construction_events(conn: Any, events: List[object]) -> Tuple[bool, str]:
        for ev in events:
            try:
                validate_construction_event(ev)
            except Exception as ex:
                return False, f"Construction event validation error: {ex}"
        return True, ""


@dataclass
class CycleResult:
    """Outcome of a single runtime loop cycle."""

    status: str  # "SUCCESS", "RATE_LIMITED", "DRY_RUN", "FAIL_CLOSED", "ERROR"
    events_written: int = 0
    wait_seconds: float = 10.0
    intensity: float = 1.0
    error: Optional[str] = None
    cycle_duration_ms: float = 0.0
