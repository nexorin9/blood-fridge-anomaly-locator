"""Prior probability distribution modeling for Bayesian localization."""

from typing import Dict, List, Optional
from dataclasses import dataclass
import numpy as np


@dataclass
class FridgePrior:
    """Prior probability for a single fridge being the anomaly source."""
    fridge_id: int
    baseline_temp: float  # Historical average temperature (°C)
    temp_std: float       # Historical temperature standard deviation
    operating_prob: float  # Probability of normal operation (prior)


class PriorEstimator:
    """Estimates prior probabilities for Bayesian inference.

    Prior beliefs about where anomalies might originate based on:
    1. Uniform distribution across all blood bags (initial prior)
    2. Fridge temperature baseline (historical average and variance)
    3. Operating probability per fridge
    """

    def __init__(self, num_fridges: int = 6,
                 baseline_temp: float = 4.0,
                 temp_std: float = 0.5,
                 operating_prob: float = 0.95):
        """Initialize prior estimator.

        Args:
            num_fridges: Number of refrigerators in the system
            baseline_temp: Historical average temperature (°C)
            temp_std: Historical temperature standard deviation (°C)
            operating_prob: Prior probability of normal operation for each fridge
        """
        self.num_fridges = num_fridges
        self.baseline_temp = baseline_temp
        self.temp_std = temp_std
        self.operating_prob = operating_prob

        # Build prior for each fridge
        self.fridge_priors: Dict[int, FridgePrior] = {}
        for fid in range(1, num_fridges + 1):
            self.fridge_priors[fid] = FridgePrior(
                fridge_id=fid,
                baseline_temp=baseline_temp,
                temp_std=temp_std,
                operating_prob=operating_prob
            )

    def get_blood_bag_uniform_prior(self, num_bags: int) -> np.ndarray:
        """Get uniform prior distribution across all blood bags.

        Args:
            num_bags: Number of blood bags

        Returns:
            Array of prior probabilities (uniform)
        """
        return np.ones(num_bags) / num_bags

    def get_fridge_prior(self, fridge_id: int) -> FridgePrior:
        """Get prior for a specific fridge.

        Args:
            fridge_id: ID of the fridge

        Returns:
            FridgePrior object
        """
        return self.fridge_priors.get(fridge_id)

    def get_all_fridge_priors(self) -> List[FridgePrior]:
        """Get prior probabilities for all fridges.

        Returns:
            List of FridgePrior objects
        """
        return list(self.fridge_priors.values())

    def update_fridge_baseline(self, fridge_id: int,
                               new_baseline: float,
                               new_std: Optional[float] = None) -> None:
        """Update baseline temperature for a fridge based on recent data.

        Args:
            fridge_id: ID of the fridge
            new_baseline: New baseline temperature (°C)
            new_std: Optional new standard deviation
        """
        if fridge_id in self.fridge_priors:
            self.fridge_priors[fridge_id].baseline_temp = new_baseline
            if new_std is not None:
                self.fridge_priors[fridge_id].temp_std = new_std

    def get_temperature_prior_prob(self, fridge_id: int,
                                   observed_temp: float) -> float:
        """Calculate prior probability of anomaly given observed temperature.

        Uses a simple model: if observed temperature is far from baseline,
        the prior probability of anomaly increases.

        Args:
            fridge_id: ID of the fridge
            observed_temp: Observed temperature (°C)

        Returns:
            Prior probability of anomaly (0 to 1)
        """
        fridge_prior = self.get_fridge_prior(fridge_id)
        if fridge_prior is None:
            return 0.5  # Unknown fridge

        # Z-score: how many standard deviations from baseline
        z = abs(observed_temp - fridge_prior.baseline_temp) / max(fridge_prior.temp_std, 0.1)

        # Convert to probability using normal CDF
        # P(|Z| > z) for anomaly detection
        if z < 1:
            return 0.05  # Within 1 std: low anomaly probability
        elif z < 2:
            return 0.15  # Within 2 std: moderate probability
        elif z < 3:
            return 0.40  # Within 3 std: high probability
        else:
            return 0.70  # Beyond 3 std: very high probability

    def compute_bag_given_fridge_prior(self, bag_ids: List[str],
                                        fridge_id: int) -> Dict[str, float]:
        """Compute prior probability P(bag_i | fridge_j).

        Uniform distribution: each bag is equally likely to be in any fridge.

        Args:
            bag_ids: List of blood bag IDs
            fridge_id: Target fridge ID

        Returns:
            Dictionary mapping bag_id to prior probability
        """
        num_bags = len(bag_ids)
        uniform_prob = 1.0 / num_bags if num_bags > 0 else 0.0
        return {bag_id: uniform_prob for bag_id in bag_ids}