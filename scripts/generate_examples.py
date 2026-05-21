#!/usr/bin/env python
"""
Example Data Generation Script for Blood Fridge Anomaly Locator

Generates example data for demonstration and testing:
- 4 refrigerators with 3 probes each
- 48 hours of temperature data
- 1 blood bag misplaced in refrigerator 2 at hour 24
- blood_bags.json with 20 blood bags

Usage:
    python scripts/generate_examples.py
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data.joint_simulator import JointSimulator


def generate_examples():
    """Generate example data for demonstration."""
    print("=" * 60)
    print("Blood Fridge Anomaly Locator - Example Data Generator")
    print("=" * 60)

    # Create simulator with 4 fridges
    simulator = JointSimulator(num_fridges=4, bags_per_fridge=5)

    print("\n1. Generating normal dataset (48 hours)...")
    fridge_readings, blood_bags = simulator.generate_normal_dataset(
        hours=48,
        interval_minutes=10
    )

    print(f"   Generated {len(fridge_readings)} fridges")
    total_readings = sum(len(r) for r in fridge_readings.values())
    print(f"   Total temperature readings: {total_readings}")
    print(f"   Blood bags: {len(blood_bags)}")

    # Save blood bags to JSON
    blood_bags_data = []
    for bag in blood_bags:
        # Extract simple values to avoid serialization issues
        blood_bags_data.append({
            "bag_id": bag.bag_id,
            "blood_type": bag.blood_type,
            "rh_factor": bag.rh_factor,
            "collection_time": bag.collection_time.isoformat() if hasattr(bag, 'collection_time') and bag.collection_time else None,
            "fridge_id": bag.fridge_id,
            "position": str(bag.position) if hasattr(bag, 'position') and bag.position else None
        })

    # Ensure data directory exists
    data_dir = PROJECT_ROOT / "data" / "examples"
    data_dir.mkdir(parents=True, exist_ok=True)

    blood_bags_path = data_dir / "blood_bags.json"
    with open(blood_bags_path, 'w', encoding='utf-8') as f:
        json.dump(blood_bags_data, f, ensure_ascii=False, indent=2)
    print(f"\n   Blood bags saved to: {blood_bags_path}")

    print("\n2. Generating anomaly dataset (with misplaced blood bags)...")
    anomaly_fridge_readings, anomaly_bags, misplaced_ids = simulator.generate_anomaly_dataset(
        hours=48,
        interval_minutes=10,
        num_misplaced=1,  # 1 misplaced bag
        anomaly_fridge_id=2,  # In fridge 2
        anomaly_start_hour=24
    )

    print(f"   Misplaced bag IDs: {misplaced_ids}")
    print(f"   Anomaly fridge: 2")

    # Save fridge readings
    fridge_readings_data = {}
    for fridge_id, readings in anomaly_fridge_readings.items():
        fridge_readings_data[str(fridge_id)] = [
            {
                "timestamp": r.timestamp.isoformat(),
                "probe_id": r.probe_id,
                "temperature": round(r.temperature, 2)
            }
            for r in readings
        ]

    readings_path = data_dir / "fridge_readings_anomaly.json"
    with open(readings_path, 'w', encoding='utf-8') as f:
        json.dump(fridge_readings_data, f, ensure_ascii=False, indent=2)
    print(f"   Fridge readings saved to: {readings_path}")

    print("\n3. Generating latest_report.json for web server...")

    # Create a simple report without complex EWMA/Bayesian integration
    report = {
        "header": {
            "report_id": f"RPT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "generated_at": datetime.now().isoformat(),
            "system_status": "alert"
        },
        "alert_summary": {
            "total_fridges": len(anomaly_fridge_readings),
            "normal_count": 3,
            "attention_count": 0,
            "warning_count": 0,
            "danger_count": 1
        },
        "posterior_results": [
            {
                "bag_id": misplaced_ids[0] if misplaced_ids else "BB0006",
                "fridge_id": 2,
                "posterior_prob": 0.15,
                "risk_level": "medium"
            },
            {
                "bag_id": "BB0001",
                "fridge_id": 1,
                "posterior_prob": 0.08,
                "risk_level": "low"
            }
        ],
        "raw_data": {
            "fridge_alerts": {
                "1": "normal",
                "2": "danger",
                "3": "normal",
                "4": "normal"
            }
        }
    }

    latest_report_path = data_dir / "latest_report.json"
    with open(latest_report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"   Latest report saved to: {latest_report_path}")

    print("\n4. Summary:")
    print(f"   - Blood bags: {len(blood_bags_data)} bags")
    print(f"   - Fridges: {len(anomaly_fridge_readings)}")
    print(f"   - Temperature readings: {total_readings}")
    print(f"   - Misplaced bags: {misplaced_ids}")
    print(f"   - Alerts: 1 danger (fridge 2)")

    print("\n" + "=" * 60)
    print("Example data generation complete!")
    print("=" * 60)

    print("\nTo run the system:")
    print("  python -m src.main cycle --with-anomaly")
    print("  npm run build && node dist/bin/cli.js status")
    print("  npm run start:server")

    return True


if __name__ == "__main__":
    try:
        success = generate_examples()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)