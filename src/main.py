"""Main entry point for blood fridge anomaly detection and localization.

Integrates all modules:
- Data simulation (fridge temperatures, blood bag positions)
- EWMA control charts (drift detection, alerting)
- Bayesian localization (blood bag anomaly localization)
- LLM relocation suggestions
- Report generation

Usage:
    python -m src.main                    # Run single detection cycle
    python -m src.main --continuous 60   # Run continuously for 60 minutes
    python -m src.main --mode predict --fridge-id 2  # Predict ETA for fridge 2
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add project root to path for imports
# main.py is at blood-fridge-anomaly-locator/src/main.py
# PROJECT_ROOT is blood-fridge-anomaly-locator/
# We need PROJECT_ROOT in path so 'from src.data.x' works (src is under PROJECT_ROOT)
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data.joint_simulator import JointSimulator
from src.data.models import BloodBag, FridgeReading
from src.bayesian.posterior import PosteriorUpdater, BagPosterior
from src.ewma.baseline import EwmaBaseline
from src.ewma.drift_detector import DriftDetector, AlertLevel
from src.ewma.predictor import EwmaPredictor
from src.llm.generator import LLMRelocationGenerator
from src.reports.locator_report import LocatorReport, generate_report


class BloodFridgeLocator:
    """Main orchestrator for blood fridge anomaly detection and localization.

    Coordinates data simulation, EWMA detection, Bayesian localization,
    and LLM suggestion generation.
    """

    def __init__(self, num_fridges: int = 6, bags_per_fridge: int = 5,
                 seed: Optional[int] = None, use_llm: bool = True):
        """Initialize the blood fridge locator.

        Args:
            num_fridges: Number of refrigerators to simulate
            bags_per_fridge: Average number of blood bags per fridge
            seed: Random seed for reproducibility
            use_llm: Whether to use LLM for suggestions (fallback to template if False)
        """
        self.num_fridges = num_fridges
        self.bags_per_fridge = bags_per_fridge
        self.seed = seed

        # Initialize components
        self.joint_sim = JointSimulator(
            num_fridges=num_fridges,
            bags_per_fridge=bags_per_fridge,
            seed=seed
        )
        self.ewma_baseline = EwmaBaseline(lambda_=0.3)
        self.drift_detector: Optional[DriftDetector] = None
        self._predictor: Optional[EwmaPredictor] = None
        self.posterior_updater = PosteriorUpdater()
        self.llm_generator = LLMRelocationGenerator() if use_llm else None

        # Runtime state
        self.current_fridge_readings: Dict[int, List[FridgeReading]] = {}
        self.current_bags: List[BloodBag] = []
        self.baseline_built = False

        # Data directories
        self.data_dir = PROJECT_ROOT / "data"
        self.data_dir.mkdir(exist_ok=True)

    def build_baseline(self, hours: int = 48) -> None:
        """Build EWMA baseline from normal operation data.

        Args:
            hours: Duration of normal data to generate
        """
        logger.info(f"Building EWMA baseline from {hours}h of normal data...")

        # Generate normal dataset
        fridge_readings, bags = self.joint_sim.generate_normal_dataset(
            hours=hours,
            interval_minutes=5
        )

        # Convert to EWMA format
        normal_data: Dict[int, List[Tuple[datetime, float]]] = {}
        for fridge_id, readings in fridge_readings.items():
            normal_data[fridge_id] = [
                (r.timestamp, r.temperature) for r in readings
            ]

        # Build baseline
        self.ewma_baseline.build_baseline(normal_data)
        self.baseline_built = True

        # Initialize drift detector
        self.drift_detector = DriftDetector(self.ewma_baseline.get_all_stats())
        # Initialize predictor with drift detector
        self._predictor = EwmaPredictor(
            self.ewma_baseline.get_all_stats(),
            {fid: self.drift_detector.get_drift_direction(fid)
             for fid in self.ewma_baseline.get_all_stats().keys()}
        )

        logger.info(f"Baseline built for {len(normal_data)} fridges")

    def run_detection_cycle(self, with_anomaly: bool = False,
                          anomaly_fridge_id: Optional[int] = None
                          ) -> Dict:
        """Run a single detection cycle.

        Args:
            with_anomaly: Whether to inject anomaly into the data
            anomaly_fridge_id: Specific fridge to inject anomaly (random if None)

        Returns:
            Dict with detection results including alerts, localizations, suggestions
        """
        logger.info("Running detection cycle...")

        # Generate data (normal or with anomaly)
        if with_anomaly:
            fridge_readings, bags, misplaced_ids = self.joint_sim.generate_anomaly_dataset(
                hours=48,
                interval_minutes=5,
                num_misplaced=1,
                anomaly_fridge_id=anomaly_fridge_id,
                anomaly_start_hour=24
            )
            ground_truth = self.joint_sim.get_ground_truth()
        else:
            fridge_readings, bags = self.joint_sim.generate_normal_dataset(
                hours=48,
                interval_minutes=5
            )
            misplaced_ids = []
            ground_truth = {}

        self.current_fridge_readings = fridge_readings
        self.current_bags = bags

        # Reset baseline each cycle to properly detect anomalies
        self.baseline_built = False
        # Build baseline from normal reference data (first 24h of generated data)
        if not self.baseline_built:
            # Use first 24h of readings (normal period) to build baseline
            # For anomaly case, first 24h are normal before misplacement starts at hour 24
            normal_readings = {}
            for fid, readings in fridge_readings.items():
                # Split: first 24h for baseline, rest for detection
                baseline_readings = [r for r in readings
                                    if r.timestamp <= readings[0].timestamp + timedelta(hours=24)]
                normal_readings[fid] = baseline_readings

            normal_data_formatted = {
                fid: [(r.timestamp, r.temperature) for r in readings]
                for fid, readings in normal_readings.items()
            }

            self.ewma_baseline = EwmaBaseline(lambda_=0.3)
            self.ewma_baseline.build_baseline(normal_data_formatted)
            self.baseline_built = True

            # Initialize drift detector
            self.drift_detector = DriftDetector(self.ewma_baseline.get_all_stats())
            # Initialize predictor
            self._predictor = EwmaPredictor(
                self.ewma_baseline.get_all_stats(),
                {fid: self.drift_detector.get_drift_direction(fid)
                 for fid in self.ewma_baseline.get_all_stats().keys()}
            )

            # Add anomaly period readings (after baseline period) to EWMA
            # Note: build_baseline already added baseline period readings
            for fridge_id, readings in fridge_readings.items():
                # Only add readings AFTER the baseline period (hour 24 onwards)
                if len(normal_readings.get(fridge_id, [])) > 0:
                    baseline_end_time = normal_readings[fridge_id][-1].timestamp
                    for reading in readings:
                        if reading.timestamp > baseline_end_time:
                            self.ewma_baseline.add_reading(
                                fridge_id, reading.timestamp, reading.temperature
                            )

        # Step 1: EWMA drift detection
        alerts = self._detect_temperature_drifts()

        # Step 2: Bayesian localization (if alerts detected)
        localizations = []
        if alerts:
            localizations = self._localize_anomalous_bags()

        # Step 3: LLM suggestion generation
        suggestion = ""
        if localizations or alerts:
            suggestion = self._generate_suggestions(alerts, localizations)

        # Build result
        result = {
            "timestamp": datetime.now().isoformat(),
            "cycle_number": self._get_cycle_count(),
            "with_anomaly": with_anomaly,
            "ground_truth": ground_truth,
            "misplaced_bag_ids": misplaced_ids,
            "alerts": alerts,
            "localizations": localizations,
            "suggestion": suggestion,
            "fridge_summary": self._get_fridge_summary()
        }

        # Log to file
        self._log_cycle(result)

        logger.info(f"Detection cycle complete. Alerts: {len(alerts)}, "
                   f"Localizations: {len(localizations)}")

        return result

    def _detect_temperature_drifts(self) -> List[Dict]:
        """Detect temperature drifts using EWMA control charts.

        Returns:
            List of alert dicts for fridges with detected anomalies
        """
        if self.drift_detector is None:
            return []

        alerts = []
        all_fridges = self.ewma_baseline.get_all_stats().keys()

        for fridge_id in all_fridges:
            alert_level = self.drift_detector.get_alert_level(fridge_id)

            if alert_level != AlertLevel.NORMAL:
                alert_details = self.drift_detector.get_alert_details(fridge_id)
                alerts.append(alert_details)

        return alerts

    def _localize_anomalous_bags(self) -> List[Dict]:
        """Run Bayesian localization to identify most likely anomalous bags.

        Returns:
            List of localization results with posterior probabilities
        """
        if not self.current_bags or not self.current_fridge_readings:
            return []

        # Get baselines for each fridge
        fridge_baselines = {}
        fridge_stds = {}
        for fridge_id in self.current_fridge_readings.keys():
            stats = self.ewma_baseline.get_stats(fridge_id)
            if stats:
                fridge_baselines[fridge_id] = stats.center_line
                fridge_stds[fridge_id] = stats.sigma

        # Run Bayesian update
        posteriors = self.posterior_updater.posterior_update(
            self.current_bags,
            self.current_fridge_readings,
            fridge_baselines,
            fridge_stds
        )

        # Convert to dict format
        localizations = []
        for p in posteriors[:10]:  # Top 10
            localizations.append({
                "bag_id": p.bag_id,
                "fridge_id": p.fridge_id,
                "posterior_prob": round(p.posterior_prob, 4),
                "risk_level": p.risk_level
            })

        return localizations

    def _generate_suggestions(self, alerts: List[Dict],
                            localizations: List[Dict]) -> str:
        """Generate relocation suggestions using LLM or fallback template.

        Args:
            alerts: List of active alerts
            localizations: List of localization results

        Returns:
            Relocation suggestion string
        """
        if not self.llm_generator:
            return self._generate_template_suggestion(alerts, localizations)

        # Build fridge status dict
        all_fridges_status = {}
        for fridge_id in self.current_fridge_readings.keys():
            if self.drift_detector:
                all_fridges_status[fridge_id] = self.drift_detector.get_alert_level(fridge_id)
            else:
                all_fridges_status[fridge_id] = AlertLevel.NORMAL

        alert_fridge_ids = [a.get("fridge_id", 0) for a in alerts]

        try:
            suggestion = self.llm_generator.generate_suggestion(
                localization_results=localizations,
                alert_fridges=alert_fridge_ids,
                all_fridges_status=all_fridges_status
            )
            return suggestion
        except Exception as e:
            logger.warning(f"LLM suggestion failed: {e}, using template fallback")
            return self._generate_template_suggestion(alerts, localizations)

    def _generate_template_suggestion(self, alerts: List[Dict],
                                      localizations: List[Dict]) -> str:
        """Generate template-based suggestion when LLM is unavailable.

        Args:
            alerts: List of active alerts
            localizations: List of localization results

        Returns:
            Template-based suggestion string
        """
        if not alerts:
            return "冰箱运行正常，暂无调拨建议。"

        highest_alert = alerts[0].get("alert_level", "normal")
        alert_fridges = [a.get("fridge_id") for a in alerts]

        suggestion_parts = [
            f"## 调拨建议报告\n",
            f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
            f"告警冰箱: {', '.join(map(str, alert_fridges))}\n",
            f"最高告警级别: {highest_alert}\n",
        ]

        if localizations:
            suggestion_parts.append("\n### 可疑血袋（后验概率排序）:\n")
            for i, loc in enumerate(localizations[:5], 1):
                suggestion_parts.append(
                    f"{i}. 血袋 {loc['bag_id']} "
                    f"(冰箱 #{loc['fridge_id']}, 后验概率: {loc['posterior_prob']:.2%}, "
                    f"风险: {loc['risk_level']})\n"
                )

        suggestion_parts.append("\n### 建议操作:\n")
        if highest_alert == AlertLevel.DANGER:
            suggestion_parts.append("立即检查告警冰箱，建议转存高风险血袋。\n")
        elif highest_alert == AlertLevel.WARNING:
            suggestion_parts.append("2小时内检查冰箱，评估是否需要调拨。\n")
        else:
            suggestion_parts.append("加强监控频率，暂不需立即调拨。\n")

        return "".join(suggestion_parts)

    def _get_fridge_summary(self) -> Dict:
        """Get summary of all fridge statuses.

        Returns:
            Dict with fridge_id -> status info
        """
        summary = {}
        for fridge_id in self.current_fridge_readings.keys():
            stats = self.ewma_baseline.get_stats(fridge_id)
            if stats:
                deviation = stats.get_deviation()
                control_status = stats.get_control_status()
                alert_level = (self.drift_detector.get_alert_level(fridge_id)
                              if self.drift_detector else "normal")

                summary[fridge_id] = {
                    "current_temp": round(stats.current_ewma, 2),
                    "deviation_sigma": round(deviation, 2),
                    "control_status": control_status,
                    "alert_level": alert_level,
                    "control_limits": {
                        "lcl": round(stats.lcl, 2),
                        "cl": round(stats.center_line, 2),
                        "ucl": round(stats.ucl, 2)
                    }
                }
            else:
                summary[fridge_id] = {"status": "no_data"}

        return summary

    def _get_cycle_count(self) -> int:
        """Get the current detection cycle count."""
        log_file = self.data_dir / "run_log.json"
        if log_file.exists():
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs = json.load(f)
                    return len(logs) + 1
            except (json.JSONDecodeError, IOError):
                pass
        return 1

    def _log_cycle(self, result: Dict) -> None:
        """Log detection cycle result to file.

        Args:
            result: Detection cycle result dict
        """
        log_file = self.data_dir / "run_log.json"
        logs = []

        # Read existing logs
        if log_file.exists():
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs = json.load(f)
            except (json.JSONDecodeError, IOError):
                logs = []

        # Append new result
        logs.append(result)

        # Write back
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)

        logger.debug(f"Cycle result logged to {log_file}")

    def run_continuous(self, duration_minutes: int,
                     interval_seconds: int = 60) -> None:
        """Run detection continuously for a specified duration.

        Args:
            duration_minutes: How long to run (minutes)
            interval_seconds: Interval between detection cycles (seconds)
        """
        logger.info(f"Starting continuous mode: {duration_minutes} minutes, "
                   f"interval: {interval_seconds}s")

        end_time = datetime.now() + timedelta(minutes=duration_minutes)
        cycle_count = 0

        while datetime.now() < end_time:
            cycle_count += 1
            logger.info(f"--- Continuous cycle #{cycle_count} ---")

            # Run detection (randomly inject anomaly 20% of the time)
            with_anomaly = (cycle_count % 5 == 0)  # Every 5th cycle has anomaly

            result = self.run_detection_cycle(with_anomaly=with_anomaly)

            # Print brief summary
            alert_count = len(result.get("alerts", []))
            loc_count = len(result.get("localizations", []))
            logger.info(f"Cycle #{cycle_count}: {alert_count} alerts, {loc_count} localizations")

            # Wait for next cycle
            time.sleep(interval_seconds)

        logger.info(f"Continuous mode completed after {cycle_count} cycles")


def main():
    """Main entry point for CLI."""
    parser = argparse.ArgumentParser(
        description="Blood Fridge Anomaly Detection and Localization System"
    )

    parser.add_argument(
        "--num-fridges",
        type=int,
        default=6,
        help="Number of fridges to simulate"
    )
    parser.add_argument(
        "--bags-per-fridge",
        type=int,
        default=5,
        help="Average bags per fridge"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility"
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Disable LLM, use template only"
    )
    parser.add_argument(
        "--output",
        choices=["json", "text"],
        default="text",
        help="Output format"
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # cycle command
    cycle_parser = subparsers.add_parser("cycle", help="Run single detection cycle")
    cycle_parser.add_argument(
        "--with-anomaly",
        action="store_true",
        help="Inject anomaly into data"
    )

    # continuous command
    cont_parser = subparsers.add_parser("continuous", help="Run continuously")
    cont_parser.add_argument(
        "duration",
        type=int,
        help="Duration in minutes"
    )
    cont_parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Interval between cycles (seconds)"
    )

    # predict command
    pred_parser = subparsers.add_parser("predict", help="Predict temperature drift ETA")
    pred_parser.add_argument(
        "--fridge-id",
        type=int,
        required=True,
        help="Fridge ID to predict"
    )
    pred_parser.add_argument(
        "--threshold",
        type=float,
        default=6.0,
        help="Temperature threshold (Celsius)"
    )

    # locate command
    loc_parser = subparsers.add_parser("locate", help="Locate most likely misplaced bags")
    loc_parser.add_argument(
        "--top-n",
        type=int,
        default=5,
        help="Number of results to return"
    )
    loc_parser.add_argument(
        "--with-anomaly",
        action="store_true",
        help="Inject anomaly into data"
    )

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # Initialize locator
    locator = BloodFridgeLocator(
        num_fridges=args.num_fridges,
        bags_per_fridge=args.bags_per_fridge,
        seed=args.seed,
        use_llm=not args.no_llm
    )

    # Build baseline first
    locator.build_baseline(hours=24)

    output = None

    if args.command == "continuous":
        locator.run_continuous(duration_minutes=args.duration, interval_seconds=args.interval)
        output = "Continuous mode completed"

    elif args.command == "predict":
        predictor = locator._predictor
        stats = locator.ewma_baseline.get_stats(args.fridge_id)

        if not stats:
            output = f"No data for fridge #{args.fridge_id}"
        else:
            eta_info = predictor.get_eta_hours(args.fridge_id, threshold=args.threshold)
            output = {
                "fridge_id": args.fridge_id,
                "current_ewma": round(stats.current_ewma, 2),
                "deviation_sigma": round(stats.get_deviation(), 2),
                "eta_hours": round(eta_info.eta_hours, 1) if eta_info else None,
                "eta_available": eta_info is not None
            }

    elif args.command == "locate":
        result = locator.run_detection_cycle(with_anomaly=args.with_anomaly)
        output = {
            "alerts": result.get("alerts", []),
            "localizations": result.get("localizations", []),
            "fridge_summary": result.get("fridge_summary", {})
        }

    else:  # cycle
        result = locator.run_detection_cycle(with_anomaly=args.with_anomaly)
        output = result

    # Handle output
    if isinstance(output, str):
        print(output)
    elif isinstance(output, dict):
        if args.output == "json":
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            print(json.dumps(output, ensure_ascii=False, indent=2))
    elif output is not None:
        print(output)


if __name__ == "__main__":
    main()