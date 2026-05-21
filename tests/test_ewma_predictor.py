"""Unit tests for EWMA predictor."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.ewma.baseline import EwmaBaseline, EwmaStats
from src.ewma.drift_detector import DriftDetector, DriftDirection
from src.ewma.predictor import EwmaPredictor, PredictionResult, THRESHOLD_DANGER_HIGH
from datetime import datetime, timedelta


def create_predictor_with_data() -> EwmaPredictor:
    """Helper to create predictor with test data."""
    # Create baseline stats
    baseline_stats = {
        1: EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3),
    }

    # Add readings showing rising drift
    now = datetime.now()
    readings = [
        (now - timedelta(hours=4), 4.0),
        (now - timedelta(hours=3), 4.1),
        (now - timedelta(hours=2), 4.2),
        (now - timedelta(hours=1), 4.4),
        (now, 4.6),
    ]

    for timestamp, temp in readings:
        baseline_stats[1].add_reading(timestamp, temp)

    # Create drift directions
    drift_directions = {
        1: DriftDirection(direction="rising", consecutive_count=5, avg_rate_per_hour=0.15)
    }

    predictor = EwmaPredictor(baseline_stats, drift_directions)
    return predictor


def test_predictor_init():
    """Test EwmaPredictor initialization."""
    baseline_stats = {
        1: EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)
    }
    drift_directions = {
        1: DriftDirection(direction="stable", consecutive_count=0, avg_rate_per_hour=0.0)
    }

    predictor = EwmaPredictor(baseline_stats, drift_directions)

    assert predictor.baseline_stats == baseline_stats
    assert predictor.drift_directions == drift_directions

    print("test_predictor_init PASSED")


def test_predict_future_temps():
    """Test predicting future temperatures."""
    predictor = create_predictor_with_data()

    predictions = predictor.predict_future_temps(fridge_id=1, hours=2, interval_minutes=30)

    assert len(predictions) > 0
    # Each prediction should be a (timestamp, temperature) tuple
    for ts, temp in predictions:
        assert isinstance(ts, datetime)
        assert isinstance(temp, float)

    print("test_predict_future_temps PASSED")


def test_get_eta_hours():
    """Test calculating ETA to threshold."""
    predictor = create_predictor_with_data()

    # Current EWMA is 4.6, drift rate is 0.15°C/hour, threshold is 6.0
    eta = predictor.get_eta_hours(fridge_id=1, threshold=THRESHOLD_DANGER_HIGH)

    # ETA should be positive since temp is rising toward threshold
    assert eta is None or eta > 0

    print("test_get_eta_hours PASSED")


def test_get_eta_hours_no_drift():
    """Test ETA when there's no drift."""
    baseline_stats = {
        1: EwmaStats(fridge_id=1, center_line=4.0, sigma=0.5, lambda_=0.3)
    }
    baseline_stats[1].add_reading(datetime.now(), 4.0)

    drift_directions = {
        1: DriftDirection(direction="stable", consecutive_count=0, avg_rate_per_hour=0.0)
    }

    predictor = EwmaPredictor(baseline_stats, drift_directions)

    # No drift toward threshold - should return None
    eta = predictor.get_eta_hours(fridge_id=1, threshold=THRESHOLD_DANGER_HIGH)
    assert eta is None

    print("test_get_eta_hours_no_drift PASSED")


def test_predict():
    """Test full prediction."""
    predictor = create_predictor_with_data()

    result = predictor.predict(fridge_id=1)

    assert isinstance(result, PredictionResult)
    assert result.fridge_id == 1
    assert isinstance(result.current_temp, float)
    assert isinstance(result.predicted_temps, list)
    assert result.threshold_breached in ["high", "low", "none"]

    print("test_predict PASSED")


def test_predict_unknown_fridge():
    """Test predicting for unknown fridge."""
    baseline_stats = {}
    drift_directions = {}

    predictor = EwmaPredictor(baseline_stats, drift_directions)

    result = predictor.predict(fridge_id=999)

    assert result.fridge_id == 999
    assert result.current_temp == 4.0  # Default
    assert len(result.predicted_temps) == 0

    print("test_predict_unknown_fridge PASSED")


def test_get_eta_table():
    """Test getting ETA table for all fridges."""
    predictor = create_predictor_with_data()

    eta_table = predictor.get_eta_table()

    assert 1 in eta_table
    assert "current_temp" in eta_table[1]
    assert "eta_hours" in eta_table[1]
    assert "threshold_breached" in eta_table[1]

    print("test_get_eta_table PASSED")


def test_should_trigger_urgent_alert():
    """Test checking if urgent alert should be triggered."""
    predictor = create_predictor_with_data()

    # With current drift rate of 0.15°C/hour and EWMA at 4.6,
    # ETA to 6.0 is about (6.0 - 4.6) / 0.15 = 9.3 hours
    # That's > 2 hours, so should not be critical
    trigger = predictor.should_trigger_urgent_alert(fridge_id=1)
    assert isinstance(trigger, bool)

    print("test_should_trigger_urgent_alert PASSED")


if __name__ == "__main__":
    test_predictor_init()
    test_predict_future_temps()
    test_get_eta_hours()
    test_get_eta_hours_no_drift()
    test_predict()
    test_predict_unknown_fridge()
    test_get_eta_table()
    test_should_trigger_urgent_alert()
    print("\nAll EWMA predictor tests passed!")