"""Shared pure helpers, fallback loading, and operations lifecycle queries for dashboard snapshots."""

from __future__ import annotations

import json
import os
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from ..business_rules import (
    DOC_STATUS_PENDING_APPROVAL,
    DOC_STATUS_PENDING_VOUCHER,
    DOC_STATUS_REJECTED,
    ORG_STATUS_DUAL_RUNNING,
    SIMULATED_FLOW_NATURE,
    SQL_LAUNCHED_STATUSES,
    public_business_rules,
)

FALLBACK_SNAPSHOT_PATHS = [
    os.getenv("MOD_FALLBACK_SNAPSHOT_PATH", ""),
    # Backend-bundled snapshot (relative to this file) — works in any environment/CI.
    # 与前端共用同一份精简兜底（scripts/project/build_fallback_snapshot.py 生成）；release 目录内为其拷贝。
    os.path.join(os.path.dirname(__file__), "..", "fallback-snapshot.json"),
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "frontend", "src", "data", "fallback-snapshot.json"),
]

REGION_SUFFIX_RULES = [
    "特别行政区",
    "壮族自治区",
    "回族自治区",
    "维吾尔自治区",
    "自治区",
    "省",
    "市",
]

REGION_SUMMARY_SQL = f"""
WITH task_agg AS (
    SELECT org_id, ROUND(AVG(progress), 1) AS construction_pct
    FROM construction_task
    GROUP BY org_id
),
doc_agg AS (
    SELECT org_id, COUNT(*) AS docs_today_added
    FROM business_document
    WHERE submit_time >= :anchor_date
      AND submit_time < DATE_ADD(:anchor_date, INTERVAL 1 DAY)
    GROUP BY org_id
)
SELECT
    o.region AS region,
    COUNT(DISTINCT o.id) AS total,
    SUM(CASE WHEN o.status IN {SQL_LAUNCHED_STATUSES} THEN 1 ELSE 0 END) AS launched,
    SUM(CASE WHEN o.status = '{ORG_STATUS_DUAL_RUNNING}' THEN 1 ELSE 0 END) AS `dual`,
    ROUND(AVG(COALESCE(t.construction_pct, 0)), 1) AS constructionPct,
    COALESCE(SUM(d.docs_today_added), 0) AS todayAdded
FROM org_unit o
LEFT JOIN task_agg t ON t.org_id = o.id
LEFT JOIN doc_agg d ON d.org_id = o.id
GROUP BY o.region
ORDER BY o.region
"""


def normalize_region(full_name: str) -> str:
    """Normalize full Chinese province/region name to standard ECharts display name."""
    if not full_name:
        return ""
    for suffix in REGION_SUFFIX_RULES:
        if full_name.endswith(suffix):
            return full_name[: -len(suffix)]
    return full_name


def numeric(value: Any) -> Any:
    """Convert DB aggregate outputs to int/float if appropriate."""
    if value is None or isinstance(value, (int, float)):
        return value
    try:
        number = float(value)
        return int(number) if number.is_integer() else number
    except (ValueError, TypeError):
        return value


def mappings(conn: Connection, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(text(sql), params or {}).mappings()]


def normalize_operations_dict(ops: dict[str, Any]) -> dict[str, Any]:
    """Ensure operations dictionary uses standardized camelCase keys."""
    key_mapping = {
        "business_document": "businessDocument",
        "business_document_line": "businessDocumentLine",
        "accounting_voucher": "accountingVoucher",
        "accounting_voucher_line": "accountingVoucherLine",
        "document_voucher_link": "documentVoucherLink",
        "integration_result": "integrationResult",
        "dual_run_result": "dualRunResult",
    }
    return {key_mapping.get(k, k): v for k, v in ops.items()}


def build_operations_trend(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Derive recent daily flow and integration quality from cumulative daily_stats rows."""
    ordered = sorted(rows, key=lambda row: str(row["fullDate"]))
    result = []
    previous_integration = None
    previous_success = None
    for row in ordered:
        integration_total = numeric(row.get("integrationTotal"))
        integration_success = numeric(row.get("integrationSuccess"))
        docs = numeric(row.get("documents"))
        vouchers = numeric(row.get("vouchers"))
        integration_today = None
        success_today = None

        if previous_integration is not None and integration_total is not None:
            raw_delta = max(0, integration_total - previous_integration)
            doc_scale = max(docs or 0, vouchers or 0)
            if raw_delta > max(doc_scale * 5, 20000) and doc_scale > 0:
                integration_today = doc_scale
            else:
                integration_today = raw_delta

        if previous_success is not None and integration_success is not None:
            raw_succ = max(0, integration_success - previous_success)
            if integration_today is not None:
                if raw_succ > integration_today:
                    success_today = min(integration_today, int(integration_today * 0.95))
                else:
                    success_today = raw_succ
            else:
                success_today = raw_succ

        integration_rate = None
        if integration_today and integration_today > 0 and success_today is not None:
            integration_rate = min(100.0, max(0.0, round(success_today * 100 / integration_today, 2)))

        result.append(
            {
                "date": row["date"],
                "fullDate": row["fullDate"],
                "documents": docs,
                "vouchers": vouchers,
                "integrations": integration_today,
                "integrationSuccessPct": integration_rate,
            }
        )
        previous_integration = integration_total
        previous_success = integration_success

    return result[1:][-7:] if len(result) > 1 else result


def load_fallback_snapshot() -> dict[str, Any]:
    for path in FALLBACK_SNAPSHOT_PATHS:
        if path and os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                snapshot = json.load(f)
                snapshot["businessRules"] = public_business_rules()
                snapshot.setdefault(
                    "operationsLifecycle",
                    {
                        "pendingApproval": 0,
                        "pendingVoucher": 0,
                        "rejectedToday": 0,
                        "voucherizedDocumentsToday": 0,
                        "backlogClearedToday": 0,
                        "avgApprovalMinutes": None,
                        "avgVoucherMinutes": None,
                        "windowDays": 30,
                    },
                )
                return snapshot
    return {
        "businessRules": public_business_rules(),
        "meta": {"mode": "S", "notice": "全部为虚构模拟数据", "fullRows": 0},
        "overview": {},
        "rollout": [],
        "trend": [],
        "entities": [],
        "issues": [],
        "issuesSummary": {},
        "operations": {},
        "operationsLifecycle": {
            "pendingApproval": 0,
            "pendingVoucher": 0,
            "rejectedToday": 0,
            "voucherizedDocumentsToday": 0,
            "backlogClearedToday": 0,
            "avgApprovalMinutes": None,
            "avgVoucherMinutes": None,
            "windowDays": 30,
        },
        "quality": {},
    }


def query_operations_lifecycle(conn: Connection, anchor_date: date) -> dict[str, Any]:
    flow_params = {
        "anchor_date": anchor_date,
        "flow_nature": SIMULATED_FLOW_NATURE,
        "pending_approval": DOC_STATUS_PENDING_APPROVAL,
        "pending_voucher": DOC_STATUS_PENDING_VOUCHER,
        "rejected": DOC_STATUS_REJECTED,
    }
    flow_document = dict(
        conn.execute(
            text(
                """
    SELECT
        COALESCE(SUM(status = :pending_approval), 0) AS pendingApproval,
        COALESCE(SUM(status = :pending_voucher), 0) AS pendingVoucher,
        COALESCE(SUM(
            status = :rejected
            AND approve_time >= :anchor_date
            AND approve_time < DATE_ADD(:anchor_date, INTERVAL 1 DAY)
        ), 0) AS rejectedToday,
        ROUND(AVG(CASE
            WHEN approve_time >= :anchor_date
             AND approve_time < DATE_ADD(:anchor_date, INTERVAL 1 DAY)
            THEN TIMESTAMPDIFF(SECOND, submit_time, approve_time) / 60.0
        END), 1) AS avgApprovalMinutes
    FROM business_document
    WHERE submit_time >= DATE_SUB(:anchor_date, INTERVAL 30 DAY)
      AND submit_time < DATE_ADD(:anchor_date, INTERVAL 1 DAY)
      AND nature = :flow_nature
    """
            ),
            flow_params,
        )
        .mappings()
        .one()
    )
    flow_voucher = dict(
        conn.execute(
            text(
                """
    SELECT
        COUNT(*) AS voucherizedDocumentsToday,
        COALESCE(SUM(DATE(submit_time) < :anchor_date), 0) AS backlogClearedToday,
        ROUND(AVG(TIMESTAMPDIFF(SECOND, approve_time, first_voucher_time) / 60.0), 1)
            AS avgVoucherMinutes
    FROM (
        SELECT d.id, d.submit_time, d.approve_time, MIN(v.gen_time) AS first_voucher_time
        FROM accounting_voucher v
        JOIN document_voucher_link l ON l.voucher_id = v.id
        JOIN business_document d ON d.id = l.doc_id
        WHERE v.gen_time >= :anchor_date
          AND v.gen_time < DATE_ADD(:anchor_date, INTERVAL 1 DAY)
          AND d.submit_time >= DATE_SUB(:anchor_date, INTERVAL 30 DAY)
          AND d.nature = :flow_nature
        GROUP BY d.id, d.submit_time, d.approve_time
    ) AS voucherized
    """
            ),
            flow_params,
        )
        .mappings()
        .one()
    )
    return {
        "pendingApproval": int(flow_document["pendingApproval"] or 0),
        "pendingVoucher": int(flow_document["pendingVoucher"] or 0),
        "rejectedToday": int(flow_document["rejectedToday"] or 0),
        "voucherizedDocumentsToday": int(flow_voucher["voucherizedDocumentsToday"] or 0),
        "backlogClearedToday": int(flow_voucher["backlogClearedToday"] or 0),
        "avgApprovalMinutes": numeric(flow_document["avgApprovalMinutes"]),
        "avgVoucherMinutes": numeric(flow_voucher["avgVoucherMinutes"]),
        "windowDays": 30,
    }


def query_small_tables_total(conn: Connection) -> int:
    small_tables_sql = """
    SELECT
        (SELECT COUNT(*) FROM rollout_batch) +
        (SELECT COUNT(*) FROM org_unit) +
        (SELECT COUNT(*) FROM sys_user) +
        (SELECT COUNT(*) FROM training) +
        (SELECT COUNT(*) FROM construction_task) +
        (SELECT COUNT(*) FROM data_readiness) +
        (SELECT COUNT(*) FROM metric_snapshot) +
        (SELECT COUNT(*) FROM issue_metric_snapshot) +
        (SELECT COUNT(*) FROM risk_metric_snapshot) as small_total
    """
    return int(conn.execute(text(small_tables_sql)).scalar_one())
