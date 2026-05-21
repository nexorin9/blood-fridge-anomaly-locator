"""Unit tests for blood bag simulator."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data.blood_bag_simulator import BloodBagSimulator
from src.data.models import BloodBag


def test_generate_bags():
    """Test blood bag generation."""
    sim = BloodBagSimulator(num_fridges=6, bags_per_fridge=5, seed=42)
    bags = sim.generate_bags()

    # Should have 30 bags (6 fridges * 5 bags)
    assert len(bags) == 30, f"Expected 30 bags, got {len(bags)}"

    # Each bag should have valid fields
    for bag in bags:
        assert bag.bag_id.startswith("BB"), f"Invalid bag_id: {bag.bag_id}"
        assert bag.blood_type in ["A", "B", "AB", "O"], f"Invalid blood_type: {bag.blood_type}"
        assert bag.rh_factor in ["+", "-"], f"Invalid rh_factor: {bag.rh_factor}"
        assert bag.fridge_id >= 1 and bag.fridge_id <= 6
        assert bag.position.shelf >= 1 and bag.position.shelf <= 4
        assert bag.position.layer >= 1 and bag.position.layer <= 3
        assert bag.position.slot >= 1 and bag.position.slot <= 6

    print("test_generate_bags PASSED")


def test_inject_misplacement():
    """Test misplacement injection."""
    sim = BloodBagSimulator(num_fridges=6, bags_per_fridge=5, seed=42)
    bags = sim.generate_bags()

    # Inject misplacement
    misplaced = sim.inject_misplacement(num_misplaced=3)

    # Should return 3 misplaced bags
    assert len(misplaced) == 3, f"Expected 3 misplaced, got {len(misplaced)}"

    # All misplaced bags should be marked suspicious
    for bag in misplaced:
        assert bag.is_suspicious, f"Bag {bag.bag_id} should be suspicious"
        # Misplaced bags are stored in different fridge than their original assignment
        # (we can't easily check original, but we can verify suspicious flag)
        assert bag.blood_type in ["A", "B", "AB", "O"]

    print("test_inject_misplacement PASSED")


def test_get_suspicious_bags():
    """Test retrieving suspicious bags."""
    sim = BloodBagSimulator(num_fridges=6, bags_per_fridge=5, seed=42)
    bags = sim.generate_bags()

    # Before injection, no suspicious bags
    suspicious = sim.get_suspicious_bags()
    assert len(suspicious) == 0, f"Expected 0 suspicious before injection, got {len(suspicious)}"

    # After injection, should have suspicious bags
    sim.inject_misplacement(num_misplaced=2)
    suspicious = sim.get_suspicious_bags()
    assert len(suspicious) == 2, f"Expected 2 suspicious, got {len(suspicious)}"

    print("test_get_suspicious_bags PASSED")


def test_bags_to_dict():
    """Test JSON serialization of bags."""
    sim = BloodBagSimulator(num_fridges=6, bags_per_fridge=5, seed=42)
    bags = sim.generate_bags()

    result = sim.bags_to_dict()

    assert len(result) == 30, f"Expected 30 dict entries, got {len(result)}"

    # Check structure of first entry
    entry = result[0]
    assert "bag_id" in entry
    assert "blood_type" in entry
    assert "rh_factor" in entry
    assert "collection_time" in entry
    assert "fridge_id" in entry
    assert "position" in entry
    assert "is_suspicious" in entry

    print("test_bags_to_dict PASSED")


if __name__ == "__main__":
    test_generate_bags()
    test_inject_misplacement()
    test_get_suspicious_bags()
    test_bags_to_dict()
    print("\nAll blood bag simulator tests passed!")