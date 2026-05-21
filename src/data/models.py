"""Data models for blood fridge anomaly locator."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class FridgeReading:
    """Single temperature reading from a fridge sensor."""
    timestamp: datetime
    fridge_id: int
    probe_id: int
    temperature: float  # Celsius


@dataclass
class TemperatureTimeSeries:
    """Time series of temperature readings for a fridge."""
    fridge_id: int
    readings: List[FridgeReading] = field(default_factory=list)

    def add_reading(self, reading: FridgeReading) -> None:
        self.readings.append(reading)

    def get_temps(self) -> List[float]:
        return [r.temperature for r in self.readings]

    def get_timestamps(self) -> List[datetime]:
        return [r.timestamp for r in self.readings]


@dataclass
class BloodBag:
    """Blood bag with identification and storage info."""
    bag_id: str
    blood_type: str  # A/B/AB/O
    rh_factor: str   # +/- (positive/negative)
    collection_time: datetime
    fridge_id: int
    position: "BloodBagPosition"
    is_suspicious: bool = False  # True if intentionally misplaced for testing


@dataclass
class BloodBagPosition:
    """Position of a blood bag within a fridge."""
    shelf: int   # rack/shelf number (1-based)
    layer: int   # layer within shelf (1-based)
    slot: int    # slot within layer (1-based)

    def __str__(self) -> str:
        return f"{self.shelf}-{self.layer}-{self.slot}"

    def to_dict(self) -> dict:
        return {"shelf": self.shelf, "layer": self.layer, "slot": self.slot}