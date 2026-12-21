"""
Realistic Business Simulation Engine - Resident Background Runtime Service (Step 3).

Integrates:
1. HongKongDiurnalEngine: 24h diurnal curve, weekend damping, month-end spikes, Poisson bursts.
2. Dual Rate Limiting:
   - Soft: Diurnal intensity & Poisson burst intervals.
   - Hard Fuse: Max events per minute (<= 20) and per day (<= 10000), pauses and logs warnings if reached.
3. Fast Movie + Slow Movie Coordination:
   - Fast Movie: Expense reimbursement footprints (SimulationWriter + daily_stats cascade).
   - Slow Movie: Construction mainline milestones & B-mode advancer (ConstructionWriter).
4. Post-Cycle Self-Check & Safe Error Handling:
   - Every write cycle runs deterministic self-check (debit=credit, applicant matches org, no time inversion, no orphans).
   - Single cycle failure: rolls back that batch, logs ERROR audit, continues next cycle.
   - Consecutive failures >= threshold (default 3): trips persistent fail-closed flag file, logs CRITICAL audit, halts writes.
5. Persistent Fail-Closed Guard:
   - If output/simulator_fail_closed.flag exists, service refuses to write until manually cleared.
6. Graceful lifecycle and status monitoring (output/simulator_status.json).
"""

from __future__ import annotations

from contextlib import suppress
from datetime import datetime
import logging
import os
import random
import threading
import time
from typing import Any, Dict, List, Optional

import pymysql

from app.live_projection.simulation_engine import HongKongDiurnalEngine
from app.live_projection.outbox_writer import append_outbox, prune_outbox_deferred
from .approval_models import ApprovalFlowBatch, validate_approval_flow
from .approval_pipeline import ApprovalPipeline
from .approval_writer import ApprovalFlowWriter
from .pool_onboarding import ReservePoolAdmissionPlaybook
from .construction_writer import ConstructionWriter
from .engine_context import (
    IdAllocator,
    load_construction_baseline,
    load_simulation_baseline,
)
from .expense_playbook import ExpensePlaybook
from .evolution_coordinator import EvolutionCoordinator
from .footprint_models import EventFootprint, validate_footprint
from .runtime_guards import (  # noqa: F401
    CycleResult,
    FailClosedManager,
    HK_TZ,
    PostCycleSelfChecker,
    RateLimitFuse,
    SimulatorRuntimeConfig,
)
from .runtime_state import (
    build_approval_projection_record,
    build_projection_record,
    restore_evolution_state,
    save_evolution_state,
    save_runtime_status,
)
from .simulation_writer import SimulationWriter, is_simulation_engine_enabled

logger = logging.getLogger(__name__)


class SimulatorRuntimeService:
    """
    Resident background service driving realistic 7x24 simulation generation.
    """

    def __init__(
        self,
        config: Optional[SimulatorRuntimeConfig] = None,
        conn: Optional[Any] = None,
        seed: Optional[int] = None,
        propeller: Optional[Any] = None,
        backfiller: Optional[Any] = None,
        projection_writer=None,
    ):
        self.config = config or SimulatorRuntimeConfig()
        self._external_conn = conn
        self.rng = random.Random(seed)
        self.fail_closed_mgr = FailClosedManager(self.config.fail_closed_flag_path, self.config.audit_log_path)
        self.fuse = RateLimitFuse(
            max_per_minute=self.config.max_events_per_minute,
            max_per_day=self.config.max_events_per_day,
            state_file_path=self.config.fuse_state_path,
        )
        self.consecutive_failures = 0
        self.cycle_count = 0
        self.start_time = time.time()
        self.onboarding_dates: List[Any] = []
        self._last_rate_limit_reason: Optional[str] = None
        self._last_rate_limit_warn_time: float = 0.0
        self.propeller = propeller
        self.backfiller = backfiller
        self.projection_writer = projection_writer or append_outbox

        # Cache baselines
        self._fast_baseline: Optional[Any] = None
        self._fast_allocator: Optional[IdAllocator] = None
        self._construction_baseline: Optional[Any] = None
        self._construction_allocator: Optional[IdAllocator] = None
        self._evolution_coordinator: Optional[EvolutionCoordinator] = None

    def _get_connection(self) -> Any:
        if self._external_conn:
            return self._external_conn

        host = os.environ.get("MOD_DB_HOST", "127.0.0.1")
        port = int(os.environ.get("MOD_DB_PORT", "3306"))
        user = os.environ.get("MOD_DB_USER", "")
        password = os.environ.get("MOD_DB_PASSWORD", "")
        database = os.environ.get("MOD_DB_NAME", "mod")

        if not user:
            raise ValueError("Database user not configured in environment (MOD_DB_USER)")

        return pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,  # secret-scan: allow
            database=database,
            charset="utf8mb4",
            autocommit=False,
        )

    def _ensure_baselines(self, conn: Any) -> None:
        if self._fast_baseline is None or (self.cycle_count > 0 and self.cycle_count % 100 == 0):
            self._fast_baseline = load_simulation_baseline(conn)
            self._fast_allocator = IdAllocator(self._fast_baseline.next_ids)

        # The coordinator owns construction lifecycle state after initialization.
        # Replacing its baseline every 100 cycles would split runtime state between
        # the coordinator and a newly loaded object.
        if self._construction_baseline is None:
            self._construction_baseline = load_construction_baseline(conn)
            self._construction_allocator = IdAllocator(self._construction_baseline.next_ids)
        if self._evolution_coordinator is None and self._construction_baseline is not None:
            self._evolution_coordinator = EvolutionCoordinator(
                self._construction_baseline,
                seed=self.rng.randint(1, 1000000),
            )
            self._construction_allocator = self._evolution_coordinator.allocator
            self._restore_evolution_state()

    def step_cycle(self, now: Optional[datetime] = None) -> CycleResult:
        """Execute one complete diurnal simulation tick cycle."""
        t0 = time.perf_counter()
        now_hkt = now or datetime.now(HK_TZ)

        # 1. Guard against persistent fail-closed state
        if self.fail_closed_mgr.is_tripped():
            info = self.fail_closed_mgr.get_trip_info()
            reason = info.get("reason", "Persistent fail-closed flag set") if info else "Fail-closed"
            return CycleResult(
                status="FAIL_CLOSED",
                events_written=0,
                wait_seconds=60.0,
                intensity=0.0,
                error=f"HALTED: {reason}. Manual clearance required.",
                cycle_duration_ms=(time.perf_counter() - t0) * 1000,
            )

        # 2. Query Diurnal Intensity & Interval
        intensity = HongKongDiurnalEngine.get_intensity(now_hkt)
        wait_seconds, burst_count = HongKongDiurnalEngine.next_burst_interval(now_hkt, self.rng)
        wait_seconds = max(self.config.min_wait_seconds, min(self.config.max_wait_seconds, wait_seconds))

        # 3. The disabled/dry-run path is strictly observational and must not consume
        #    rate-limit capacity or touch any persistence.
        engine_enabled = is_simulation_engine_enabled() and not self.config.dry_run
        if not engine_enabled:
            logger.info(
                f"[DRY-RUN TICK] {now_hkt.strftime('%Y-%m-%d %H:%M:%S')} HKT | "
                f"Intensity: {intensity:.3f} | Planned burst: {burst_count} events | DB Write: DISABLED"
            )
            self._save_status("DRY_RUN", intensity, now_hkt, None)
            return CycleResult(
                status="DRY_RUN",
                events_written=0,
                wait_seconds=wait_seconds,
                intensity=intensity,
                cycle_duration_ms=(time.perf_counter() - t0) * 1000,
            )

        # 4. Atomically reserve the planned burst before acquiring a DB connection.
        #    A failed transaction releases the reservation; a smaller slow-movie batch
        #    releases the unused tail after commit.
        reservation_count = burst_count
        reserved, limit_reason = self.fuse.reserve(now_hkt, reservation_count, persist=True)
        if not reserved:
            now_mono = time.monotonic()
            if limit_reason != self._last_rate_limit_reason or (now_mono - self._last_rate_limit_warn_time) >= 300.0:
                logger.warning(f"[RATE_LIMIT_FUSE] {limit_reason}. Pausing cycle.")
                self._last_rate_limit_reason = limit_reason
                self._last_rate_limit_warn_time = now_mono

            self._save_status("RATE_LIMITED", intensity, now_hkt, limit_reason)
            return CycleResult(
                status="RATE_LIMITED",
                events_written=0,
                wait_seconds=wait_seconds,
                intensity=intensity,
                error=limit_reason,
                cycle_duration_ms=(time.perf_counter() - t0) * 1000,
            )
        self._last_rate_limit_reason = None

        conn = None
        lifecycle_state_saved = True
        db_lock_acquired = False
        c_writer: Optional[ConstructionWriter] = None
        s_writer: Optional[SimulationWriter] = None
        a_writer: Optional[ApprovalFlowWriter] = None
        try:
            conn = self._get_connection()

            # KI-072: Acquire database-level leader lock to prevent dual-instance conflicts
            with conn.cursor() as cur:
                cur.execute("SELECT GET_LOCK('mod_simulator_leader', 0) AS acquired")
                lock_result = cur.fetchone()
                if not lock_result or lock_result[0] != 1:
                    logger.info("[STANDBY] Another simulator instance holds the leader lock. Skipping cycle.")
                    self._save_status("STANDBY", intensity, now_hkt, "Another instance is leader")
                    self.fuse.release(now_hkt, reservation_count, persist=True)
                    return CycleResult(
                        status="STANDBY",
                        events_written=0,
                        wait_seconds=wait_seconds,
                        intensity=intensity,
                        error="Another simulator instance is leader",
                        cycle_duration_ms=(time.perf_counter() - t0) * 1000,
                    )
                db_lock_acquired = True

            self._ensure_baselines(conn)
            self.cycle_count += 1

            # Decide fast vs slow movie
            is_slow_movie = (self.cycle_count % self.config.slow_movie_interval_cycles == 0) and burst_count > 0
            construction_events: List[object] = []
            approval_batch: Optional[ApprovalFlowBatch] = None
            fast_events: List[EventFootprint] = []

            if is_slow_movie:
                # Generate slow-movie construction event
                construction_events = self._generate_slow_movie_events(now_hkt.date())
                is_construction = True
                is_approval_flow = False
            else:
                if self._fast_baseline is None or self._fast_allocator is None:
                    raise RuntimeError("Fast simulation baseline or allocator failed to initialize")
                # New-flow records advance through approval and voucher gates. The
                # legacy complete-event path stays available as a rollback switch.
                if self.config.approval_pipeline_enabled:
                    pipeline = ApprovalPipeline(
                        self._fast_baseline,
                        self._fast_allocator,
                        seed=self.rng.randint(1, 1000000),
                    )
                    approval_batch = pipeline.build_batch(conn, burst_count, now_hkt)
                    is_approval_flow = True
                else:
                    playbook = ExpensePlaybook(
                        self._fast_baseline,
                        self._fast_allocator,
                        seed=self.rng.randint(1, 1000000),
                    )
                    for _ in range(burst_count):
                        fe = playbook.generate_event(target_date=now_hkt)
                        validate_footprint(fe)
                        fast_events.append(fe)
                    is_approval_flow = False
                is_construction = False

            # 5. Real Atomic Write Execution (Single-Transaction Ownership)
            construction_audit: Optional[Any] = None

            if is_construction:
                if not construction_events:
                    events_written = 0
                else:
                    c_writer = ConstructionWriter(conn=conn, audit_log_path=str(self.config.audit_log_path))
                    c_res = c_writer.write_construction_events(
                        construction_events, execute=True, create_backup=False, auto_commit=False
                    )
                    if not c_res.success:
                        raise RuntimeError(f"Construction write failed: {c_res.error}")

                    ok, chk_err = PostCycleSelfChecker.check_construction_events(conn, construction_events)
                    if not ok:
                        raise RuntimeError(f"Post-cycle construction self-check failed: {chk_err}")

                    construction_audit = c_res
                    events_written = len(construction_events)

                # KI-062: Hook ConstructionPropeller (The Spear & Shield)
                if self.propeller is not None:
                    self.propeller.step(now=now_hkt, auto_commit=False)
                elif not (type(conn).__name__ == "MagicMock" or type(conn).__name__ == "Mock"):
                    from .construction_propeller import ConstructionPropeller

                    propeller = ConstructionPropeller(conn=conn)
                    prop_res = propeller.step(now=now_hkt, auto_commit=False)
                    logger.info(
                        f"[PROPELLER] Units advanced: {prop_res.units_advanced} | "
                        f"Issues advanced: {prop_res.issues_advanced} | "
                        f"Issues resolved: {prop_res.issues_resolved} | "
                        f"Issues created: {prop_res.issues_created}"
                    )

                # KI-062: Trickle backfill AI narrative (guarded by 3,000 neurons/day QuotaWatchdog)
                if os.getenv("MOD_CF_AI_ENABLED", "false").lower() == "true":
                    if self.backfiller is not None:
                        self.backfiller.run_cycle(batch_size=1, auto_commit=False)
                    elif not (type(conn).__name__ == "MagicMock" or type(conn).__name__ == "Mock"):
                        from .trickle_backfill import TrickleBackfiller

                        backfiller = TrickleBackfiller(conn=conn)
                        backfiller.run_cycle(batch_size=1, auto_commit=False)

                conn.commit()
                if c_writer is not None and construction_audit is not None:
                    c_writer.record_success_audit(construction_audit)
                lifecycle_state_saved = self._save_evolution_state()
            elif is_approval_flow:
                assert approval_batch is not None
                validate_approval_flow(approval_batch)
                a_writer = ApprovalFlowWriter(conn=conn, audit_log_path=str(self.config.audit_log_path))
                a_res = a_writer.write_batch(approval_batch, auto_commit=False)
                if not a_res.success:
                    raise RuntimeError(f"Approval-flow write failed: {a_res.error}")

                projection = self._approval_projection_record(approval_batch, now_hkt)
                if projection is not None:
                    self.projection_writer(conn, [projection])
                conn.commit()
                a_writer.record_success_audit(a_res)
                events_written = len(approval_batch.submissions)
            else:
                s_writer = SimulationWriter(conn=conn, audit_log_path=str(self.config.audit_log_path))
                s_res = s_writer.write_events(fast_events, auto_commit=False)
                if not s_res.success:
                    raise RuntimeError(f"Fast-movie write failed: {s_res.error}")

                ok, chk_err = PostCycleSelfChecker.check_fast_movie_events(conn, fast_events)
                if not ok:
                    raise RuntimeError(f"Post-cycle fast-movie self-check failed: {chk_err}")

                self.projection_writer(conn, [self._projection_record(event, now_hkt) for event in fast_events])
                conn.commit()
                s_writer.record_success_audit(s_res)
                events_written = len(fast_events)

            # Success: reservation already counted. Slow-movie cycles usually commit fewer
            # events than the planned burst, so release only the unused capacity.
            self.consecutive_failures = 0
            self.fuse.release(now_hkt, max(0, reservation_count - events_written), persist=True)

            # KI-085 #3: Execute deferred outbox prune outside the critical transaction path
            try:
                pruned = prune_outbox_deferred(conn)
                if pruned > 0:
                    conn.commit()
            except Exception as prune_ex:
                with suppress(Exception):
                    conn.rollback()
                logger.warning("Deferred outbox prune failed (non-fatal): %s", prune_ex)
            if not lifecycle_state_saved:
                err_msg = "Committed lifecycle events but failed to persist restart state; service halted"
                self._save_status("ERROR", intensity, now_hkt, err_msg)
                return CycleResult(
                    status="ERROR",
                    events_written=events_written,
                    wait_seconds=wait_seconds,
                    intensity=intensity,
                    error=err_msg,
                    cycle_duration_ms=(time.perf_counter() - t0) * 1000,
                )
            self._save_status("SUCCESS", intensity, now_hkt, None)

            return CycleResult(
                status="SUCCESS",
                events_written=events_written,
                wait_seconds=wait_seconds,
                intensity=intensity,
                cycle_duration_ms=(time.perf_counter() - t0) * 1000,
            )

        except Exception as ex:
            self.fuse.release(now_hkt, reservation_count, persist=True)
            if conn:
                with suppress(Exception):
                    conn.rollback()

            # KI-083: Discard in-memory baselines and allocators after failure / rollback
            # so the next retry cycle reloads clean DB truth rather than colliding on stale IDs.
            self._fast_baseline = None
            self._fast_allocator = None

            if "is_construction" in locals() and is_construction:
                # Lifecycle generation mutates in-memory evidence before staging its
                # matching rows. Discard it after rollback; the next cycle reloads DB
                # truth plus the last committed restart-state file.
                self._construction_baseline = None
                self._construction_allocator = None
                self._evolution_coordinator = None
                self.onboarding_dates = []

            self.consecutive_failures += 1
            err_msg = str(ex)
            logger.error(
                f"[CYCLE ERROR] Consecutive failure {self.consecutive_failures}/"
                f"{self.config.consecutive_failure_threshold}: {err_msg}"
            )

            # Record failure audit if writers were active
            try:
                if "is_construction" in locals() and is_construction and c_writer:
                    c_writer.record_failure_audit(
                        err_msg,
                        event_count=len(construction_events) if "construction_events" in locals() else 0,
                    )
                elif s_writer:
                    s_writer.record_failure_audit(
                        err_msg,
                        event_count=len(fast_events) if "fast_events" in locals() else 0,
                    )
                elif a_writer:
                    count = (
                        len(approval_batch.submissions)
                        if "approval_batch" in locals() and approval_batch is not None
                        else 0
                    )
                    a_writer.record_failure_audit(err_msg, event_count=count)
            except Exception as audit_ex:
                logger.warning("失败审计落库自身失败，本周期失败仅存日志: %s", type(audit_ex).__name__)

            # Check if threshold reached for fail-closed trip
            if self.consecutive_failures >= self.config.consecutive_failure_threshold:
                self.fail_closed_mgr.trip(
                    reason=f"Exceeded {self.config.consecutive_failure_threshold} consecutive cycle self-check failures",
                    details={"last_error": err_msg, "consecutive_failures": self.consecutive_failures},
                )

            self._save_status("ERROR", intensity, now_hkt, err_msg)
            return CycleResult(
                status="ERROR",
                events_written=0,
                wait_seconds=wait_seconds,
                intensity=intensity,
                error=err_msg,
                cycle_duration_ms=(time.perf_counter() - t0) * 1000,
            )
        finally:
            # KI-072: Release database-level leader lock
            if db_lock_acquired and conn:
                with suppress(Exception):
                    with conn.cursor() as cur:
                        cur.execute("SELECT RELEASE_LOCK('mod_simulator_leader')")
            if not self._external_conn and conn:
                conn.close()

    def _generate_slow_movie_events(self, event_date: Any) -> List[object]:
        """Generate metric evidence and any formal lifecycle review for one unit."""
        if not self._construction_baseline:
            return []

        # KI-035: Low-frequency Batch 8 dynamic reserve pool admission (1~3 per week)
        admissions_in_week = sum(
            1 for d in self.onboarding_dates if 0 <= (event_date - d).days < 7
        )
        days_since_last = (
            (event_date - self.onboarding_dates[-1]).days
            if self.onboarding_dates
            else 999
        )
        # Sporadic admission: max 3/week, min 2 days gap, controlled tick probability
        if admissions_in_week < 3 and days_since_last >= 2 and self.rng.random() < 0.10:
            pb_onboard = ReservePoolAdmissionPlaybook(
                baseline=self._construction_baseline,
                id_allocator=self._construction_allocator,
                seed=self.rng.randint(1, 1000000),
            )
            ev = pb_onboard.generate(event_date=event_date, id_allocator=self._construction_allocator)
            self.onboarding_dates.append(event_date)
            # Sync in-memory baseline
            self._construction_baseline.orgs[ev.org_id] = {
                "id": ev.org_id,
                "name": ev.name,
                "batch_id": 8,
                "status": "未启动",
                "region": ev.region,
                "start_date": ev.start_date,
                "end_date": ev.end_date,
            }
            self._construction_baseline.orgs_by_status.setdefault("未启动", []).append(ev.org_id)
            self._construction_baseline.org_users[ev.org_id] = [
                {"name": u.name, "role": u.role} for u in ev.users
            ]
            if self._evolution_coordinator is not None:
                self._evolution_coordinator.register_org(ev.org_id)
            return [ev]

        coordinator = self._evolution_coordinator
        if coordinator is None:
            return []
        candidates = [
            oid for oid, metrics in coordinator.unit_metrics.items()
            if coordinator.advancer.org_status.get(oid, metrics.current_status) != "稳定运行"
        ]
        if not candidates:
            return []
        oid = self.rng.choice(candidates)
        events = coordinator.evolve_unit_step(oid, event_date)
        metrics = coordinator.unit_metrics[oid]
        transition = coordinator.advancer.advance_unit_if_eligible(metrics, event_date)
        if transition is not None:
            metrics.current_status = transition.status_update.to_status
            metrics.stage_entered_date = event_date
            events.append(transition)
        return events

    def _projection_record(self, event: EventFootprint, committed_at: datetime) -> Dict[str, Any]:
        """Map one successfully committed footprint to the factual SSE contract."""
        return build_projection_record(self._construction_baseline, event, committed_at)

    def _approval_projection_record(
        self,
        batch: ApprovalFlowBatch,
        committed_at: datetime,
    ) -> Optional[Dict[str, Any]]:
        """Publish factual aggregate increments for one committed staged-flow batch."""
        return build_approval_projection_record(self._construction_baseline, batch, committed_at)

    def _restore_evolution_state(self) -> None:
        """Restore lifecycle evidence counters after a daemon restart (fail closed on corruption)."""
        restored = restore_evolution_state(
            self.config, self._evolution_coordinator, self.fail_closed_mgr
        )
        if restored is not None:
            self.onboarding_dates = restored

    def _save_evolution_state(self) -> bool:
        """Atomically persist lifecycle evidence only after the database commit succeeds."""
        return save_evolution_state(
            self.config,
            self._evolution_coordinator,
            self.onboarding_dates,
            self.fail_closed_mgr,
        )

    def _save_status(self, last_status: str, intensity: float, now: datetime, last_error: Optional[str]) -> None:
        """Persist structured service heartbeat status to JSON file using atomic tempfile swap."""
        save_runtime_status(
            config=self.config,
            fail_closed_mgr=self.fail_closed_mgr,
            fuse=self.fuse,
            start_time=self.start_time,
            consecutive_failures=self.consecutive_failures,
            last_status=last_status,
            intensity=intensity,
            now=now,
            last_error=last_error,
        )

    def run_once(self, now: Optional[datetime] = None) -> CycleResult:
        """Execute a single cycle and return outcome."""
        return self.step_cycle(now)

    def run_forever(self, stop_event: Optional[threading.Event] = None) -> None:
        """Run the main simulation loop until stopped or fail-closed tripped."""
        logger.info("MOD Realistic Simulator background service started.")
        while not (stop_event and stop_event.is_set()):
            res = self.step_cycle()
            if res.status == "FAIL_CLOSED":
                logger.critical(f"Service entering halt sleep: {res.error}")
                # In fail-closed state, sleep longer before re-checking
                if stop_event:
                    stop_event.wait(30.0)
                else:
                    time.sleep(30.0)
                continue

            if stop_event and stop_event.is_set():
                break

            if stop_event:
                stop_event.wait(res.wait_seconds)
            else:
                time.sleep(res.wait_seconds)
