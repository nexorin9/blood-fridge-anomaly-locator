"""Unit tests for Bayesian posterior updater."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.bayesian.posterior import PosteriorUpdater, BagPosterior
from src.bayesian.prior import PriorEstimator
from src.bayesian.likelihood import LikelihoodCalculator
from src.data.models import BloodBag, BloodBagPosition, FridgeReading
from datetime import datetime


def test_posterior_updater_init():
    """Test PosteriorUpdater initialization."""
    updater = PosteriorUpdater()

    assert updater.prior is not None
    assert updater.likelihood_calc is not None

    # Can also initialize with custom estimators
    prior_est = PriorEstimator(num_fridges=6)
    like_calc = LikelihoodCalculator()
    updater2 = PosteriorUpdater(prior_estimator=prior_est, likelihood_calculator=like_calc)

    assert updater2.prior is prior_est
    assert updater2.likelihood_calc is like_calc

    print("test_posterior_updater_init PASSED")


def test_posterior_update_empty():
    """Test posterior update with empty bags list."""
    updater = PosteriorUpdater()

    result = updater.posterior_update(
        bags=[],
        fridge_readings={1: []},
        fridge_baselines={1: 4.0},
        fridge_stds={1: 0.5}
    )

    assert result == []

    print("test_posterior_update_empty PASSED")


def test_posterior_update_normal_data():
    """Test posterior update with normal temperature data."""
    updater = PosteriorUpdater()

    bags = [
        BloodBag(bag_id="BB0001", blood_type="A", rh_factor="+",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1)),
        BloodBag(bag_id="BB0002", blood_type="B", rh_factor="-",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=2)),
    ]

    # Normal temperatures (no anomaly)
    fridge_readings = {
        1: [
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=4.0),
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=2, temperature=4.1),
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=3, temperature=3.9),
        ]
    }

    baselines = {1: 4.0}
    stds = {1: 0.5}

    results = updater.posterior_update(bags, fridge_readings, baselines, stds)

    assert len(results) == 2
    # All bags should have low posterior (normal data)
    for r in results:
        assert r.posterior_prob < 0.6, f"Normal data should give low posterior, got {r.posterior_prob}"
        assert r.risk_level in ["low", "medium", "high", "critical"]

    # Probabilities should sum to ~1 (normalized)
    total = sum(r.posterior_prob for r in results)
    assert abs(total - 1.0) < 0.01, f"Probabilities should sum to ~1, got {total}"

    print("test_posterior_update_normal_data PASSED")


def test_posterior_update_anomaly_data():
    """Test posterior update with anomalous temperature data."""
    updater = PosteriorUpdater()

    bags = [
        BloodBag(bag_id="BB0001", blood_type="A", rh_factor="+",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1)),
        BloodBag(bag_id="BB0002", blood_type="B", rh_factor="-",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=2)),
    ]

    # Anomalous temperatures (high temp indicating problem)
    fridge_readings = {
        1: [
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=6.0),
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=2, temperature=6.1),
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=3, temperature=5.9),
        ]
    }

    baselines = {1: 4.0}
    stds = {1: 0.5}

    results = updater.posterior_update(bags, fridge_readings, baselines, stds)

    assert len(results) == 2
    # Should have high posterior for anomalous bags
    # At least one bag should have posterior > 0.3
    max_posterior = max(r.posterior_prob for r in results)
    assert max_posterior > 0.3, f"Anomaly data should produce elevated posteriors, got max={max_posterior}"

    print("test_posterior_update_anomaly_data PASSED")


def test_get_most_likely_bags():
    """Test getting top N most likely anomalous bags."""
    updater = PosteriorUpdater()

    bags = [
        BloodBag(bag_id=f"BB{i:04d}", blood_type="A", rh_factor="+",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1))
        for i in range(10)
    ]

    # Add some temperature anomaly
    fridge_readings = {
        1: [
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=5.8),
        ]
    }

    results = updater.get_most_likely_bags(bags, fridge_readings, {1: 4.0}, {1: 0.5}, top_n=3)

    assert len(results) == 3, f"Should return top 3 bags, got {len(results)}"

    # Results should be sorted by posterior probability descending
    for i in range(len(results) - 1):
        assert results[i].posterior_prob >= results[i+1].posterior_prob

    print("test_get_most_likely_bags PASSED")


def test_to_dataframe():
    """Test converting posterior results to DataFrame."""
    updater = PosteriorUpdater()

    posteriors = [
        BagPosterior(bag_id="BB0001", fridge_id=1, posterior_prob=0.6,
                     prior_prob=0.1, likelihood=0.6, risk_level="high"),
        BagPosterior(bag_id="BB0002", fridge_id=1, posterior_prob=0.4,
                     prior_prob=0.1, likelihood=0.4, risk_level="medium"),
    ]

    df = updater.to_dataframe(posteriors)

    assert len(df) == 2
    assert "bag_id" in df.columns
    assert "fridge_id" in df.columns
    assert "posterior_prob" in df.columns
    assert "risk_level" in df.columns

    # Check values
    assert df.iloc[0]["bag_id"] == "BB0001"
    assert df.iloc[0]["posterior_prob"] == 0.6

    print("test_to_dataframe PASSED")


def test_risk_levels():
    """Test that risk levels are assigned correctly."""
    updater = PosteriorUpdater()

    bags = [
        BloodBag(bag_id="BB0001", blood_type="A", rh_factor="+",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1)),
    ]

    # Extreme anomaly - should be critical
    fridge_readings = {
        1: [
            FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=7.5),
        ]
    }

    results = updater.posterior_update(bags, fridge_readings, {1: 4.0}, {1: 0.5})

    assert len(results) == 1
    # High posterior should map to high/critical risk
    if results[0].posterior_prob > 0.5:
        assert results[0].risk_level in ["high", "critical"]

    print("test_risk_levels PASSED")


if __name__ == "__main__":
    test_posterior_updater_init()
    test_posterior_update_empty()
    test_posterior_update_normal_data()
    test_posterior_update_anomaly_data()
    test_get_most_likely_bags()
    test_to_dataframe()
    test_risk_levels()
    print("\nAll posterior updater tests passed!")