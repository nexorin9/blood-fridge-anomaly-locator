"""Joint simulator for combined fridge temperature and blood bag data.

Generates correlated data where blood bag misplacement causes temperature anomalies.
"""

import random
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Tuple
from .fridge_simulator import FridgeSimulator
from .blood_bag_simulator import BloodBagSimulator
from .models import FridgeReading, BloodBag


class JointSimulator:
    """Generates correlated fridge temperature + blood bag position data.

    The key correlation: when a blood bag is misplaced, it causes a characteristic
    temperature anomaly pattern (gradual warming) in the fridge where it's stored.
    """

    def __init__(self, num_fridges: int = 6, bags_per_fridge: int = 5,
                 seed: Optional[int] = None):
        """Initialize joint simulator.

        Args:
            num_fridges: Number of refrigerators
            bags_per_fridge: Average bags per fridge
            seed: Random seed for reproducibility
        """
        self.num_fridges = num_fridges
        self.bags_per_fridge = bags_per_fridge
        if seed is not None:
            random.seed(seed)

        self.fridge_sim = FridgeSimulator(
            num_fridges=num_fridges,
            probes_per_fridge=3,
            seed=seed
        )
        self.bag_sim = BloodBagSimulator(
            num_fridges=num_fridges,
            bags_per_fridge=bags_per_fridge,
            seed=seed
        )

        # Track which bags are actually misplaced (ground truth)
        self._misplaced_bags: Dict[str, int] = {}  # bag_id -> actual_wrong_fridge_id

    def generate_normal_dataset(self, hours: int = 48,
                                interval_minutes: int = 5
                                ) -> Tuple[Dict[int, List[FridgeReading]], List[BloodBag]]:
        """Generate normal operation data with no anomalies.

        Returns:
            Tuple of (fridge_readings_dict, blood_bags_list)
            fridge_readings_dict: {fridge_id: [FridgeReading, ...]}
            blood_bags_list: List of BloodBag objects
        """
        # Generate blood bags (all correctly placed)
        bags = self.bag_sim.generate_bags()
        self._misplaced_bags.clear()

        # Generate temperature readings for each fridge
        fridge_readings: Dict[int, List[FridgeReading]] = {}

        for fridge_id in range(1, self.num_fridges + 1):
            series = self.fridge_sim.generate_time_series(
                fridge_id=fridge_id,
                hours=hours,
                interval_minutes=interval_minutes,
                start_time=datetime.now() - timedelta(hours=hours)
            )
            fridge_readings[fridge_id] = series.readings

        return fridge_readings, bags

    def generate_anomaly_dataset(self, hours: int = 48,
                                  interval_minutes: int = 5,
                                  num_misplaced: int = 1,
                                  anomaly_fridge_id: Optional[int] = None,
                                  anomaly_start_hour: int = 24
                                  ) -> Tuple[Dict[int, List[FridgeReading]],
                                             List[BloodBag],
                                             List[str]]:
        """Generate data with injected anomaly (misplaced blood bag).

        Args:
            hours: Duration of data to generate
            interval_minutes: Reading interval
            num_misplaced: Number of bags to mark as misplaced
            anomaly_fridge_id: Which fridge should have the temperature anomaly
            anomaly_start_hour: When the anomaly starts (hours from start)

        Returns:
            Tuple of (fridge_readings_dict, blood_bags_list, misplaced_bag_ids)
        """
        # Generate blood bags and inject misplacement
        bags = self.bag_sim.generate_bags()
        misplaced = self.bag_sim.inject_misplacement(num_misplaced)
        misplaced_bag_ids = [b.bag_id for b in misplaced]

        # Track ground truth: which wrong fridge each misplaced bag is in
        for bag in misplaced:
            self._misplaced_bags[bag.bag_id] = bag.fridge_id

        # Determine which fridge will show anomaly
        if anomaly_fridge_id is None:
            anomaly_fridge_id = random.choice([b.fridge_id for b in misplaced])

        # Generate temperature readings with anomaly
        fridge_readings: Dict[int, List[FridgeReading]] = {}

        for fridge_id in range(1, self.num_fridges + 1):
            is_anomaly_fridge = (fridge_id == anomaly_fridge_id)

            if is_anomaly_fridge:
                # This fridge has the misplaced bag causing anomaly
                series = self.fridge_sim.generate_time_series(
                    fridge_id=fridge_id,
                    hours=hours,
                    interval_minutes=interval_minutes,
                    start_time=datetime.now() - timedelta(hours=hours),
                    anomaly_fridge_id=anomaly_fridge_id,
                    anomaly_type="drift",
                    anomaly_start_hour=anomaly_start_hour
                )
            else:
                # Normal fridge
                series = self.fridge_sim.generate_time_series(
                    fridge_id=fridge_id,
                    hours=hours,
                    interval_minutes=interval_minutes,
                    start_time=datetime.now() - timedelta(hours=hours)
                )

            fridge_readings[fridge_id] = series.readings

        return fridge_readings, bags, misplaced_bag_ids

    def get_ground_truth(self) -> Dict[str, int]:
        """Get ground truth mapping of misplaced bags to their actual wrong fridge.

        Returns:
            Dict {bag_id: wrong_fridge_id} for all misplaced bags
        """
        return self._misplaced_bags.copy()

    def get_latest_readings(self) -> Dict[int, float]:
        """Get the latest temperature reading for each fridge."""
        return self.fridge_sim.get_all_current_temps()