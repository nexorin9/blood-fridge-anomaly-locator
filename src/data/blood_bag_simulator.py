"""Simulator for blood bag position mapping.

Manages the inventory of blood bags with their locations in refrigerators,
including support for injecting intentional misplacement for testing.
"""

import random
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from .models import BloodBag, BloodBagPosition


BLOOD_TYPES = ["A", "B", "AB", "O"]
RH_FACTORS = ["+", "-"]


class BloodBagSimulator:
    """Simulates blood bag inventory and position tracking.

    Each blood bag has:
    - Unique RFID/ID
    - Blood type (A/B/AB/O) and Rh factor (+/-)
    - Collection timestamp
    - Refrigerator location (fridge_id)
    - Position within fridge (shelf/layer/slot)
    """

    def __init__(self, num_fridges: int = 6, bags_per_fridge: int = 5,
                 seed: Optional[int] = None):
        """Initialize blood bag simulator.

        Args:
            num_fridges: Number of refrigerators in the blood bank
            bags_per_fridge: Average number of bags per fridge
            seed: Random seed for reproducibility
        """
        self.num_fridges = num_fridges
        self.bags_per_fridge = bags_per_fridge
        if seed is not None:
            random.seed(seed)

        self._bags: Dict[str, BloodBag] = {}
        self._next_bag_id = 1

    def generate_bags(self) -> List[BloodBag]:
        """Generate a population of blood bags.

        Returns:
            List of BloodBag objects with random positions across fridges
        """
        bags = []
        total_bags = self.num_fridges * self.bags_per_fridge

        for i in range(total_bags):
            bag_id = f"BB{i+1:04d}"
            blood_type = random.choice(BLOOD_TYPES)
            rh_factor = random.choice(RH_FACTORS)
            collection_time = datetime.now() - timedelta(
                days=random.randint(1, 14),
                hours=random.randint(0, 23)
            )

            # Assign to random fridge
            fridge_id = random.randint(1, self.num_fridges)
            position = self._generate_random_position()

            bag = BloodBag(
                bag_id=bag_id,
                blood_type=blood_type,
                rh_factor=rh_factor,
                collection_time=collection_time,
                fridge_id=fridge_id,
                position=position,
                is_suspicious=False
            )

            self._bags[bag_id] = bag
            bags.append(bag)

        return bags

    def _generate_random_position(self) -> BloodBagPosition:
        """Generate a random position within a fridge."""
        return BloodBagPosition(
            shelf=random.randint(1, 4),
            layer=random.randint(1, 3),
            slot=random.randint(1, 6)
        )

    def inject_misplacement(self, num_misplaced: int = 1) -> List[BloodBag]:
        """Randomly mark some bags as misplaced (for testing Bayesian localization).

        This simulates the scenario where a blood bag is stored in the wrong fridge
        or in a wrong position that causes temperature anomalies.

        Args:
            num_misplaced: Number of bags to mark as suspicious/misplaced

        Returns:
            List of bags that were marked as suspicious
        """
        if not self._bags:
            raise ValueError("No bags generated yet. Call generate_bags() first.")

        all_bags = list(self._bags.values())
        non_suspicious = [b for b in all_bags if not b.is_suspicious]

        if num_misplaced > len(non_suspicious):
            num_misplaced = len(non_suspicious)

        misplaced = random.sample(non_suspicious, num_misplaced)

        for bag in misplaced:
            bag.is_suspicious = True
            # Move to a different fridge than assigned
            original_fridge = bag.fridge_id
            possible_fridges = [f for f in range(1, self.num_fridges + 1) if f != original_fridge]
            bag.fridge_id = random.choice(possible_fridges)
            bag.position = self._generate_random_position()

        return misplaced

    def get_bag(self, bag_id: str) -> Optional[BloodBag]:
        """Get a specific bag by ID."""
        return self._bags.get(bag_id)

    def get_all_bags(self) -> List[BloodBag]:
        """Get all bags."""
        return list(self._bags.values())

    def get_bags_by_fridge(self, fridge_id: int) -> List[BloodBag]:
        """Get all bags stored in a specific fridge."""
        return [b for b in self._bags.values() if b.fridge_id == fridge_id]

    def get_suspicious_bags(self) -> List[BloodBag]:
        """Get all bags marked as suspicious/misplaced."""
        return [b for b in self._bags.values() if b.is_suspicious]

    def bags_to_dict(self) -> List[Dict]:
        """Export all bags as list of dictionaries for JSON serialization."""
        return [
            {
                "bag_id": b.bag_id,
                "blood_type": b.blood_type,
                "rh_factor": b.rh_factor,
                "collection_time": b.collection_time.isoformat(),
                "fridge_id": b.fridge_id,
                "position": b.position.to_dict(),
                "is_suspicious": b.is_suspicious
            }
            for b in self._bags.values()
        ]