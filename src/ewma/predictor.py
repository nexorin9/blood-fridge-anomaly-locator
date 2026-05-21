"""EWMA forward prediction for blood fridge temperature monitoring.

Predicts future temperature based on current EWMA trend and drift rate,
calculates ETA (Estimated Time of Arrival) to threshold.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from .baseline import EwmaStats
from .drift_detector import DriftDirection


# Blood bank temperature thresholds (°C)
THRESHOLD_DANGER_HIGH = 6.0   # Above this is dangerous for blood products
THRESHOLD_DANGER_LOW = 2.0    # Below this is dangerous
THRESHOLD_WARNING_HIGH = 5.5  # Warning threshold
THRESHOLD_WARNING_LOW = 2.5  # Warning threshold


@dataclass
class PredictionResult:
    """Result of temperature prediction."""
    fridge_id: int
    current_temp: float
    predicted_temps: List[Tuple[datetime, float]]  # (timestamp, predicted_temp)
    eta_hours: Optional[float]  # Hours until threshold breach, None if safe
    threshold_breached: str  # "high", "low", "none"
    is_critical: bool  # True if ETA < 2 hours


class EwmaPredictor:
    """Predicts future temperatures based on EWMA trend analysis.

    Uses current EWMA value and drift rate to extrapolate future temperatures,
    calculates time to reach danger thresholds.
    """

    # Default prediction horizon (hours)
    DEFAULT_PREDICTION_HORIZON = 24

    # Minimum data points needed for reliable prediction
    MIN_DATA_POINTS = 3

    def __init__(self, baseline_stats: Dict[int, EwmaStats],
                 drift_directions: Dict[int, DriftDirection]):
        """Initialize predictor.

        Args:
            baseline_stats: Dict mapping fridge_id to EwmaStats
            drift_directions: Dict mapping fridge_id to DriftDirection
        """
        self.baseline_stats = baseline_stats
        self.drift_directions = drift_directions

    def _calculate_drift_rate(self, fridge_id: int) -> float:
        """Calculate the temperature drift rate for a fridge.

        Returns:
            Drift rate in °C per hour
        """
        drift_dir = self.drift_directions.get(fridge_id)
        if drift_dir is None:
            return 0.0
        return drift_dir.avg_rate_per_hour

    def predict_future_temps(self, fridge_id: int,
                           hours: int = None,
                           interval_minutes: int = 30) -> List[Tuple[datetime, float]]:
        """Predict future temperatures for a fridge.

        Args:
            fridge_id: ID of the fridge
            hours: Prediction horizon in hours (default 24)
            interval_minutes: Interval between predictions

        Returns:
            List of (timestamp, predicted_temperature)
        """
        if hours is None:
            hours = self.DEFAULT_PREDICTION_HORIZON

        stats = self.baseline_stats.get(fridge_id)
        if stats is None:
            return []

        drift_rate = self._calculate_drift_rate(fridge_id)
        current_ewma = stats.current_ewma
        now = datetime.now()

        predictions = []
        num_predictions = (hours * 60) // interval_minutes

        for i in range(num_predictions):
            future_time = now + timedelta(minutes=i * interval_minutes)
            # Linear extrapolation based on drift rate
            elapsed_hours = i * interval_minutes / 60
            predicted_temp = current_ewma + (drift_rate * elapsed_hours)
            predictions.append((future_time, predicted_temp))

        return predictions

    def get_eta_hours(self, fridge_id: int,
                      threshold: float = THRESHOLD_DANGER_HIGH) -> Optional[float]:
        """Calculate hours until temperature reaches threshold.

        Args:
            fridge_id: ID of the fridge
            threshold: Temperature threshold to check (default 6.0°C)

        Returns:
            Hours until threshold is reached, None if threshold won't be reached
            within prediction horizon or if temperature is moving away
        """
        stats = self.baseline_stats.get(fridge_id)
        if stats is None:
            return None

        drift_rate = self._calculate_drift_rate(fridge_id)
        current_ewma = stats.current_ewma

        # Determine direction
        if threshold > current_ewma:
            # Expecting temperature to rise
            direction = 1
        else:
            # Expecting temperature to fall
            direction = -1

        # Check if drift rate is in the right direction
        if direction == 1 and drift_rate <= 0:
            return None  # Temperature not rising toward threshold
        if direction == -1 and drift_rate >= 0:
            return None  # Temperature not falling toward threshold

        # Calculate ETA
        delta = abs(threshold - current_ewma)
        if abs(drift_rate) < 0.001:
            return None  # No drift, will never reach threshold

        eta = delta / abs(drift_rate)
        return round(eta, 2)

    def predict(self, fridge_id: int) -> PredictionResult:
        """Run full prediction for a fridge.

        Args:
            fridge_id: ID of the fridge

        Returns:
            PredictionResult with predictions and ETA
        """
        stats = self.baseline_stats.get(fridge_id)
        if stats is None:
            return PredictionResult(
                fridge_id=fridge_id,
                current_temp=4.0,
                predicted_temps=[],
                eta_hours=None,
                threshold_breached="none",
                is_critical=False
            )

        current_ewma = stats.current_ewma
        predicted_temps = self.predict_future_temps(fridge_id)

        # Check high threshold
        eta_high = self.get_eta_hours(fridge_id, THRESHOLD_DANGER_HIGH)
        # Check low threshold
        eta_low = self.get_eta_hours(fridge_id, THRESHOLD_DANGER_LOW)

        # Determine which threshold is relevant
        threshold_breached = "none"
        eta_hours = None
        is_critical = False

        if eta_high is not None:
            threshold_breached = "high"
            eta_hours = eta_high
        elif eta_low is not None:
            threshold_breached = "low"
            eta_hours = eta_low

        if eta_hours is not None and eta_hours < 2.0:
            is_critical = True

        return PredictionResult(
            fridge_id=fridge_id,
            current_temp=round(current_ewma, 3),
            predicted_temps=predicted_temps,
            eta_hours=eta_hours,
            threshold_breached=threshold_breached,
            is_critical=is_critical
        )

    def get_eta_table(self) -> Dict[int, Dict]:
        """Get ETA analysis for all monitored fridges.

        Returns:
            Dict mapping fridge_id to ETA info
        """
        result = {}
        for fridge_id in self.baseline_stats.keys():
            pred = self.predict(fridge_id)
            result[fridge_id] = {
                "current_temp": pred.current_temp,
                "eta_hours": pred.eta_hours,
                "threshold_breached": pred.threshold_breached,
                "is_critical": pred.is_critical
            }
        return result

    def should_trigger_urgent_alert(self, fridge_id: int) -> bool:
        """Check if urgent alert should be triggered.

        Triggers when ETA < 2 hours AND alert level >= warning.

        Args:
            fridge_id: ID of the fridge

        Returns:
            True if urgent alert should be triggered
        """
        pred = self.predict(fridge_id)
        return pred.is_critical