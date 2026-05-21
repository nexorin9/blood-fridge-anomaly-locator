"""EWMA baseline modeling for blood fridge temperature monitoring.

EWMA (Exponentially Weighted Moving Average) control charts are used to detect
small shifts in process mean. For blood fridge temperature monitoring:
- Lambda (smoothing factor): typically 0.3 for moderate sensitivity
- Control limits: UCL = CL + 3*sigma*sqrt(lambda/(2-lambda)), LCL similarly
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import math


@dataclass
class EwmaStats:
    """Current EWMA statistics for a single fridge."""
    fridge_id: int
    # EWMA baseline parameters (from normal historical data)
    center_line: float = 4.0  # CL (mean temperature)
    sigma: float = 0.5        # Standard deviation
    lambda_: float = 0.3     # Smoothing factor
    # Calculated control limits
    ucl: float = 0.0         # Upper Control Limit
    lcl: float = 0.0         # Lower Control Limit
    # Runtime EWMA value
    current_ewma: float = 4.0
    reading_count: int = 0
    # History for trend detection
    ewma_history: List[Tuple[datetime, float]] = field(default_factory=list)

    def __post_init__(self):
        """Calculate control limits after initialization."""
        # Standard EWMA control limit formula
        # UCL = CL + 3 * sigma * sqrt(lambda / (2 - lambda))
        factor = 3 * self.sigma * math.sqrt(self.lambda_ / (2 - self.lambda_))
        self.ucl = self.center_line + factor
        self.lcl = self.center_line - factor

    def add_reading(self, timestamp: datetime, temperature: float) -> None:
        """Add a new reading and update EWMA statistic.

        EWMA formula: E_t = lambda * X_t + (1 - lambda) * E_{t-1}
        """
        if self.reading_count == 0:
            # First reading: initialize EWMA to the temperature value
            self.current_ewma = temperature
        else:
            # Subsequent readings: EWMA update
            self.current_ewma = (
                self.lambda_ * temperature +
                (1 - self.lambda_) * self.current_ewma
            )

        self.ewma_history.append((timestamp, self.current_ewma))
        self.reading_count += 1

    def get_deviation(self) -> float:
        """Get current deviation from center line (in sigma units)."""
        if self.reading_count == 0:
            return 0.0
        return (self.current_ewma - self.center_line) / self.sigma

    def is_within_control(self) -> bool:
        """Check if current EWMA is within control limits."""
        return self.lcl <= self.current_ewma <= self.ucl

    def get_control_status(self) -> str:
        """Get detailed control status.

        Returns:
            "normal": Within control limits
            "above_ucl": Above upper control limit
            "below_lcl": Below lower control limit
            "warning": Approaching control limits (within 1 sigma)
        """
        if self.current_ewma > self.ucl:
            return "above_ucl"
        elif self.current_ewma < self.lcl:
            return "below_lcl"
        elif abs(self.get_deviation()) > 1.0:
            return "warning"
        return "normal"


class EwmaBaseline:
    """EWMA control chart baseline modeling for multiple fridges.

    Uses historical normal data (without anomalies) to establish baseline
    parameters for each fridge: center line, sigma, and control limits.
    """

    DEFAULT_LAMBDA = 0.3  # Smoothing factor - balance between sensitivity and stability

    def __init__(self, lambda_: float = DEFAULT_LAMBDA):
        """Initialize EWMA baseline model.

        Args:
            lambda_: EWMA smoothing factor (0 < lambda <= 1).
                     Lower = more sensitive to historical changes
                     Higher = more responsive to recent changes
        """
        self.lambda_ = lambda_
        self.fridge_stats: Dict[int, EwmaStats] = {}
        self._is_baseline_built = False

    def build_baseline(self, normal_data: Dict[int, List[Tuple[datetime, float]]]) -> None:
        """Build EWMA baseline from normal historical data.

        Args:
            normal_data: Dict mapping fridge_id to list of (timestamp, temperature)
                        readings from normal operation (no anomalies)
        """
        for fridge_id, readings in normal_data.items():
            if not readings:
                continue

            temps = [t for _, t in readings]
            center_line = sum(temps) / len(temps)

            # Calculate sample standard deviation
            mean = center_line
            variance = sum((t - mean) ** 2 for t in temps) / len(temps)
            sigma = math.sqrt(variance) if variance > 0 else 0.5

            stats = EwmaStats(
                fridge_id=fridge_id,
                center_line=center_line,
                sigma=sigma,
                lambda_=self.lambda_
            )

            # Add all historical readings to establish EWMA baseline
            for timestamp, temp in readings:
                stats.add_reading(timestamp, temp)

            self.fridge_stats[fridge_id] = stats

        self._is_baseline_built = True

    def get_stats(self, fridge_id: int) -> Optional[EwmaStats]:
        """Get EWMA statistics for a specific fridge."""
        return self.fridge_stats.get(fridge_id)

    def get_all_stats(self) -> Dict[int, EwmaStats]:
        """Get EWMA statistics for all fridges."""
        return self.fridge_stats.copy()

    def add_reading(self, fridge_id: int, timestamp: datetime, temperature: float) -> None:
        """Add a new reading and update EWMA statistic for a fridge.

        If baseline is not built yet, initializes with default parameters.
        """
        if fridge_id not in self.fridge_stats:
            # Initialize with defaults if baseline not built
            self.fridge_stats[fridge_id] = EwmaStats(
                fridge_id=fridge_id,
                center_line=4.0,
                sigma=0.5,
                lambda_=self.lambda_
            )

        self.fridge_stats[fridge_id].add_reading(timestamp, temperature)

    def get_control_status(self, fridge_id: int) -> str:
        """Get control status for a fridge."""
        stats = self.fridge_stats.get(fridge_id)
        if stats is None:
            return "unknown"
        return stats.get_control_status()

    def get_deviation(self, fridge_id: int) -> float:
        """Get deviation from center line in sigma units."""
        stats = self.fridge_stats.get(fridge_id)
        if stats is None:
            return 0.0
        return stats.get_deviation()

    def get_current_ewma(self, fridge_id: int) -> float:
        """Get current EWMA value for a fridge."""
        stats = self.fridge_stats.get(fridge_id)
        if stats is None:
            return 4.0  # Default normal temperature
        return stats.current_ewma

    def get_control_limits(self, fridge_id: int) -> Tuple[float, float, float]:
        """Get control limits (LCL, CL, UCL) for a fridge."""
        stats = self.fridge_stats.get(fridge_id)
        if stats is None:
            return (3.0, 4.0, 5.0)  # Default limits
        return (stats.lcl, stats.center_line, stats.ucl)

    def is_baseline_built(self) -> bool:
        """Check if baseline has been built from normal data."""
        return self._is_baseline_built

    def get_summary(self) -> Dict:
        """Get summary of all fridge EWMA statuses."""
        summary = {
            "is_baseline_built": self._is_baseline_built,
            "lambda": self.lambda_,
            "fridges": {}
        }

        for fridge_id, stats in self.fridge_stats.items():
            summary["fridges"][fridge_id] = {
                "current_ewma": round(stats.current_ewma, 3),
                "deviation_sigma": round(stats.get_deviation(), 2),
                "control_status": stats.get_control_status(),
                "control_limits": {
                    "lcl": round(stats.lcl, 3),
                    "cl": round(stats.center_line, 3),
                    "ucl": round(stats.ucl, 3)
                }
            }

        return summary