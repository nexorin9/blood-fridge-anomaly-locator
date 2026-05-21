"""Python CLI for Blood Fridge Anomaly Locator.

Supports commands:
- query: Query fridge status
- alert: Output current alerts
- locate: Output most likely misplaced blood bags
- predict: Predict temperature drift ETA
"""

import argparse
import json
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional

# Add project root to path for imports
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data.fridge_simulator import FridgeSimulator
from src.data.blood_bag_simulator import BloodBagSimulator
from src.data.joint_simulator import JointSimulator
from src.bayesian.posterior import PosteriorUpdater, BagPosterior
from src.ewma.baseline import EwmaBaseline
from src.ewma.drift_detector import DriftDetector
from src.ewma.predictor import EwmaPredictor


class BloodFridgeCLI:
    """CLI for blood fridge anomaly locator."""

    def __init__(self):
        """Initialize CLI with all subsystems."""
        self.fridge_sim = FridgeSimulator(num_fridges=4, probes_per_fridge=3)
        self.bag_sim = BloodBagSimulator()
        self.joint_sim = JointSimulator(num_fridges=4, bags_per_fridge=5)
        self.posterior_updater = PosteriorUpdater()
        self.ewma_baseline = EwmaBaseline(lambda_=0.3)
        self.drift_detector = DriftDetector(self.ewma_baseline.fridge_stats)
        self.predictor = EwmaPredictor(self.ewma_baseline.fridge_stats, self.drift_detector._drift_states)

        # Build baseline from normal data
        self._build_baseline()

    def _build_baseline(self):
        """Build EWMA baseline from normal data."""
        fridge_readings_dict, bags = self.joint_sim.generate_normal_dataset(hours=48)
        # Convert to format expected by build_baseline: {fridge_id: [(timestamp, temp), ...]}
        normal_data = {}
        for fridge_id, readings in fridge_readings_dict.items():
            normal_data[fridge_id] = [(r.timestamp, r.temperature) for r in readings]
        self.ewma_baseline.build_baseline(normal_data)

    def query_fridge(self, fridge_id: int, output_format: str = "table") -> str:
        """Query status of a specific fridge.

        Args:
            fridge_id: ID of the fridge to query
            output_format: Output format (json/table/text)

        Returns:
            Formatted output string
        """
        stats = self.ewma_baseline.get_stats(fridge_id)
        if stats is None:
            return f"Fridge {fridge_id} not found"

        status = self.ewma_baseline.get_control_status(fridge_id)
        deviation = self.ewma_baseline.get_deviation(fridge_id)
        current_ewma = self.ewma_baseline.get_current_ewma(fridge_id)
        lcl, cl, ucl = self.ewma_baseline.get_control_limits(fridge_id)

        alert_level = self.drift_detector.get_alert_level(fridge_id)
        drift_direction = self.drift_detector.get_drift_direction(fridge_id)

        result = {
            "fridge_id": fridge_id,
            "current_ewma": round(current_ewma, 3),
            "control_limits": {"lcl": round(lcl, 3), "cl": round(cl, 3), "ucl": round(ucl, 3)},
            "deviation_sigma": round(deviation, 2),
            "control_status": status,
            "alert_level": alert_level.value if hasattr(alert_level, 'value') else str(alert_level),
            "drift_direction": drift_direction.direction
        }

        if output_format == "json":
            return json.dumps(result, indent=2, ensure_ascii=False)
        elif output_format == "text":
            lines = [
                f"冰箱 {fridge_id} 状态查询",
                f"{'─' * 40}",
                f"当前 EWMA: {result['current_ewma']}°C",
                f"控制限: LCL={result['control_limits']['lcl']} CL={result['control_limits']['cl']} UCL={result['control_limits']['ucl']}",
                f"偏离: {result['deviation_sigma']} sigma",
                f"状态: {result['control_status']}",
                f"告警级别: {result['alert_level']}",
                f"漂移方向: {result['drift_direction']}"
            ]
            return "\n".join(lines)
        else:  # table
            alert_symbol = self._alert_symbol(alert_level.value if hasattr(alert_level, 'value') else str(alert_level))
            status_symbol = self._status_symbol(status)
            lines = [
                f"{'冰箱ID':<10} {'EWMA':<10} {'状态':<10} {'告警':<10} {'漂移方向':<10}",
                f"{fridge_id:<10} {result['current_ewma']:<10.3f} {status_symbol:<10} {alert_symbol:<10} {result['drift_direction']:<10}"
            ]
            return "\n".join(lines)

    def get_alerts(self, output_format: str = "table") -> str:
        """Get current alerts for all fridges.

        Args:
            output_format: Output format (json/table/text)

        Returns:
            Formatted output string
        """
        alerts = []
        for fridge_id in range(1, 5):
            stats = self.ewma_baseline.get_stats(fridge_id)
            if stats is None:
                continue

            alert_level = self.drift_detector.get_alert_level(fridge_id)
            drift_direction = self.drift_detector.get_drift_direction(fridge_id)
            status = self.ewma_baseline.get_control_status(fridge_id)

            alerts.append({
                "fridge_id": fridge_id,
                "alert_level": alert_level.value if hasattr(alert_level, 'value') else str(alert_level),
                "drift_direction": drift_direction.direction,
                "control_status": status,
                "current_ewma": round(stats.current_ewma, 3)
            })

        if output_format == "json":
            return json.dumps({"alerts": alerts, "count": len(alerts)}, indent=2, ensure_ascii=False)
        elif output_format == "text":
            lines = ["当前告警列表", f"{'─' * 50}"]
            for alert in alerts:
                lines.append(
                    f"冰箱 {alert['fridge_id']}: EWMA={alert['current_ewma']:.3f}°C "
                    f"告警={alert['alert_level']} 漂移={alert['drift_direction']}"
                )
            return "\n".join(lines)
        else:  # table
            lines = [
                f"{'冰箱ID':<10} {'EWMA':<10} {'状态':<10} {'告警级别':<15} {'漂移方向':<10}",
            ]
            for alert in alerts:
                alert_sym = self._alert_symbol(alert['alert_level'])
                status_sym = self._status_symbol(alert['control_status'])
                lines.append(
                    f"{alert['fridge_id']:<10} {alert['current_ewma']:<10.3f} "
                    f"{status_sym:<10} {alert_sym:<15} {alert['drift_direction']:<10}"
                )
            return "\n".join(lines)

    def locate_bags(self, top_n: int = 5, output_format: str = "table") -> str:
        """Locate most likely misplaced blood bags.

        Args:
            top_n: Number of top results to return
            output_format: Output format (json/table/text)

        Returns:
            Formatted output string
        """
        # Generate fresh data with some anomalies for demonstration
        fridge_readings_dict, bags, misplaced_bag_ids = self.joint_sim.generate_anomaly_dataset(hours=24, num_misplaced=2)

        # Build fridge readings from anomaly data - format for posterior updater
        fridge_readings: Dict[int, List] = {fid: fridge_readings_dict.get(fid, []) for fid in range(1, 5)}

        # Get baselines
        baselines = {fid: self.ewma_baseline.get_current_ewma(fid) for fid in range(1, 5)}
        stds = {fid: self.ewma_baseline.get_stats(fid).sigma for fid in range(1, 5) if self.ewma_baseline.get_stats(fid)}

        # Get top N most likely bags
        top_bags = self.posterior_updater.get_most_likely_bags(
            bags, fridge_readings, baselines, stds, top_n=top_n
        )

        if output_format == "json":
            result = {
                "top_bags": [
                    {
                        "bag_id": p.bag_id,
                        "fridge_id": p.fridge_id,
                        "posterior_prob": round(p.posterior_prob, 4),
                        "risk_level": p.risk_level
                    }
                    for p in top_bags
                ]
            }
            return json.dumps(result, indent=2, ensure_ascii=False)
        elif output_format == "text":
            lines = [f"最可能误放的血袋 (Top {top_n})", f"{'─' * 50}"]
            for i, bag in enumerate(top_bags, 1):
                lines.append(
                    f"{i}. 血袋 {bag.bag_id} | 冰箱 {bag.fridge_id} | "
                    f"后验概率 {bag.posterior_prob:.4f} | 风险等级 {bag.risk_level}"
                )
            return "\n".join(lines)
        else:  # table
            lines = [
                f"{'排名':<6} {'血袋ID':<12} {'冰箱ID':<10} {'后验概率':<12} {'风险等级':<10}",
            ]
            for i, bag in enumerate(top_bags, 1):
                risk_sym = self._risk_symbol(bag.risk_level)
                lines.append(
                    f"{i:<6} {bag.bag_id:<12} {bag.fridge_id:<10} "
                    f"{bag.posterior_prob:<12.4f} {risk_sym:<10}"
                )
            return "\n".join(lines)

    def predict_eta(self, fridge_id: int, threshold: float = 6.0, output_format: str = "table") -> str:
        """Predict time until temperature reaches threshold.

        Args:
            fridge_id: ID of the fridge to predict
            threshold: Temperature threshold (Celsius)
            output_format: Output format (json/table/text)

        Returns:
            Formatted output string
        """
        alert_level = self.drift_detector.get_alert_level(fridge_id)
        drift_direction = self.drift_detector.get_drift_direction(fridge_id)

        if drift_direction.direction == "stable":
            return f"冰箱 {fridge_id} 温度稳定，无需预测"

        eta_result = self.predictor.predict(fridge_id)

        result = {
            "fridge_id": fridge_id,
            "threshold": threshold,
            "eta_hours": round(eta_result.eta_hours, 2) if eta_result else None,
            "drift_direction": drift_direction.direction,
            "alert_level": alert_level.value if hasattr(alert_level, 'value') else str(alert_level),
            "warning": "ETA < 2小时 且 告警级别 >= 警告时，触发紧急预警" if (
                eta_result and eta_result.eta_hours < 2 and alert_level.value >= 2
            ) else None
        }

        if output_format == "json":
            return json.dumps(result, indent=2, ensure_ascii=False)
        elif output_format == "text":
            lines = [
                f"冰箱 {fridge_id} 温度预测 (阈值: {threshold}°C)",
                f"{'─' * 40}",
                f"预计到达阈值: {result['eta_hours']} 小时" if result['eta_hours'] else "无法预测",
                f"漂移方向: {result['drift_direction']}",
                f"当前告警级别: {result['alert_level']}",
            ]
            if result['warning']:
                lines.append(f"⚠️ {result['warning']}")
            return "\n".join(lines)
        else:  # table
            eta_str = f"{result['eta_hours']:.2f}h" if result['eta_hours'] else "N/A"
            alert_sym = self._alert_symbol(result['alert_level'])
            lines = [
                f"{'冰箱ID':<10} {'阈值':<10} {'ETA':<12} {'漂移方向':<10} {'告警级别':<10} {'紧急预警':<15}",
                f"{fridge_id:<10} {threshold:<10.1f} {eta_str:<12} "
                f"{result['drift_direction']:<10} {alert_sym:<10} "
                f"{'是 ⚠️' if result['warning'] else '否':<15}"
            ]
            return "\n".join(lines)

    def _alert_symbol(self, level: str) -> str:
        """Map alert level to symbol."""
        symbols = {
            "normal": "🟢 正常",
            "attention": "🟡 注意",
            "warning": "🟠 警告",
            "danger": "🔴 危险"
        }
        return symbols.get(level, level)

    def _status_symbol(self, status: str) -> str:
        """Map control status to symbol."""
        symbols = {
            "normal": "✓ 正常",
            "above_ucl": "↑ 超上限",
            "below_lcl": "↓ 超下限",
            "warning": "⚠ 警告"
        }
        return symbols.get(status, status)

    def _risk_symbol(self, risk: str) -> str:
        """Map risk level to symbol."""
        symbols = {
            "low": "🟢 低",
            "medium": "🟡 中",
            "high": "🟠 高",
            "critical": "🔴 严重"
        }
        return symbols.get(risk, risk)


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description="输血科冰箱温度异常血袋定位预警系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.cli query --fridge-id 1
  python -m src.cli alert
  python -m src.cli locate --top-n 5
  python -m src.cli predict --fridge-id 2 --threshold 6.0
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # query command
    query_parser = subparsers.add_parser("query", help="查询冰箱状态")
    query_parser.add_argument("--fridge-id", type=int, default=1, help="冰箱ID (默认: 1)")
    query_parser.add_argument("--output", choices=["json", "table", "text"], default="table", help="输出格式")

    # alert command
    alert_parser = subparsers.add_parser("alert", help="输出当前所有告警")
    alert_parser.add_argument("--output", choices=["json", "table", "text"], default="table", help="输出格式")

    # locate command
    locate_parser = subparsers.add_parser("locate", help="输出最可能误放的血袋")
    locate_parser.add_argument("--top-n", type=int, default=5, help="返回数量 (默认: 5)")
    locate_parser.add_argument("--output", choices=["json", "table", "text"], default="table", help="输出格式")

    # predict command
    predict_parser = subparsers.add_parser("predict", help="预测温度漂移 ETA")
    predict_parser.add_argument("--fridge-id", type=int, default=1, help="冰箱ID (默认: 1)")
    predict_parser.add_argument("--threshold", type=float, default=6.0, help="温度阈值 (默认: 6.0°C)")
    predict_parser.add_argument("--output", choices=["json", "table", "text"], default="table", help="输出格式")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    cli = BloodFridgeCLI()

    if args.command == "query":
        output = cli.query_fridge(args.fridge_id, args.output)
    elif args.command == "alert":
        output = cli.get_alerts(args.output)
    elif args.command == "locate":
        output = cli.locate_bags(args.top_n, args.output)
    elif args.command == "predict":
        output = cli.predict_eta(args.fridge_id, args.threshold, args.output)
    else:
        parser.print_help()
        sys.exit(0)

    print(output)


if __name__ == "__main__":
    main()