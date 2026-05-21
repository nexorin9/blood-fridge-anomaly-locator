"""Unit tests for EWMA baseline modeling."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.ewma.baseline import EwmaBaseline, EwmaStats
from datetime import datetime, timedelta


def test_ewma_baseline_init():
    """Test EwmaBaseline initialization."""
    baseline = EwmaBaseline(lambda_=0.3)

    assert baseline.lambda_ == 0.3
    assert len(baseline.fridge_stats) == 0
    assert not baseline.is_baseline_built()

    print("test_ewma_baseline_init PASSED")


def test_ewma_stats_init():
    """Test EwmaStats initialization."""
    stats = EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)

    assert stats.fridge_id == 1
    assert stats.center_line == 4.0
    assert stats.sigma == 0.5
    assert stats.lambda_ == 0.3
    assert stats.ucl > stats.center_line  # UCL should be above CL
    assert stats.lcl < stats.center_line  # LCL should be below CL

    print("test_ewma_stats_init PASSED")


def test_ewma_stats_control_limits():
    """Test that control limits are calculated correctly."""
    stats = EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)

    # UCL = CL + 3 * sigma * sqrt(lambda / (2 - lambda))
    # = 4.0 + 3 * 0.5 * sqrt(0.3 / 1.7)
    # = 4.0 + 1.5 * sqrt(0.176)
    # = 4.0 + 1.5 * 0.42
    # = 4.0 + 0.63 = 4.63
    expected_ucl = stats.center_line + 3 * stats.sigma * ((stats.lambda_ / (2 - stats.lambda_)) ** 0.5)
    expected_lcl = stats.center_line - 3 * stats.sigma * ((stats.lambda_ / (2 - stats.lambda_)) ** 0.5)

    assert abs(stats.ucl - expected_ucl) < 0.01
    assert abs(stats.lcl - expected_lcl) < 0.01

    print("test_ewma_stats_control_limits PASSED")


def test_add_reading():
    """Test adding readings to EWMA stats."""
    stats = EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)

    # First reading
    stats.add_reading(datetime.now(), 4.0)
    assert stats.current_ewma == 4.0
    assert stats.reading_count == 1

    # Second reading - EWMA = lambda * X + (1-lambda) * E_prev
    stats.add_reading(datetime.now(), 4.2)
    expected_ewma = 0.3 * 4.2 + 0.7 * 4.0  # = 1.26 + 2.8 = 4.06
    assert abs(stats.current_ewma - expected_ewma) < 0.01

    print("test_add_reading PASSED")


def test_get_deviation():
    """Test deviation calculation."""
    stats = EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)

    stats.add_reading(datetime.now(), 4.5)
    deviation = stats.get_deviation()

    # deviation = (current_ewma - center_line) / sigma
    assert abs(deviation - (stats.current_ewma - 4.0) / 0.5) < 0.01

    print("test_get_deviation PASSED")


def test_is_within_control():
    """Test control limit checking."""
    stats = EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)

    # Normal reading within control limits
    stats.add_reading(datetime.now(), 4.1)
    assert stats.is_within_control() is True

    print("test_is_within_control PASSED")


def test_build_baseline():
    """Test building baseline from normal data."""
    baseline = EwmaBaseline(lambda_=0.3)

    # Normal data: temperatures around 4°C with small variation
    normal_data = {
        1: [(datetime.now() - timedelta(hours=i), 4.0 + (hash(str(i)) % 10 - 5) * 0.05)
            for i in range(100)],
    }

    baseline.build_baseline(normal_data)

    assert baseline.is_baseline_built()
    assert 1 in baseline.fridge_stats

    stats = baseline.get_stats(1)
    assert stats is not None
    assert 3.5 < stats.center_line < 4.5

    print("test_build_baseline PASSED")


def test_get_control_status():
    """Test getting control status."""
    baseline = EwmaBaseline(lambda_=0.3)

    # Build baseline with normal data
    normal_data = {
        1: [(datetime.now() - timedelta(hours=i), 4.0 + (hash(str(i)) % 10 - 5) * 0.05)
            for i in range(50)],
    }
    baseline.build_baseline(normal_data)

    # Add normal reading
    baseline.add_reading(1, datetime.now(), 4.1)
    status = baseline.get_control_status(1)

    assert status in ["normal", "above_ucl", "below_lcl", "warning"]

    print("test_get_control_status PASSED")


def test_get_control_limits():
    """Test getting control limits."""
    baseline = EwmaBaseline(lambda_=0.3)

    normal_data = {
        1: [(datetime.now() - timedelta(hours=i), 4.0) for i in range(20)],
    }
    baseline.build_baseline(normal_data)

    lcl, cl, ucl = baseline.get_control_limits(1)

    assert lcl < cl < ucl
    assert 3.5 < cl < 4.5  # Center line should be around 4

    print("test_get_control_limits PASSED")


def test_get_deviation():
    """Test getting deviation from baseline."""
    baseline = EwmaBaseline(lambda_=0.3)

    normal_data = {
        1: [(datetime.now() - timedelta(hours=i), 4.0) for i in range(20)],
    }
    baseline.build_baseline(normal_data)

    # Add a reading slightly above normal
    baseline.add_reading(1, datetime.now(), 4.3)
    deviation = baseline.get_deviation(1)

    # Should be positive deviation
    assert deviation > 0

    print("test_get_deviation PASSED")


def test_get_current_ewma():
    """Test getting current EWMA value."""
    baseline = EwmaBaseline(lambda_=0.3)

    normal_data = {
        1: [(datetime.now() - timedelta(hours=i), 4.0) for i in range(20)],
    }
    baseline.build_baseline(normal_data)

    current_ewma = baseline.get_current_ewma(1)

    # Should be around 4 after building baseline
    assert 3.5 < current_ewma < 4.5

    print("test_get_current_ewma PASSED")


if __name__ == "__main__":
    test_ewma_baseline_init()
    test_ewma_stats_init()
    test_ewma_stats_control_limits()
    test_add_reading()
    test_get_deviation()
    test_is_within_control()
    test_build_baseline()
    test_get_control_status()
    test_get_control_limits()
    test_get_deviation()
    test_get_current_ewma()
    print("\nAll EWMA baseline tests passed!")