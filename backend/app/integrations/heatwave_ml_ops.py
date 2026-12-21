"""Write/training/scoring and prediction-table operations for HeatWaveMLAdapter."""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime
from typing import Any, Callable

from sqlalchemy import text
from sqlalchemy.engine import Connection

from .heatwave_sql import (
    FEAT_TABLE_CLASSIFIER,
    FEAT_TABLE_REGRESSION,
    MODEL_CLASSIFIER,
    MODEL_REGRESSION,
    SCORE_TABLE_CLASSIFIER,
    SCORE_TABLE_REGRESSION,
    _DDL_FEAT_CLASSIFIER,
    _DDL_FEAT_REGRESSION,
    _INSERT_FEAT_CLASSIFIER,
    _INSERT_FEAT_REGRESSION,
    _SCORE_CLASSIFIER_SQL,
    _SCORE_REGRESSION_SQL,
    _TRAIN_CLASSIFIER_SQL,
    _TRAIN_REGRESSION_SQL,
)

logger = logging.getLogger(__name__)


def build_feature_tables_op(
    conn: Connection | None,
    write_allowed: bool,
    get_feature_build_sql: Callable[[], dict[str, str]],
    safe_scalar: Callable[[str], Any],
) -> dict[str, Any]:
    if not write_allowed:
        return {
            "status": "plan",
            "message": "plan 模式：以下 SQL 已生成但未执行。需 execute=True 且 MOD_HW_ML_ENABLED=true 才写入。",
            "sql": get_feature_build_sql(),
        }
    if conn is None:
        return {"status": "error", "message": "数据库连接不可用"}

    results: dict[str, Any] = {}
    try:
        conn.execute(text(_DDL_FEAT_REGRESSION))
        conn.execute(text(f"DELETE FROM `{FEAT_TABLE_REGRESSION}`"))
        conn.execute(text(_INSERT_FEAT_REGRESSION))
        reg_count = safe_scalar(f"SELECT COUNT(*) FROM `{FEAT_TABLE_REGRESSION}`")
        results["regression"] = {
            "table": FEAT_TABLE_REGRESSION,
            "status": "built",
            "rows": reg_count,
        }
    except Exception as exc:
        results["regression"] = {
            "table": FEAT_TABLE_REGRESSION,
            "status": "error",
            "message": str(exc),
        }

    try:
        conn.execute(text(_DDL_FEAT_CLASSIFIER))
        conn.execute(text(f"DELETE FROM `{FEAT_TABLE_CLASSIFIER}`"))
        conn.execute(text(_INSERT_FEAT_CLASSIFIER))
        cls_count = safe_scalar(f"SELECT COUNT(*) FROM `{FEAT_TABLE_CLASSIFIER}`")
        results["classifier"] = {
            "table": FEAT_TABLE_CLASSIFIER,
            "status": "built",
            "rows": cls_count,
        }
    except Exception as exc:
        results["classifier"] = {
            "table": FEAT_TABLE_CLASSIFIER,
            "status": "error",
            "message": str(exc),
        }

    return {"status": "done", "results": results}


def train_models_op(
    conn: Connection | None,
    write_allowed: bool,
    get_model_status: Callable[[str], dict[str, Any]],
) -> dict[str, Any]:
    if not write_allowed:
        return {
            "status": "plan",
            "message": "plan 模式：训练 SQL 已生成但未执行。",
            "sql": {
                "regression": _TRAIN_REGRESSION_SQL.strip(),
                "classifier": _TRAIN_CLASSIFIER_SQL.strip(),
            },
        }
    if conn is None:
        return {"status": "error", "message": "数据库连接不可用"}

    results: dict[str, Any] = {}
    for model_name, handle_var, train_sql in [
        (MODEL_REGRESSION, "@regression_model_handle", _TRAIN_REGRESSION_SQL),
        (MODEL_CLASSIFIER, "@classifier_model_handle", _TRAIN_CLASSIFIER_SQL),
    ]:
        try:
            conn.execute(text(f"SET {handle_var} = '{model_name}'"))
            conn.execute(text(train_sql))
            status_after = get_model_status(model_name)
            results[model_name] = {
                "status": "trained",
                "model_status": status_after,
                "trained_at": datetime.now().isoformat(),
            }
        except Exception as exc:
            results[model_name] = {
                "status": "error",
                "message": str(exc),
            }

    return {"status": "done", "results": results}


def run_batch_scoring_op(
    conn: Connection | None,
    write_allowed: bool,
    safe_scalar: Callable[[str], Any],
) -> dict[str, Any]:
    if not write_allowed:
        return {
            "status": "plan",
            "message": "plan 模式：批量评分 SQL 已生成但未执行。",
            "sql": {
                "regression": _SCORE_REGRESSION_SQL.strip(),
                "classifier": _SCORE_CLASSIFIER_SQL.strip(),
            },
        }
    if conn is None:
        return {"status": "error", "message": "数据库连接不可用"}

    results: dict[str, Any] = {}
    for model_name, load_sql, score_sql, score_table in [
        (
            MODEL_REGRESSION,
            f"CALL sys.ML_MODEL_LOAD('{MODEL_REGRESSION}', @regression_model_handle)",
            _SCORE_REGRESSION_SQL,
            SCORE_TABLE_REGRESSION,
        ),
        (
            MODEL_CLASSIFIER,
            f"CALL sys.ML_MODEL_LOAD('{MODEL_CLASSIFIER}', @classifier_model_handle)",
            _SCORE_CLASSIFIER_SQL,
            SCORE_TABLE_CLASSIFIER,
        ),
    ]:
        try:
            conn.execute(text(load_sql))
            conn.execute(text(f"DROP TABLE IF EXISTS `{score_table}`"))
            conn.execute(text(score_sql))
            count = safe_scalar(f"SELECT COUNT(*) FROM `{score_table}`")
            results[model_name] = {
                "status": "scored",
                "score_table": score_table,
                "rows_scored": count,
                "scored_at": datetime.now().isoformat(),
            }
        except Exception as exc:
            results[model_name] = {
                "status": "error",
                "message": str(exc),
            }

    return {"status": "done", "results": results}


def get_predictions_op(
    conn: Connection | None,
    table_exists: Callable[[str], bool],
) -> list[dict[str, Any]]:
    if conn is None:
        return []

    cls_exists = table_exists(SCORE_TABLE_CLASSIFIER)
    reg_exists = table_exists(SCORE_TABLE_REGRESSION)
    predictions: list[dict[str, Any]] = []

    if cls_exists:
        try:
            rows = (
                conn.execute(
                    text(
                        f"""
                        SELECT
                            s.org_id,
                            o.name                           AS org_name,
                            s.Prediction                     AS pred_value,
                            s.ml_results                     AS prediction_json,
                            s.region,
                            s.batch_id,
                            s.construction_pct,
                            s.unresolved_issues,
                            s.high_risk_issues,
                            s.progress_slope_14d,
                            s.stagnant_days,
                            s.training_error_scissors,
                            s.handler_concentration,
                            s.risk_flag                      AS actual_flag
                        FROM `{SCORE_TABLE_CLASSIFIER}` s
                        LEFT JOIN org_unit o ON o.id = s.org_id
                        ORDER BY s.high_risk_issues DESC, s.unresolved_issues DESC
                        LIMIT 200
                        """
                    )
                )
                .mappings()
                .all()
            )

            for r in rows:
                pred_flag = int(r["pred_value"]) if r["pred_value"] is not None else 0
                risk_score = None
                pred_json_raw = r.get("prediction_json")
                if pred_json_raw:
                    try:
                        pj = (
                            json.loads(pred_json_raw) if isinstance(pred_json_raw, str) else pred_json_raw
                        )
                        probs = pj.get("probabilities", {})
                        value = probs.get("1")
                        if value is not None and not isinstance(value, bool):
                            candidate = float(value)
                            if math.isfinite(candidate) and 0 <= candidate <= 1:
                                risk_score = round(candidate, 4)
                    except (ValueError, TypeError, AttributeError):
                        logger.debug("risk probability unavailable (org_id=%s)", r.get("org_id"))

                predictions.append(
                    {
                        "orgId": r["org_id"],
                        "orgName": r.get("org_name") or f"单位 #{r['org_id']}",
                        "model": MODEL_CLASSIFIER,
                        "riskFlag": pred_flag,
                        "riskScore": risk_score,
                        "probabilitySource": "MODEL" if risk_score is not None else "UNAVAILABLE",
                        "predictionPurpose": "synthetic_rule_fit",
                        "region": r.get("region"),
                        "batchId": r.get("batch_id"),
                        "constructionPct": r.get("construction_pct"),
                        "unresolvedIssues": r.get("unresolved_issues"),
                        "highRiskIssues": r.get("high_risk_issues"),
                        "progressSlope14d": r.get("progress_slope_14d"),
                        "stagnantDays": r.get("stagnant_days"),
                        "trainingErrorScissors": r.get("training_error_scissors"),
                        "handlerConcentration": r.get("handler_concentration"),
                        "actualFlag": r.get("actual_flag"),
                    }
                )
        except Exception as ex:
            logger.warning("读取分类模型评分表失败，风险预测返回空: %s", type(ex).__name__)

    if reg_exists:
        try:
            rows = (
                conn.execute(
                    text(
                        f"""
                        SELECT
                            s.org_id,
                            o.name                           AS org_name,
                            s.Prediction                     AS pred_value,
                            s.ml_results                     AS prediction_json,
                            s.region,
                            s.batch_id,
                            s.daily_doc_delta                AS actual_delta
                        FROM `{SCORE_TABLE_REGRESSION}` s
                        LEFT JOIN org_unit o ON o.id = s.org_id
                        ORDER BY s.Prediction DESC
                        LIMIT 100
                        """
                    )
                )
                .mappings()
                .all()
            )

            for r in rows:
                pred_delta = float(r["pred_value"]) if r["pred_value"] is not None else 0.0
                predictions.append(
                    {
                        "orgId": r["org_id"],
                        "orgName": r.get("org_name") or f"单位 #{r['org_id']}",
                        "model": MODEL_REGRESSION,
                        "predictedDocDelta": round(pred_delta, 1),
                        "region": r.get("region"),
                        "batchId": r.get("batch_id"),
                        "actualDocDelta": r.get("actual_delta"),
                    }
                )
        except Exception as ex:
            logger.warning("读取回归模型评分表失败，增量预测返回空: %s", type(ex).__name__)

    return predictions
