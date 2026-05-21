"""Locator report generation for blood fridge anomaly detection.

Generates formatted reports combining Bayesian localization results,
EWMA alert status, and LLM relocation suggestions.
"""

import json
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Dict, Any, Optional

from src.bayesian.posterior import BagPosterior
from src.ewma.drift_detector import DriftDetector, AlertLevel
from src.llm.generator import LLMRelocationGenerator


@dataclass
class ReportHeader:
    """Report metadata."""
    report_id: str
    generated_at: datetime
    system_status: str  # "normal", "degraded", "alert"


@dataclass
class AlertSummary:
    """Summary of alerts across all fridges."""
    total_fridges: int
    normal_count: int
    attention_count: int
    warning_count: int
    danger_count: int
    danger_fridge_ids: List[int]


@dataclass
class LocatorReport:
    """Complete locator report combining all analysis results."""
    header: ReportHeader
    alert_summary: AlertSummary
    posterior_results: List[BagPosterior]
    relocation_suggestions: str
    raw_data: Dict[str, Any]

    def to_json(self) -> str:
        """Export report as JSON string."""
        data = {
            "header": {
                "report_id": self.header.report_id,
                "generated_at": self.header.generated_at.isoformat(),
                "system_status": self.header.system_status
            },
            "alert_summary": asdict(self.alert_summary),
            "posterior_results": [
                {
                    "bag_id": p.bag_id,
                    "fridge_id": p.fridge_id,
                    "posterior_prob": round(p.posterior_prob, 4),
                    "prior_prob": round(p.prior_prob, 4),
                    "likelihood": round(p.likelihood, 4),
                    "risk_level": p.risk_level
                }
                for p in self.posterior_results
            ],
            "relocation_suggestions": self.relocation_suggestions
        }
        return json.dumps(data, ensure_ascii=False, indent=2)

    def to_html(self) -> str:
        """Export report as HTML page."""
        # Color map for risk levels
        risk_colors = {
            "critical": "#dc2626",
            "high": "#ea580c",
            "medium": "#ca8a04",
            "low": "#16a34a"
        }
        alert_colors = {
            "normal": "#16a34a",
            "attention": "#ca8a04",
            "warning": "#ea580c",
            "danger": "#dc2626"
        }

        # Build posterior rows
        posterior_rows = ""
        for p in self.posterior_results:
            color = risk_colors.get(p.risk_level, "#666")
            prob_pct = f"{p.posterior_prob * 100:.1f}%"
            posterior_rows += f"""
            <tr>
                <td>{p.bag_id}</td>
                <td>冰箱{p.fridge_id}</td>
                <td style="color: {color}; font-weight: bold;">{prob_pct}</td>
                <td>{p.risk_level.upper()}</td>
            </tr>"""

        # Alert summary
        alert_status = "正常" if self.alert_summary.danger_count == 0 else "告警"
        alert_color = alert_colors.get(
            "danger" if self.alert_summary.danger_count > 0 else
            "warning" if self.alert_summary.warning_count > 0 else
            "attention" if self.alert_summary.attention_count > 0 else "normal",
            "#16a34a"
        )

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>输血科冰箱温度异常血袋定位报告</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
               margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white;
                      padding: 30px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
        h1 {{ color: #1a1a1a; border-bottom: 2px solid #0066cc; padding-bottom: 10px; }}
        .alert-box {{ padding: 15px 20px; border-radius: 6px; margin: 20px 0;
                      background: #f0f9ff; border-left: 4px solid {alert_color}; }}
        .alert-box.danger {{ background: #fef2f2; border-left-color: #dc2626; }}
        .status {{ display: inline-block; padding: 4px 12px; border-radius: 4px;
                   color: white; font-weight: bold; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #e5e5e5; }}
        th {{ background: #f8fafc; font-weight: 600; color: #374151; }}
        .meta {{ color: #6b7280; font-size: 14px; margin-top: 20px; }}
        .suggestions {{ background: #fafafa; padding: 15px; border-radius: 6px;
                        white-space: pre-wrap; line-height: 1.6; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🩸 输血科冰箱温度异常血袋定位报告</h1>

        <div class="alert-box {'danger' if self.alert_summary.danger_count > 0 else ''}">
            <strong>系统状态:</strong>
            <span class="status" style="background: {alert_color};">{alert_status}</span>
            &nbsp;&nbsp;生成时间: {self.header.generated_at.strftime('%Y-%m-%d %H:%M:%S')}
        </div>

        <h2>📊 告警概览</h2>
        <table>
            <tr><th>冰箱总数</th><td>{self.alert_summary.total_fridges}</td></tr>
            <tr><th style="color: #16a34a;">正常</th><td>{self.alert_summary.normal_count}</td></tr>
            <tr><th style="color: #ca8a04;">注意</th><td>{self.alert_summary.attention_count}</td></tr>
            <tr><th style="color: #ea580c;">警告</th><td>{self.alert_summary.warning_count}</td></tr>
            <tr><th style="color: #dc2626;">危险</th><td>{self.alert_summary.danger_count}</td></tr>
        </table>
        {f"<p><strong>危险冰箱:</strong> {', '.join(f'冰箱{i}' for i in self.alert_summary.danger_fridge_ids)}</p>" if self.alert_summary.danger_fridge_ids else ""}

        <h2>🔍 血袋定位结果</h2>
        <table>
            <thead>
                <tr><th>血袋ID</th><th>所在冰箱</th><th>后验概率</th><th>风险等级</th></tr>
            </thead>
            <tbody>
                {posterior_rows}
            </tbody>
        </table>

        <h2>📋 调拨建议</h2>
        <div class="suggestions">{self.relocation_suggestions or '无调拨建议（所有冰箱运行正常）'}</div>

        <div class="meta">
            报告ID: {self.header.report_id}<br>
            生成时间: {self.header.generated_at.strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
</body>
</html>"""
        return html


def generate_report(
    posterior_results: List[BagPosterior],
    drift_detector: DriftDetector,
    llm_generator: Optional[LLMRelocationGenerator],
    fridge_ids: List[int],
    include_llm_suggestion: bool = True
) -> LocatorReport:
    """Generate a complete locator report.

    Args:
        posterior_results: Bayesian posterior probability results
        drift_detector: DriftDetector with current fridge status
        llm_generator: Optional LLM generator for relocation suggestions
        fridge_ids: List of fridge IDs to include in report
        include_llm_suggestion: Whether to generate LLM suggestions

    Returns:
        LocatorReport instance
    """
    # Build alert summary
    all_alerts = drift_detector.check_all_fridges()
    alert_counts = {"normal": 0, "attention": 0, "warning": 0, "danger": 0}
    for level in all_alerts.values():
        if level in alert_counts:
            alert_counts[level] += 1

    danger_fridge_ids = [fid for fid, lvl in all_alerts.items() if lvl == AlertLevel.DANGER]
    danger_fridge_ids.sort()

    alert_summary = AlertSummary(
        total_fridges=len(fridge_ids),
        normal_count=alert_counts["normal"],
        attention_count=alert_counts["attention"],
        warning_count=alert_counts["warning"],
        danger_count=alert_counts["danger"],
        danger_fridge_ids=danger_fridge_ids
    )

    # Generate LLM relocation suggestion if available
    relocation_suggestions = ""
    if include_llm_suggestion and llm_generator and posterior_results:
        try:
            relocation_suggestions = llm_generator.generate_suggestion(
                posterior_results, [],  # blood bags info could be passed here
                alert_level=AlertLevel.DANGER if alert_counts["danger"] > 0 else
                           AlertLevel.WARNING if alert_counts["warning"] > 0 else
                           AlertLevel.ATTENTION
            )
        except Exception:
            relocation_suggestions = ""

    # Determine system status
    if alert_counts["danger"] > 0:
        system_status = "alert"
    elif alert_counts["warning"] > 0 or alert_counts["attention"] > 0:
        system_status = "degraded"
    else:
        system_status = "normal"

    # Build report
    report = LocatorReport(
        header=ReportHeader(
            report_id=f"REP-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            generated_at=datetime.now(),
            system_status=system_status
        ),
        alert_summary=alert_summary,
        posterior_results=posterior_results,
        relocation_suggestions=relocation_suggestions,
        raw_data={
            "fridge_alerts": all_alerts,
            "total_posteriors": len(posterior_results)
        }
    )

    return report