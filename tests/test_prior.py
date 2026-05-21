"""Unit tests for Bayesian prior estimator."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.bayesian.prior import PriorEstimator, FridgePrior


def test_prior_estimator_init():
    """Test PriorEstimator initialization."""
    prior = PriorEstimator(num_fridges=6, baseline_temp=4.0, temp_std=0.5)

    assert prior.num_fridges == 6
    assert prior.baseline_temp == 4.0
    assert prior.temp_std == 0.5
    assert len(prior.fridge_priors) == 6

    # Check all fridges have priors
    for fid in range(1, 7):
        assert fid in prior.fridge_priors

    print("test_prior_estimator_init PASSED")


def test_get_fridge_prior():
    """Test getting fridge prior."""
    prior = PriorEstimator(num_fridges=6, baseline_temp=4.0, temp_std=0.5)

    fridge_prior = prior.get_fridge_prior(fridge_id=1)

    assert isinstance(fridge_prior, FridgePrior)
    assert fridge_prior.fridge_id == 1
    assert fridge_prior.baseline_temp == 4.0
    assert fridge_prior.temp_std == 0.5

    print("test_get_fridge_prior PASSED")


def test_get_all_fridge_priors():
    """Test getting all fridge priors."""
    prior = PriorEstimator(num_fridges=6)

    all_priors = prior.get_all_fridge_priors()

    assert len(all_priors) == 6
    assert all(isinstance(p, FridgePrior) for p in all_priors)

    print("test_get_all_fridge_priors PASSED")


def test_blood_bag_uniform_prior():
    """Test uniform prior distribution."""
    prior = PriorEstimator(num_fridges=6)

    uniform = prior.get_blood_bag_uniform_prior(num_bags=30)

    assert len(uniform) == 30
    assert abs(sum(uniform) - 1.0) < 1e-9
    # All equal probability
    assert all(abs(p - 1/30) < 1e-9 for p in uniform)

    print("test_blood_bag_uniform_prior PASSED")


def test_update_fridge_baseline():
    """Test updating fridge baseline."""
    prior = PriorEstimator(num_fridges=6, baseline_temp=4.0, temp_std=0.5)

    # Update baseline for fridge 1
    prior.update_fridge_baseline(fridge_id=1, new_baseline=4.5, new_std=0.6)

    updated = prior.get_fridge_prior(1)
    assert updated.baseline_temp == 4.5
    assert updated.temp_std == 0.6

    print("test_update_fridge_baseline PASSED")


def test_temperature_prior_prob():
    """Test temperature-based anomaly prior probability."""
    prior = PriorEstimator(num_fridges=6, baseline_temp=4.0, temp_std=0.5)

    # Normal temp (within 1 std): low anomaly probability
    prob = prior.get_temperature_prior_prob(fridge_id=1, observed_temp=4.3)
    assert prob < 0.2, f"Normal temp should have low anomaly prob, got {prob}"

    # Moderate deviation (1-2 std): moderate probability
    # At 5.0°C, z = (5.0-4.0)/0.5 = 2.0, which returns 0.40
    prob = prior.get_temperature_prior_prob(fridge_id=1, observed_temp=5.0)
    assert 0.3 < prob < 0.5, f"Moderate deviation should have moderate prob, got {prob}"

    # Large deviation (>3 std): high probability
    prob = prior.get_temperature_prior_prob(fridge_id=1, observed_temp=6.5)
    assert prob > 0.5, f"Large deviation should have high anomaly prob, got {prob}"

    print("test_temperature_prior_prob PASSED")


def test_compute_bag_given_fridge_prior():
    """Test computing bag priors given fridge."""
    prior = PriorEstimator(num_fridges=6)

    bag_ids = ["BB0001", "BB0002", "BB0003"]
    priors = prior.compute_bag_given_fridge_prior(bag_ids=bag_ids, fridge_id=1)

    assert len(priors) == 3
    # Should be uniform distribution
    total = sum(priors.values())
    assert abs(total - 1.0) < 1e-9
    # All equal
    assert all(abs(p - 1/3) < 1e-9 for p in priors.values())

    print("test_compute_bag_given_fridge_prior PASSED")


if __name__ == "__main__":
    import pytest
    test_prior_estimator_init()
    test_get_fridge_prior()
    test_get_all_fridge_priors()
    test_blood_bag_uniform_prior()
    test_update_fridge_baseline()
    test_temperature_prior_prob()
    test_compute_bag_given_fridge_prior()
    print("\nAll prior estimator tests passed!")