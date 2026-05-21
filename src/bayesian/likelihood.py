"""Likelihood calculation for Bayesian inference.

Computes P(temperature_anomaly | blood_bag_X in fridge_Y) -
the probability of observing a temperature anomaly given that
blood bag X is stored in fridge Y.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from ..data.models import FridgeReading, BloodBag


class LikelihoodCalculator:
    """Calculates likelihood probabilities for Bayesian inference.

    The likelihood function measures how well the observed temperature data
    supports the hypothesis that a particular blood bag is causing the anomaly.
    """

    # Temperature thresholds for blood bank storage (AABB standards: 2-6°C)
    SAFE_MIN = 2.0   # °C
    SAFE_MAX = 6.0   # °C
    DANGER_MIN = 1.0  # °C
    DANGER_MAX = 7.0  # °C

    def __init__(self, temp_threshold_std: float = 2.0):
        """Initialize likelihood calculator.

        Args:
            temp_threshold_std: Standard deviation threshold for anomaly detection
        """
        self.temp_threshold_std = temp_threshold_std

    def compute_likelihood(self, temp_anomaly: float,
                          fridge_baseline: float = 4.0,
                          fridge_std: float = 0.5) -> float:
        """Compute likelihood P(temp_anomaly | blood_bag_misplaced).

        The more the temperature deviates from normal, the higher the
        likelihood that a misplaced blood bag is causing it.

        Args:
            temp_anomaly: Temperature anomaly magnitude (deviation from baseline, °C)
            fridge_baseline: Normal operating temperature (°C)
            fridge_std: Standard deviation of normal temperature

        Returns:
            Likelihood probability (0 to 1)
        """
        # Normalize anomaly by standard deviation
        z = abs(temp_anomaly) / max(fridge_std, 0.1)

        # Convert to probability using a sigmoid-like function
        # Larger z -> higher likelihood of anomaly caused by misplacement
        if z < 0.5:
            return 0.05  # Very small deviation: low likelihood
        elif z < 1.0:
            return 0.15  # Small deviation
        elif z < 1.5:
            return 0.30  # Moderate deviation
        elif z < 2.0:
            return 0.50  # Significant deviation
        elif z < 2.5:
            return 0.70  # Large deviation
        elif z < 3.0:
            return 0.85  # Very large deviation
        else:
            return 0.95  # Extreme deviation

    def compute_multi_probe_likelihood(self, readings: List[FridgeReading],
                                       fridge_baseline: float = 4.0,
                                       fridge_std: float = 0.5) -> float:
        """Compute combined likelihood from multiple temperature probes.

        Args:
            readings: List of temperature readings from same fridge
            fridge_baseline: Normal operating temperature (°C)
            fridge_std: Standard deviation of normal temperature

        Returns:
            Combined likelihood probability
        """
        if not readings:
            return 0.5  # No data: neutral

        # Compute per-probe likelihoods
        probe_likelihoods = []
        for reading in readings:
            temp_anomaly = reading.temperature - fridge_baseline
            likelihood = self.compute_likelihood(temp_anomaly, fridge_baseline, fridge_std)
            probe_likelihoods.append(likelihood)

        # Combine using log-sum-exp for numerical stability
        # P(total) = 1 - prod((1 - P_i)) approximately
        # But for simplicity, use average with amplification
        avg_likelihood = np.mean(probe_likelihoods)
        max_likelihood = max(probe_likelihoods)

        # If any probe has high likelihood, amplify the signal
        combined = (avg_likelihood + max_likelihood) / 2

        return min(combined, 0.99)  # Cap at 0.99 to avoid numerical issues

    def compute_bag_fridge_likelihood(self, bag: BloodBag,
                                     temp_readings: List[FridgeReading],
                                     fridge_baseline: float = 4.0,
                                     fridge_std: float = 0.5) -> float:
        """Compute likelihood P(temp_anomaly | bag X in fridge Y).

        This is the core likelihood function for Bayesian inference.

        Args:
            bag: Blood bag object
            temp_readings: List of temperature readings from the fridge
            fridge_baseline: Normal operating temperature (°C)
            fridge_std: Standard deviation of normal temperature

        Returns:
            Likelihood probability
        """
        # Check if bag is actually stored in this fridge
        if bag.fridge_id != temp_readings[0].fridge_id if temp_readings else False:
            # Bag not in this fridge: low likelihood
            return 0.05

        return self.compute_multi_probe_likelihood(temp_readings, fridge_baseline, fridge_std)

    def compute_likelihood_matrix(self, bags: List[BloodBag],
                                  fridge_temps: Dict[int, List[FridgeReading]],
                                  fridge_baselines: Dict[int, float],
                                  fridge_stds: Dict[int, float]) -> np.ndarray:
        """Compute full likelihood matrix for all bags and fridges.

        Args:
            bags: List of blood bags
            fridge_temps: Dict mapping fridge_id to list of temperature readings
            fridge_baselines: Dict mapping fridge_id to baseline temperature
            fridge_stds: Dict mapping fridge_id to temperature std

        Returns:
            2D numpy array [num_bags, num_fridges] of likelihoods
        """
        num_bags = len(bags)
        num_fridges = len(fridge_temps)

        likelihood_matrix = np.zeros((num_bags, num_fridges))

        for i, bag in enumerate(bags):
            for j, (fridge_id, readings) in enumerate(fridge_temps.items()):
                baseline = fridge_baselines.get(fridge_id, 4.0)
                std = fridge_stds.get(fridge_id, 0.5)

                likelihood_matrix[i, j] = self.compute_bag_fridge_likelihood(
                    bag, readings, baseline, std
                )

        return likelihood_matrix

    def get_likelihood_score(self, bag: BloodBag,
                            current_temp: float,
                            baseline: float = 4.0,
                            std: float = 0.5) -> Tuple[float, str]:
        """Get likelihood score with human-readable explanation.

        Args:
            bag: Blood bag object
            current_temp: Current temperature reading
            baseline: Normal baseline temperature
            std: Standard deviation

        Returns:
            Tuple of (likelihood_score, explanation_string)
        """
        temp_anomaly = current_temp - baseline
        likelihood = self.compute_likelihood(temp_anomaly, baseline, std)

        if likelihood < 0.15:
            explanation = f"温度正常 ({current_temp:.1f}°C), 血袋{bag.bag_id}不太可能是异常源"
        elif likelihood < 0.40:
            explanation = f"温度轻度异常 ({current_temp:.1f}°C), 血袋{bag.bag_id}可能是异常源"
        elif likelihood < 0.70:
            explanation = f"温度中度异常 ({current_temp:.1f}°C), 血袋{bag.bag_id}很可能是异常源"
        else:
            explanation = f"温度严重异常 ({current_temp:.1f}°C), 血袋{bag.bag_id}极可能是异常源"

        return likelihood, explanation