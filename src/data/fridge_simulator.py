"""Simulator for blood fridge temperature data.

Generates realistic temperature readings for blood bank refrigerators,
including normal fluctuations and anomaly injection (sudden changes, drifts).
"""

import random
import math
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from .models import FridgeReading, TemperatureTimeSeries


class FridgeSimulator:
    """Simulates temperature sensor data for blood bank refrigerators.

    Normal blood bank refrigerators operate at 4°C (2-6°C range per AABB standards).
    This simulator generates realistic temperature data with normal variation and
    optionally injects anomalies for testing detection algorithms.
    """

    NORMAL_MEAN = 4.0  # Celsius
    NORMAL_STD = 0.5   # Standard deviation for normal fluctuation

    def __init__(self, num_fridges: int = 6, probes_per_fridge: int = 3,
                 seed: Optional[int] = None):
        """Initialize the fridge simulator.

        Args:
            num_fridges: Number of refrigerators to simulate (default 4-8)
            probes_per_fridge: Number of temperature probes per fridge (default 3)
            seed: Random seed for reproducibility
        """
        self.num_fridges = num_fridges
        self.probes_per_fridge = probes_per_fridge
        if seed is not None:
            random.seed(seed)

        # Track anomaly injection state per fridge
        self._anomaly_state: Dict[int, Dict] = {}

    def generate_reading(self, fridge_id: int, probe_id: int,
                        timestamp: Optional[datetime] = None) -> FridgeReading:
        """Generate a single temperature reading.

        Args:
            fridge_id: ID of the fridge (1 to num_fridges)
            probe_id: ID of the probe within the fridge (1 to probes_per_fridge)
            timestamp: Optional timestamp, defaults to now

        Returns:
            FridgeReading with temperature value
        """
        if timestamp is None:
            timestamp = datetime.now()

        temp = self._generate_temperature(fridge_id, probe_id)

        return FridgeReading(
            timestamp=timestamp,
            fridge_id=fridge_id,
            probe_id=probe_id,
            temperature=temp
        )

    def _generate_temperature(self, fridge_id: int, probe_id: int) -> float:
        """Generate temperature based on current fridge state.

        Handles both normal operation and anomaly injection.
        """
        if fridge_id not in self._anomaly_state:
            self._anomaly_state[fridge_id] = {
                "active": False,
                "type": None,  # "spike", "drift", "none"
                "start_time": None,
                "base_temp": self.NORMAL_MEAN,
            }

        state = self._anomaly_state[fridge_id]

        if not state["active"]:
            # Normal operation: N(4, 0.5)
            return random.gauss(self.NORMAL_MEAN, self.NORMAL_STD)
        else:
            # Anomaly mode
            anomaly_type = state["type"]
            if anomaly_type == "spike":
                # Sudden temperature jump
                return random.gauss(state["base_temp"] + 3.0, 0.3)
            elif anomaly_type == "drift":
                # Gradual temperature increase over time
                elapsed = (datetime.now() - state["start_time"]).total_seconds() / 3600
                drift = min(elapsed * 0.5, 4.0)  # Max 4°C drift over time
                return random.gauss(state["base_temp"] + drift, 0.3)
            else:
                return random.gauss(self.NORMAL_MEAN, self.NORMAL_STD)

    def generate_time_series(self, fridge_id: int, hours: int = 48,
                            interval_minutes: int = 5,
                            start_time: Optional[datetime] = None,
                            anomaly_fridge_id: Optional[int] = None,
                            anomaly_type: str = "drift",
                            anomaly_start_hour: int = 24
                            ) -> TemperatureTimeSeries:
        """Generate a time series of temperature readings.

        Args:
            fridge_id: ID of the fridge to generate data for
            hours: Total duration of the time series
            interval_minutes: Interval between readings
            start_time: Start time, defaults to now - hours
            anomaly_fridge_id: If set, inject anomaly into this fridge
            anomaly_type: Type of anomaly ("spike" or "drift")
            anomaly_start_hour: Hour at which to start the anomaly

        Returns:
            TemperatureTimeSeries with readings
        """
        if start_time is None:
            start_time = datetime.now() - timedelta(hours=hours)

        if anomaly_fridge_id is not None and fridge_id == anomaly_fridge_id:
            self._anomaly_state[fridge_id] = {
                "active": True,
                "type": anomaly_type,
                "start_time": start_time + timedelta(hours=anomaly_start_hour),
                "base_temp": self.NORMAL_MEAN,
            }

        series = TemperatureTimeSeries(fridge_id=fridge_id)
        num_readings = (hours * 60) // interval_minutes

        for i in range(num_readings):
            timestamp = start_time + timedelta(minutes=i * interval_minutes)

            for probe_id in range(1, self.probes_per_fridge + 1):
                # Check if anomaly should start
                if anomaly_fridge_id == fridge_id and anomaly_type == "drift":
                    if timestamp >= self._anomaly_state[fridge_id]["start_time"]:
                        self._anomaly_state[fridge_id]["active"] = True
                    else:
                        self._anomaly_state[fridge_id]["active"] = False

                reading = self.generate_reading(fridge_id, probe_id, timestamp)
                series.add_reading(reading)

        return series

    def get_current_temp(self, fridge_id: int) -> float:
        """Get the current temperature for a fridge (latest reading from each probe)."""
        temps = []
        for probe_id in range(1, self.probes_per_fridge + 1):
            reading = self.generate_reading(fridge_id, probe_id)
            temps.append(reading.temperature)
        return sum(temps) / len(temps)

    def get_all_current_temps(self) -> Dict[int, float]:
        """Get current temperatures for all fridges."""
        return {fid: self.get_current_temp(fid) for fid in range(1, self.num_fridges + 1)}

    def inject_anomaly(self, fridge_id: int, anomaly_type: str = "spike") -> None:
        """Manually inject an anomaly into a fridge.

        Args:
            fridge_id: ID of the fridge to inject anomaly into
            anomaly_type: "spike" (sudden) or "drift" (gradual)
        """
        self._anomaly_state[fridge_id] = {
            "active": True,
            "type": anomaly_type,
            "start_time": datetime.now(),
            "base_temp": self.NORMAL_MEAN,
        }

    def clear_anomaly(self, fridge_id: int) -> None:
        """Clear anomaly state for a fridge."""
        if fridge_id in self._anomaly_state:
            self._anomaly_state[fridge_id] = {
                "active": False,
                "type": None,
                "start_time": None,
                "base_temp": self.NORMAL_MEAN,
            }