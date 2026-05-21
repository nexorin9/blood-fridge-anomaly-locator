"""Posterior probability update and inference for Bayesian localization.

Implements Bayesian update: P(bag | data) ∝ P(data | bag) * P(bag)
Given temperature observations, update the probability that each blood bag
is causing the anomaly.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from dataclasses import dataclass

from .prior import PriorEstimator
from .likelihood import LikelihoodCalculator
from ..data.models import BloodBag, FridgeReading


@dataclass
class BagPosterior:
    """Posterior probability result for a blood bag."""
    bag_id: str
    fridge_id: int
    posterior_prob: float
    prior_prob: float
    likelihood: float
    risk_level: str  # "low", "medium", "high", "critical"


class PosteriorUpdater:
    """Performs Bayesian posterior updates to localize anomalous blood bags.

    Given prior beliefs about blood bag locations and observed temperature
    anomalies, computes posterior probabilities using Bayes' theorem:

    P(bag_misplaced | temperature_anomaly) ∝
        P(temperature_anomaly | bag_misplaced) * P(bag_misplaced)
    """

    RISK_THRESHOLDS = {
        "critical": 0.70,
        "high": 0.45,
        "medium": 0.25,
        "low": 0.0
    }

    def __init__(self, prior_estimator: Optional[PriorEstimator] = None,
                 likelihood_calculator: Optional[LikelihoodCalculator] = None):
        """Initialize posterior updater.

        Args:
            prior_estimator: PriorEstimator instance (creates default if None)
            likelihood_calculator: LikelihoodCalculator instance (creates default if None)
        """
        self.prior = prior_estimator or PriorEstimator()
        self.likelihood_calc = likelihood_calculator or LikelihoodCalculator()

    def posterior_update(self, bags: List[BloodBag],
                        fridge_readings: Dict[int, List[FridgeReading]],
                        fridge_baselines: Optional[Dict[int, float]] = None,
                        fridge_stds: Optional[Dict[int, float]] = None
                        ) -> List[BagPosterior]:
        """Update posterior probabilities given temperature readings.

        Args:
            bags: List of blood bags to evaluate
            fridge_readings: Dict mapping fridge_id to list of temperature readings
            fridge_baselines: Optional dict of fridge baseline temperatures
            fridge_stds: Optional dict of fridge temperature standard deviations

        Returns:
            List of BagPosterior objects sorted by posterior probability (descending)
        """
        if not bags:
            return []

        baselines = fridge_baselines or {}
        stds = fridge_stds or {}

        # Get number of fridges from readings
        num_fridges = len(fridge_readings) if fridge_readings else 1
        if not fridge_readings:
            fridge_readings = {1: []}  # Fallback

        # Initialize results
        results: List[BagPosterior] = []

        for bag in bags:
            # Get prior probability (uniform across all bags in same fridge)
            fridge_bags = [b for b in bags if b.fridge_id == bag.fridge_id]
            prior_prob = 1.0 / len(fridge_bags) if fridge_bags else 0.5

            # Get current fridge readings for the bag's actual fridge
            actual_fridge_id = bag.fridge_id
            readings = fridge_readings.get(actual_fridge_id, [])

            # Compute likelihood
            baseline = baselines.get(actual_fridge_id, 4.0)
            std = stds.get(actual_fridge_id, 0.5)

            if readings:
                # Compute average temperature from readings
                avg_temp = np.mean([r.temperature for r in readings])
                temp_anomaly = abs(avg_temp - baseline)
                likelihood = self.likelihood_calc.compute_likelihood(temp_anomaly, baseline, std)
            else:
                likelihood = 0.5  # No data: neutral

            # Bayesian update: posterior ∝ likelihood * prior
            unnormalized_posterior = likelihood * prior_prob

            # Normalize (in practice, we normalize across all bags)
            # For simplicity, we keep the unnormalized and normalize at the end
            risk_level = self._compute_risk_level(unnormalized_posterior)

            results.append(BagPosterior(
                bag_id=bag.bag_id,
                fridge_id=bag.fridge_id,
                posterior_prob=unnormalized_posterior,
                prior_prob=prior_prob,
                likelihood=likelihood,
                risk_level=risk_level
            ))

        # Normalize posterior probabilities
        total_prob = sum(r.posterior_prob for r in results)
        if total_prob > 0:
            for r in results:
                r.posterior_prob = r.posterior_prob / total_prob

        # Sort by posterior probability descending
        results.sort(key=lambda x: x.posterior_prob, reverse=True)

        return results

    def get_most_likely_bags(self, bags: List[BloodBag],
                            fridge_readings: Dict[int, List[FridgeReading]],
                            fridge_baselines: Optional[Dict[int, float]] = None,
                            fridge_stds: Optional[Dict[int, float]] = None,
                            top_n: int = 5) -> List[BagPosterior]:
        """Get the top N most likely anomalous blood bags.

        Args:
            bags: List of blood bags
            fridge_readings: Dict mapping fridge_id to list of temperature readings
            fridge_baselines: Optional dict of fridge baseline temperatures
            fridge_stds: Optional dict of fridge temperature standard deviations
            top_n: Number of top results to return

        Returns:
            List of top N BagPosterior objects
        """
        posteriors = self.posterior_update(bags, fridge_readings, fridge_baselines, fridge_stds)
        return posteriors[:top_n]

    def get_high_risk_bags(self, bags: List[BloodBag],
                         fridge_readings: Dict[int, List[FridgeReading]],
                         fridge_baselines: Optional[Dict[int, float]] = None,
                         fridge_stds: Optional[Dict[int, float]] = None,
                         min_risk: str = "high") -> List[BagPosterior]:
        """Get blood bags with risk level above a threshold.

        Args:
            bags: List of blood bags
            fridge_readings: Dict mapping fridge_id to list of temperature readings
            fridge_baselines: Optional dict of fridge baseline temperatures
            fridge_stds: Optional dict of fridge temperature standard deviations
            min_risk: Minimum risk level ("low", "medium", "high", "critical")

        Returns:
            List of BagPosterior objects meeting the risk threshold
        """
        posteriors = self.posterior_update(bags, fridge_readings, fridge_baselines, fridge_stds)

        risk_order = ["low", "medium", "high", "critical"]
        min_idx = risk_order.index(min_risk) if min_risk in risk_order else 0

        filtered = [p for p in posteriors
                    if risk_order.index(p.risk_level) >= min_idx]

        return filtered

    def to_dataframe(self, posteriors: List[BagPosterior]) -> pd.DataFrame:
        """Convert posterior results to a pandas DataFrame.

        Args:
            posteriors: List of BagPosterior objects

        Returns:
            DataFrame with columns: bag_id, fridge_id, posterior_prob, prior_prob, likelihood, risk_level
        """
        data = [{
            "bag_id": p.bag_id,
            "fridge_id": p.fridge_id,
            "posterior_prob": round(p.posterior_prob, 4),
            "prior_prob": round(p.prior_prob, 4),
            "likelihood": round(p.likelihood, 4),
            "risk_level": p.risk_level
        } for p in posteriors]

        return pd.DataFrame(data)

    def _compute_risk_level(self, posterior_prob: float) -> str:
        """Compute risk level from posterior probability.

        Args:
            posterior_prob: Normalized posterior probability

        Returns:
            Risk level string
        """
        if posterior_prob >= self.RISK_THRESHOLDS["critical"]:
            return "critical"
        elif posterior_prob >= self.RISK_THRESHOLDS["high"]:
            return "high"
        elif posterior_prob >= self.RISK_THRESHOLDS["medium"]:
            return "medium"
        else:
            return "low"