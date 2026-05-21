"""Unit tests for fridge temperature simulator."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data.fridge_simulator import FridgeSimulator
from src.data.models import FridgeReading


def test_generate_reading():
    """Test single reading generation."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    reading = sim.generate_reading(fridge_id=1, probe_id=1)

    assert isinstance(reading, FridgeReading)
    assert reading.fridge_id == 1
    assert reading.probe_id == 1
    assert isinstance(reading.temperature, float)
    # Normal range should be roughly 2-6°C (within 4 std from mean)
    assert 0 < reading.temperature < 10, f"Temperature {reading.temperature} out of expected range"

    print("test_generate_reading PASSED")


def test_generate_time_series():
    """Test time series generation."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    series = sim.generate_time_series(fridge_id=1, hours=1, interval_minutes=5)

    # 1 hour at 5-min intervals = 12 readings per probe
    # 3 probes per fridge = 36 readings
    expected_readings = (60 // 5) * 3
    assert len(series.readings) == expected_readings, f"Expected {expected_readings}, got {len(series.readings)}"

    # All readings should be from the same fridge
    for reading in series.readings:
        assert reading.fridge_id == 1

    print("test_generate_time_series PASSED")


def test_normal_temperature_distribution():
    """Test that normal temperatures follow expected distribution."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    temps = []
    for _ in range(100):
        reading = sim.generate_reading(fridge_id=1, probe_id=1)
        temps.append(reading.temperature)

    # Mean should be around 4°C (normal blood fridge temp)
    mean_temp = sum(temps) / len(temps)
    assert 3.0 < mean_temp < 5.0, f"Mean temperature {mean_temp} not in expected range 3-5°C"

    # Most temps should be in 2-6°C range (within 2 std of mean=4, std=0.5)
    in_range = sum(1 for t in temps if 2.0 <= t <= 6.0)
    assert in_range > 90, f"Only {in_range}/100 temps in expected range [2,6]"

    print("test_normal_temperature_distribution PASSED")


def test_anomaly_injection():
    """Test anomaly injection."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    # Generate normal readings first
    normal_readings = [sim.generate_reading(fridge_id=1, probe_id=1) for _ in range(5)]

    # Inject spike anomaly
    sim.inject_anomaly(fridge_id=1, anomaly_type="spike")

    # Generate readings with anomaly
    anomaly_readings = [sim.generate_reading(fridge_id=1, probe_id=1) for _ in range(5)]

    # Anomaly readings should be warmer (spike adds ~3°C to base of 4°C)
    normal_avg = sum(r.temperature for r in normal_readings) / len(normal_readings)
    anomaly_avg = sum(r.temperature for r in anomaly_readings) / len(anomaly_readings)

    # Anomaly should be noticeably warmer
    assert anomaly_avg > normal_avg + 1.0, \
        f"Anomaly avg {anomaly_avg} should be > normal avg {normal_avg} + 1°C"

    print("test_anomaly_injection PASSED")


def test_clear_anomaly():
    """Test clearing anomaly state."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    # Inject and then clear anomaly
    sim.inject_anomaly(fridge_id=1, anomaly_type="spike")
    sim.clear_anomaly(fridge_id=1)

    # After clearing, should generate normal temps
    reading = sim.generate_reading(fridge_id=1, probe_id=1)
    assert 2.0 < reading.temperature < 6.0, \
        f"Temperature after clearing anomaly should be normal, got {reading.temperature}"

    print("test_clear_anomaly PASSED")


def test_get_current_temp():
    """Test getting current temperature for a fridge."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    temp = sim.get_current_temp(fridge_id=1)

    # Should return average across all probes
    assert isinstance(temp, float)
    assert 0 < temp < 10

    print("test_get_current_temp PASSED")


def test_get_all_current_temps():
    """Test getting temperatures for all fridges."""
    sim = FridgeSimulator(num_fridges=6, probes_per_fridge=3, seed=42)

    temps = sim.get_all_current_temps()

    assert len(temps) == 6, f"Expected 6 fridges, got {len(temps)}"

    for fridge_id in range(1, 7):
        assert fridge_id in temps, f"Fridge {fridge_id} missing from temps"
        assert 0 < temps[fridge_id] < 10, \
            f"Fridge {fridge_id} temp {temps[fridge_id]} out of expected range"

    print("test_get_all_current_temps PASSED")


if __name__ == "__main__":
    test_generate_reading()
    test_generate_time_series()
    test_normal_temperature_distribution()
    test_anomaly_injection()
    test_clear_anomaly()
    test_get_current_temp()
    test_get_all_current_temps()
    print("\nAll fridge simulator tests passed!")