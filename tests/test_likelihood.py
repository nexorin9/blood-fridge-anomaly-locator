"""Unit tests for Bayesian likelihood calculator."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.bayesian.likelihood import LikelihoodCalculator
from src.data.models import FridgeReading, BloodBag, BloodBagPosition
from datetime import datetime


def test_likelihood_calculator_init():
    """Test LikelihoodCalculator initialization."""
    calc = LikelihoodCalculator(temp_threshold_std=2.0)

    assert calc.temp_threshold_std == 2.0

    print("test_likelihood_calculator_init PASSED")


def test_compute_likelihood_normal_temp():
    """Test likelihood for normal temperature (small anomaly)."""
    calc = LikelihoodCalculator()

    # Very small deviation
    likelihood = calc.compute_likelihood(temp_anomaly=0.1, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood < 0.1, f"Small anomaly should have low likelihood, got {likelihood}"

    # Moderate deviation (< 1 std)
    likelihood = calc.compute_likelihood(temp_anomaly=0.4, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood < 0.3, f"Moderate anomaly should have moderate likelihood, got {likelihood}"

    print("test_compute_likelihood_normal_temp PASSED")


def test_compute_likelihood_large_anomaly():
    """Test likelihood for large temperature anomaly."""
    calc = LikelihoodCalculator()

    # Large anomaly (>2.5 std)
    likelihood = calc.compute_likelihood(temp_anomaly=1.5, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood > 0.5, f"Large anomaly should have high likelihood, got {likelihood}"

    # Very large anomaly (>3 std)
    likelihood = calc.compute_likelihood(temp_anomaly=2.0, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood > 0.8, f"Very large anomaly should have very high likelihood, got {likelihood}"

    print("test_compute_likelihood_large_anomaly PASSED")


def test_compute_multi_probe_likelihood():
    """Test likelihood computation from multiple probes."""
    calc = LikelihoodCalculator()

    # Normal readings
    readings = [
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=4.0),
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=2, temperature=4.1),
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=3, temperature=3.9),
    ]
    likelihood = calc.compute_multi_probe_likelihood(readings, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood < 0.2, f"Normal readings should have low likelihood, got {likelihood}"

    # Anomalous readings
    readings = [
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=5.5),
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=2, temperature=5.6),
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=3, temperature=5.4),
    ]
    likelihood = calc.compute_multi_probe_likelihood(readings, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood > 0.4, f"Anomalous readings should have high likelihood, got {likelihood}"

    print("test_compute_multi_probe_likelihood PASSED")


def test_compute_bag_fridge_likelihood():
    """Test likelihood for specific bag-fridge combination."""
    calc = LikelihoodCalculator()

    bag = BloodBag(
        bag_id="BB0001",
        blood_type="A",
        rh_factor="+",
        collection_time=datetime.now(),
        fridge_id=1,
        position=BloodBagPosition(shelf=1, layer=1, slot=1)
    )

    # Reading from the correct fridge
    readings = [
        FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=5.5),
    ]
    likelihood = calc.compute_bag_fridge_likelihood(bag, readings, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood > 0.3, f"Misplaced bag should have moderate-high likelihood, got {likelihood}"

    # Reading from wrong fridge (bag not in this fridge)
    readings = [
        FridgeReading(timestamp=datetime.now(), fridge_id=2, probe_id=1, temperature=5.5),
    ]
    likelihood = calc.compute_bag_fridge_likelihood(bag, readings, fridge_baseline=4.0, fridge_std=0.5)
    assert likelihood < 0.1, f"Bag not in fridge should have very low likelihood, got {likelihood}"

    print("test_compute_bag_fridge_likelihood PASSED")


def test_compute_likelihood_matrix():
    """Test full likelihood matrix computation."""
    calc = LikelihoodCalculator()

    bags = [
        BloodBag(bag_id="BB0001", blood_type="A", rh_factor="+",
                 collection_time=datetime.now(), fridge_id=1,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1)),
        BloodBag(bag_id="BB0002", blood_type="B", rh_factor="-",
                 collection_time=datetime.now(), fridge_id=2,
                 position=BloodBagPosition(shelf=1, layer=1, slot=1)),
    ]

    fridge_temps = {
        1: [FridgeReading(timestamp=datetime.now(), fridge_id=1, probe_id=1, temperature=5.5)],
        2: [FridgeReading(timestamp=datetime.now(), fridge_id=2, probe_id=1, temperature=4.0)],
    }

    baselines = {1: 4.0, 2: 4.0}
    stds = {1: 0.5, 2: 0.5}

    matrix = calc.compute_likelihood_matrix(bags, fridge_temps, baselines, stds)

    # Should be 2x2 matrix
    assert matrix.shape == (2, 2), f"Expected shape (2, 2), got {matrix.shape}"

    # Diagonal should be higher (bag in correct fridge, normal temp)
    # But off-diagonal should also be moderate if temp is high
    assert matrix[0, 0] > 0, "Should have non-zero likelihood"
    assert matrix[1, 1] > 0, "Should have non-zero likelihood"

    print("test_compute_likelihood_matrix PASSED")


def test_get_likelihood_score():
    """Test likelihood score with explanation."""
    calc = LikelihoodCalculator()

    bag = BloodBag(
        bag_id="BB0001", blood_type="A", rh_factor="+",
        collection_time=datetime.now(), fridge_id=1,
        position=BloodBagPosition(shelf=1, layer=1, slot=1)
    )

    # Normal temp
    score, explanation = calc.get_likelihood_score(bag, current_temp=4.0)
    assert score < 0.15, f"Normal temp should have low score, got {score}"
    assert "不太可能是异常源" in explanation

    # High temp
    score, explanation = calc.get_likelihood_score(bag, current_temp=5.5)
    assert score > 0.4, f"High temp should have high score, got {score}"
    assert "很可能是异常源" in explanation or "极可能是异常源" in explanation

    print("test_get_likelihood_score PASSED")


if __name__ == "__main__":
    test_likelihood_calculator_init()
    test_compute_likelihood_normal_temp()
    test_compute_likelihood_large_anomaly()
    test_compute_multi_probe_likelihood()
    test_compute_bag_fridge_likelihood()
    test_compute_likelihood_matrix()
    test_get_likelihood_score()
    print("\nAll likelihood calculator tests passed!")