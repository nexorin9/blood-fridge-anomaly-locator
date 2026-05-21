"""Unit tests for joint simulator (fridge temp + blood bag correlation)."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data.joint_simulator import JointSimulator


def test_generate_normal_dataset():
    """Test generating normal (no anomaly) dataset."""
    sim = JointSimulator(num_fridges=6, bags_per_fridge=5, seed=42)

    fridge_readings, bags = sim.generate_normal_dataset(hours=1, interval_minutes=10)

    # Should have readings for all 6 fridges
    assert len(fridge_readings) == 6, f"Expected 6 fridges, got {len(fridge_readings)}"

    # Should have 30 bags (6 * 5)
    assert len(bags) == 30, f"Expected 30 bags, got {len(bags)}"

    # Each fridge should have readings
    for fridge_id in range(1, 7):
        assert fridge_id in fridge_readings, f"Fridge {fridge_id} missing"
        # 1 hour at 10-min intervals = 6 readings per probe, 3 probes = 18 total
        assert len(fridge_readings[fridge_id]) == 18, \
            f"Fridge {fridge_id} should have 18 readings, got {len(fridge_readings[fridge_id])}"

    # No suspicious bags in normal dataset
    suspicious = [b for b in bags if b.is_suspicious]
    assert len(suspicious) == 0, f"Expected 0 suspicious bags in normal data, got {len(suspicious)}"

    print("test_generate_normal_dataset PASSED")


def test_generate_anomaly_dataset():
    """Test generating dataset with injected anomaly."""
    sim = JointSimulator(num_fridges=6, bags_per_fridge=5, seed=42)

    fridge_readings, bags, misplaced_ids = sim.generate_anomaly_dataset(
        hours=1,
        interval_minutes=10,
        num_misplaced=2,
        anomaly_fridge_id=None,  # Let simulator pick
        anomaly_start_hour=0  # Start immediately
    )

    # Should have 2 misplaced bags
    assert len(misplaced_ids) == 2, f"Expected 2 misplaced, got {len(misplaced_ids)}"

    # Should have readings for all 6 fridges
    assert len(fridge_readings) == 6, f"Expected 6 fridges, got {len(fridge_readings)}"

    # Should have 30 bags total
    assert len(bags) == 30, f"Expected 30 bags, got {len(bags)}"

    # Ground truth should track misplaced bags
    ground_truth = sim.get_ground_truth()
    assert len(ground_truth) == 2, f"Expected 2 ground truth entries, got {len(ground_truth)}"

    # Verify misplaced bags have is_suspicious=True
    suspicious = [b for b in bags if b.is_suspicious]
    assert len(suspicious) == 2, f"Expected 2 suspicious bags, got {len(suspicious)}"

    print("test_generate_anomaly_dataset PASSED")


def test_temperature_anomaly_correlation():
    """Test that misplaced bags cause temperature anomalies in their actual fridge."""
    # Use fixed seed for deterministic anomaly detection
    sim = JointSimulator(num_fridges=6, bags_per_fridge=5, seed=123)

    # Generate anomaly dataset with misplacement starting at hour 0
    # Use longer duration (4 hours) to see clearer drift effect
    fridge_readings, bags, misplaced_ids = sim.generate_anomaly_dataset(
        hours=4,
        interval_minutes=10,
        num_misplaced=1,
        anomaly_fridge_id=2,  # Force anomaly on fridge 2
        anomaly_start_hour=0
    )

    # The anomaly fridge should have warmer readings after the anomaly starts
    anomaly_readings = fridge_readings[2]

    # First hour vs second hour temperatures (after anomaly starts)
    # 4 hours at 10-min intervals = 24 readings per probe, 3 probes = 72 total per fridge
    # First hour: readings 0-5 (10 min intervals), second hour: readings 6-11
    first_hour_temps = [r.temperature for r in anomaly_readings[:18]]  # First hour
    second_hour_temps = [r.temperature for r in anomaly_readings[18:36]]  # Second hour

    first_avg = sum(first_hour_temps) / len(first_hour_temps)
    second_avg = sum(second_hour_temps) / len(second_hour_temps)

    # Second hour should be warmer due to drift anomaly
    # The drift adds ~0.5°C per hour, so expect ~0.5°C difference
    # Allow tolerance due to random noise
    drift = second_avg - first_avg
    assert drift > 0.05, \
        f"Drift should be positive to confirm anomaly effect: first={first_avg:.2f}°C, second={second_avg:.2f}°C, drift={drift:.2f}°C"

    print("test_temperature_anomaly_correlation PASSED")


def test_get_latest_readings():
    """Test getting latest temperature readings."""
    sim = JointSimulator(num_fridges=6, bags_per_fridge=5, seed=42)

    latest = sim.get_latest_readings()

    assert len(latest) == 6, f"Expected 6 fridges, got {len(latest)}"

    for fridge_id in range(1, 7):
        assert fridge_id in latest, f"Fridge {fridge_id} missing"
        assert 0 < latest[fridge_id] < 10, \
            f"Fridge {fridge_id} temp {latest[fridge_id]} out of expected range"

    print("test_get_latest_readings PASSED")


if __name__ == "__main__":
    test_generate_normal_dataset()
    test_generate_anomaly_dataset()
    test_temperature_anomaly_correlation()
    test_get_latest_readings()
    print("\nAll joint simulator tests passed!")