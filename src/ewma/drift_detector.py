"""EWMA drift detection for blood fridge temperature monitoring.

Detects temperature drift patterns and triggers graded alerts
(normal/attention/warning/danger) based on deviation magnitude and trend.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from .baseline import EwmaStats


@dataclass
class DriftDirection:
    """Drift direction analysis result."""
    direction: str  # "rising", "falling", "stable"
    consecutive_count: int  # Number of consecutive points in same direction
    avg_rate_per_hour: float  # Average temperature change rate (°C/hour)


class AlertLevel:
    """Alert level constants matching Chinese hospital blood bank standards."""
    NORMAL = "normal"        # Green - within control limits
    ATTENTION = "attention"  # Yellow - deviation > 1 sigma but within limits
    WARNING = "warning"      # Orange - deviation > 2 sigma or trend detected
    DANGER = "danger"        # Red - deviation > 3 sigma or ETA < 2 hours


class DriftDetector:
    """Detects temperature drift patterns and triggers graded alerts.

    Monitors for:
    - Continuous deviations in the same direction (3+ consecutive points)
    - Trend probability based on EWMA drift rate
    - Alert level escalation based on deviation magnitude and trend
    """

    # Minimum consecutive points to confirm a trend
    TREND_CONFIRMATION_COUNT = 3

    # Sigma thresholds for alert levels
    SIGMA_THRESHOLDS = {
        AlertLevel.NORMAL: 1.0,      # |deviation| <= 1 sigma
        AlertLevel.ATTENTION: 1.5,   # 1 < |deviation| <= 1.5 sigma
        AlertLevel.WARNING: 2.0,     # 1.5 < |deviation| <= 2 sigma
        AlertLevel.DANGER: 3.0,      # |deviation| > 3 sigma
    }

    def __init__(self, baseline_stats: Dict[int, EwmaStats]):
        """Initialize drift detector.

        Args:
            baseline_stats: Dict mapping fridge_id to EwmaStats with baseline parameters
        """
        self.baseline_stats = baseline_stats
        # Track drift state per fridge
        self._drift_states: Dict[int, Dict] = {}

    def _get_or_init_drift_state(self, fridge_id: int) -> Dict:
        """Get or initialize drift state for a fridge."""
        if fridge_id not in self._drift_states:
            self._drift_states[fridge_id] = {
                "trend_direction": None,  # "rising", "falling", None
                "consecutive_count": 0,
                "last_ewma": None,
                "trend_ewma_values": [],  # Last N EWMA values for trend calc
            }
        return self._drift_states[fridge_id]

    def _update_drift_state(self, fridge_id: int, current_ewma: float,
                            timestamp: datetime) -> None:
        """Update drift tracking state for a fridge."""
        state = self._get_or_init_drift_state(fridge_id)
        last_ewma = state["last_ewma"]

        if last_ewma is not None:
            delta = current_ewma - last_ewma

            # Determine direction
            if abs(delta) < 0.01:  # Within noise threshold
                direction = state["trend_direction"]
                state["consecutive_count"] = 0
            elif delta > 0:
                direction = "rising"
            else:
                direction = "falling"

            # Check if same direction as previous
            if direction == state["trend_direction"]:
                state["consecutive_count"] += 1
            else:
                state["consecutive_count"] = 1
                state["trend_direction"] = direction

            # Keep track of EWMA values for rate calculation
            state["trend_ewma_values"].append((timestamp, current_ewma))
            if len(state["trend_ewma_values"]) > 10:
                state["trend_ewma_values"].pop(0)

        state["last_ewma"] = current_ewma

    def get_drift_direction(self, fridge_id: int) -> DriftDirection:
        """Get the current drift direction for a fridge.

        Args:
            fridge_id: ID of the fridge

        Returns:
            DriftDirection with direction, consecutive count, and rate
        """
        state = self._get_or_init_drift_state(fridge_id)

        # Calculate average rate from trend history
        rate = 0.0
        if len(state["trend_ewma_values"]) >= 2:
            (t1, ewma1) = state["trend_ewma_values"][0]
            (t2, ewma2) = state["trend_ewma_values"][-1]
            hours = (t2 - t1).total_seconds() / 3600
            if hours > 0:
                rate = (ewma2 - ewma1) / hours

        return DriftDirection(
            direction=state["trend_direction"] or "stable",
            consecutive_count=state["consecutive_count"],
            avg_rate_per_hour=round(rate, 4)
        )

    def get_alert_level(self, fridge_id: int) -> str:
        """Get the current alert level for a fridge.

        Alert levels based on Chinese hospital blood bank standards:
        - normal: Temperature within control limits, stable
        - attention: Minor deviation detected
        - warning: Significant deviation or confirmed trend
        - danger: Approaching or exceeding dangerous thresholds

        Args:
            fridge_id: ID of the fridge

        Returns:
            Alert level string: "normal", "attention", "warning", "danger"
        """
        stats = self.baseline_stats.get(fridge_id)
        if stats is None:
            return AlertLevel.NORMAL

        # Update drift state with current EWMA
        self._update_drift_state(fridge_id, stats.current_ewma, datetime.now())

        # Get deviation in sigma units
        deviation = abs(stats.get_deviation())
        drift_dir = self.get_drift_direction(fridge_id)

        # Determine alert level based on deviation and trend
        if deviation > self.SIGMA_THRESHOLDS[AlertLevel.DANGER]:
            return AlertLevel.DANGER

        if deviation > self.SIGMA_THRESHOLDS[AlertLevel.WARNING]:
            # Check for trend confirmation
            if drift_dir.consecutive_count >= self.TREND_CONFIRMATION_COUNT:
                return AlertLevel.DANGER
            return AlertLevel.WARNING

        if deviation > self.SIGMA_THRESHOLDS[AlertLevel.ATTENTION]:
            # Check for emerging trend
            if drift_dir.consecutive_count >= self.TREND_CONFIRMATION_COUNT:
                return AlertLevel.WARNING
            return AlertLevel.ATTENTION

        # Check for trend even within normal deviation
        if drift_dir.consecutive_count >= self.TREND_CONFIRMATION_COUNT * 2:
            # Multiple consecutive readings in same direction
            return AlertLevel.ATTENTION

        return AlertLevel.NORMAL

    def get_alert_details(self, fridge_id: int) -> Dict:
        """Get detailed alert information for a fridge.

        Returns:
            Dict with alert_level, deviation, drift_direction, and recommendations
        """
        stats = self.baseline_stats.get(fridge_id)
        if stats is None:
            return {"alert_level": "unknown", "recommendation": "No data available"}

        self._update_drift_state(fridge_id, stats.current_ewma, datetime.now())
        drift_dir = self.get_drift_direction(fridge_id)
        alert_level = self.get_alert_level(fridge_id)

        # Generate recommendation based on alert level
        recommendation = self._get_recommendation(fridge_id, alert_level, drift_dir)

        return {
            "fridge_id": fridge_id,
            "alert_level": alert_level,
            "current_ewma": round(stats.current_ewma, 3),
            "deviation_sigma": round(stats.get_deviation(), 2),
            "control_limits": {
                "lcl": round(stats.lcl, 3),
                "cl": round(stats.center_line, 3),
                "ucl": round(stats.ucl, 3),
            },
            "drift_direction": drift_dir.direction,
            "consecutive_count": drift_dir.consecutive_count,
            "avg_drift_rate_per_hour": drift_dir.avg_rate_per_hour,
            "recommendation": recommendation
        }

    def _get_recommendation(self, fridge_id: int, alert_level: str,
                           drift_dir: DriftDirection) -> str:
        """Generate recommendation based on alert level and drift."""
        if alert_level == AlertLevel.NORMAL:
            return "冰箱运行正常，持续监控"
        elif alert_level == AlertLevel.ATTENTION:
            return f"检测到温度{drift_dir.direction}趋势，建议加强监控频率"
        elif alert_level == AlertLevel.WARNING:
            return f"温度{drift_dir.direction}趋势明显，请检查冰箱门和存储情况"
        elif alert_level == AlertLevel.DANGER:
            return "温度异常！立即检查冰箱，建议转存血袋"
        return "状态未知"

    def check_all_fridges(self) -> Dict[int, str]:
        """Check alert levels for all monitored fridges.

        Returns:
            Dict mapping fridge_id to alert_level
        """
        return {
            fridge_id: self.get_alert_level(fridge_id)
            for fridge_id in self.baseline_stats.keys()
        }

    def get_danger_fridges(self) -> List[int]:
        """Get list of fridge IDs with danger alert level."""
        return [
            fridge_id for fridge_id, level in self.check_all_fridges().items()
            if level == AlertLevel.DANGER
        ]

    def get_warning_fridges(self) -> List[int]:
        """Get list of fridge IDs with warning or higher alert level."""
        warning_levels = {AlertLevel.WARNING, AlertLevel.DANGER}
        return [
            fridge_id for fridge_id, level in self.check_all_fridges().items()
            if level in warning_levels
        ]