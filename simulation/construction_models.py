"""Construction event footprint models and deterministic validation rules.

Defines data structures and deterministic cross-table consistency checks for
the 7 core construction lifecycle events:
1. PoolOnboardingEventFootprint (入池事件)
2. DataReadinessEventFootprint (数据准备事件)
3. TrainingCertificationEventFootprint (培训认证事件)
4. InterfaceDebuggingEventFootprint (接口联调事件)
5. DualRunCheckEventFootprint (双轨核对事件)
6. TransitionReviewEventFootprint (跃迁评审事件)
7. BatchRolloutEventFootprint (批次推进事件)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional

# Lifecycle stage chains (strictly ordered, forward-only) — single source in app.business_rules
from app.business_rules import BATCH_LIFECYCLE_STAGES, ORG_LIFECYCLE_STAGES  # noqa: E402,F401

TASK_TYPES = (
    "基础环境",
    "基础数据",
    "组织权限",
    "期初数据",
    "用户培训",
    "接口联调",
    "双轨验证",
    "上线切换",
)

TASK_STATUSES = ("未开始", "进行中", "已完成")
DUAL_RUN_CHECK_TYPES = ("业务单据金额核对", "凭证借贷汇总核对", "月末科目余额比对")
DUAL_RUN_RESULTS = ("一致", "不一致")
READINESS_OVERALL_STATUSES = ("未收集", "收集中", "校验通过", "已导入")

# 真实财务双轨核对不一致原因专业语料库 (KI-053)
DUAL_RUN_DIFFERENCE_REASONS: Dict[str, List[str]] = {
    "月末科目余额比对": [
        "月末总账外币折算总账结汇截断时差（汇兑损益偏差）",
        "新老系统二级科目挂账科目映射规则不一致",
        "预付账款跨期分摊与待摊费用截断时差",
        "母子公司内部往来账双向抵销时间窗口未对齐",
        "月末计提税费重算时差导致科目余额微差",
    ],
    "凭证借贷汇总核对": [
        "新老系统银行对账单单边暂估调整分录未同步过账",
        "固定资产多级折旧计提四舍五入累计尾差（借贷微差）",
        "增值税多级税率重算分录尾差（借贷不平0.04~0.82元）",
        "跨期收付转借贷科目汇总截断时间窗口不一致",
        "工会经费与职工福利费计提科目归集口径微差",
    ],
    "业务单据金额核对": [
        "采购发票跨期认证结算单据与暂估冲销金额差异",
        "冲销凭证与历史红字发票关联钩稽时间差",
        "跨期差旅报销单据尾数拆分与扣税重算差异",
        "项目工程进度款预留质保金与应付款项账龄折算尾差",
        "合同分期付款单据币种换算小数位截断偏差",
    ],
}


# ---------------------------------------------------------------------------
# Single-table row footprint models
# ---------------------------------------------------------------------------


@dataclass
class ConstructionTaskFootprint:
    """Footprint for construction_task table."""

    id: int
    org_id: int
    name: str
    type: str
    owner: str
    plan_time: date
    actual_time: Optional[date]
    status: str
    progress: int
    update_time: date


@dataclass
class RolloutStatusSnapshotFootprint:
    """Footprint for rollout_status_snapshot table (composite PK: org_id + snapshot_date)."""

    org_id: int
    snapshot_date: date
    status: str


@dataclass
class OrgUnitStatusUpdateFootprint:
    """Footprint for controlled update to org_unit.status."""

    id: int
    from_status: str
    to_status: str
    update_date: date


@dataclass
class RolloutBatchUpdateFootprint:
    """Footprint for rollout_batch status advancement."""

    id: int
    name: str
    start_date: date
    end_date: date
    status: str


@dataclass
class SysUserFootprint:
    """Footprint for sys_user table."""

    id: int
    name: str
    org_id: int
    role: str
    job: str


@dataclass
class DataReadinessRecordFootprint:
    """Footprint for data_readiness table."""

    org_id: int
    batch_id: int
    static_total: int
    static_completed: int
    static_rate: str
    opening_total: int
    opening_completed: int
    opening_rate: str
    opening_diff_amount: Decimal
    dynamic_total: int
    dynamic_completed: int
    dynamic_sync_success: int
    dynamic_sync_fail: int
    dynamic_sync_pending: int
    dynamic_rate: str
    overall_status: str
    last_sync_time: Optional[str] = None


@dataclass
class TrainingRecordFootprint:
    """Footprint for training table."""

    id: int
    org_id: int
    batch_id: int
    type: str
    date: date
    mode: str
    expected: int
    actual: int
    absent: int
    passed: int
    makeup: int
    cert_count: int


@dataclass
class DualRunResultRecordFootprint:
    """Footprint for dual_run_result table."""

    id: int
    org_id: int
    check_type: str
    v1_amount: Decimal
    v2_amount: Decimal
    diff_amount: Decimal
    result: str
    check_date: date
    difference_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# 7 Core Construction Event Footprints
# ---------------------------------------------------------------------------


@dataclass
class PoolOnboardingEventFootprint:
    """Event 1: Org unit onboarding into active construction batch (未启动 -> 准备中)."""

    org_id: int
    batch_id: int
    event_date: date
    status_update: OrgUnitStatusUpdateFootprint
    snapshot: RolloutStatusSnapshotFootprint
    initial_tasks: List[ConstructionTaskFootprint] = field(default_factory=list)


@dataclass
class DataReadinessEventFootprint:
    """Event 2: Data readiness progression & sync."""

    org_id: int
    batch_id: int
    event_date: date
    readiness: DataReadinessRecordFootprint
    associated_task: ConstructionTaskFootprint


@dataclass
class TrainingCertificationEventFootprint:
    """Event 3: User training session and certification record."""

    org_id: int
    batch_id: int
    event_date: date
    training: TrainingRecordFootprint
    associated_task: ConstructionTaskFootprint


@dataclass
class InterfaceDebuggingEventFootprint:
    """Event 4: Interface testing, debugging, and verification."""

    org_id: int
    batch_id: int
    event_date: date
    task: ConstructionTaskFootprint
    interface_name: str
    test_case_count: int
    test_passed_count: int


@dataclass
class DualRunCheckEventFootprint:
    """Event 5: Parallel dual-run comparison between V1 and V2."""

    org_id: int
    batch_id: int
    event_date: date
    dual_run: DualRunResultRecordFootprint
    associated_task: ConstructionTaskFootprint


@dataclass
class TransitionReviewEventFootprint:
    """Event 6: Formal milestone review & lifecycle phase transition."""

    org_id: int
    batch_id: int
    event_date: date
    from_status: str
    to_status: str
    review_notes: str
    status_update: OrgUnitStatusUpdateFootprint
    snapshot: RolloutStatusSnapshotFootprint
    milestone_task: Optional[ConstructionTaskFootprint] = None


@dataclass
class BatchRolloutEventFootprint:
    """Event 7: Rollout batch overall milestone advancement."""

    batch_id: int
    event_date: date
    from_status: str
    to_status: str
    batch_update: RolloutBatchUpdateFootprint
    reason: str


@dataclass
class NewOrgAdmissionFootprint:
    """Event 8 (KI-035): New SOE organization admission into Batch 8 dynamic reserve pool."""

    org_id: int
    name: str
    region: str
    batch_id: int = 8
    status: str = "未启动"
    start_date: date = field(default_factory=date.today)
    end_date: date = field(default_factory=lambda: date.today() + timedelta(days=500))
    users: List[SysUserFootprint] = field(default_factory=list)
    tasks: List[ConstructionTaskFootprint] = field(default_factory=list)
    readiness: Optional[DataReadinessRecordFootprint] = None
    snapshot: Optional[RolloutStatusSnapshotFootprint] = None


# Re-export deterministic validation functions from construction_validators
from .construction_validators import (  # noqa: E402,F401
    _validate_task_common,
    validate_batch_rollout,
    validate_construction_event,
    validate_data_readiness,
    validate_dual_run_check,
    validate_interface_debugging,
    validate_new_org_admission,
    validate_pool_onboarding,
    validate_training_certification,
    validate_transition_review,
)
