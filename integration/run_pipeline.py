"""
Integration Script - Run Python Engine + TypeScript Web Server

This script orchestrates the complete blood fridge anomaly detection pipeline:
1. Runs Python main.py to execute a detection cycle (data generation -> EWMA -> Bayesian -> LLM)
2. Generates JSON report files (latest_report.json, ewma_alerts.json)
3. TypeScript Web server reads these files and serves visualization

Usage:
    python integration/run_pipeline.py                    # Run single detection cycle
    python integration/run_pipeline.py --continuous     # Run continuously (Ctrl+C to stop)
    python integration/run_pipeline.py --web-only        # Start web server only (no Python)
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Project root (blood-fridge-anomaly-locator/)
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PYTHON_SRC = PROJECT_ROOT / "src"


def run_python_detection_cycle(with_anomaly: bool = False) -> bool:
    """Run a single Python detection cycle.

    Args:
        with_anomaly: If True, inject anomaly data into the simulation

    Returns:
        True if successful, False otherwise
    """
    logger.info("Running Python detection cycle...")

    cmd = [
        sys.executable, "-m", "src.main",
        "--output", "json"
    ]
    if with_anomaly:
        cmd.extend(["cycle", "--with-anomaly"])
    else:
        cmd.append("cycle")

    # Set working directory to project root
    result = subprocess.run(
        cmd,
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace'
    )

    if result.returncode != 0:
        logger.error(f"Python detection failed: {result.stderr}")
        return False

    # Parse JSON output from stdout and save to latest_report.json
    # The main.py outputs JSON to stdout when --output json is used
    try:
        output_lines = []
        in_json = False
        for line in result.stdout.split('\n'):
            if line.strip().startswith('{'):
                in_json = True
            if in_json:
                output_lines.append(line)

        if output_lines:
            json_text = '\n'.join(output_lines)
            report_data = json.loads(json_text)

            # Save to latest_report.json
            report_path = DATA_DIR / "latest_report.json"
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Report saved to {report_path}")
    except json.JSONDecodeError as e:
        logger.warning(f"Could not parse JSON output: {e}")
    except Exception as e:
        logger.warning(f"Could not save report: {e}")

    logger.info("Python detection cycle completed successfully")
    return True


def run_continuous_detection(interval_seconds: int = 60):
    """Run continuous detection cycles.

    Args:
        interval_seconds: Time between detection cycles
    """
    logger.info(f"Running continuous detection (interval: {interval_seconds}s)")

    cycle_count = 0
    try:
        while True:
            cycle_count += 1
            logger.info(f"Cycle #{cycle_count} starting at {datetime.now().isoformat()}")

            success = run_python_detection_cycle(with_anomaly=(cycle_count % 4 == 0))
            if not success:
                logger.warning(f"Cycle #{cycle_count} failed, continuing...")

            logger.info(f"Cycle #{cycle_count} completed, sleeping {interval_seconds}s")
            time.sleep(interval_seconds)

    except KeyboardInterrupt:
        logger.info(f"Continuous detection stopped after {cycle_count} cycles")


def start_typescript_server() -> subprocess.Popen:
    """Build and start the TypeScript web server.

    Returns:
        Popen object for the server process
    """
    logger.info("Building TypeScript project...")

    # npm run build
    build_result = subprocess.run(
        ["npm", "run", "build"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True
    )

    if build_result.returncode != 0:
        logger.error(f"TypeScript build failed: {build_result.stderr}")
        raise RuntimeError("TypeScript build failed")

    logger.info("TypeScript build successful")

    # Start server
    logger.info("Starting TypeScript web server...")
    server_process = subprocess.Popen(
        ["node", "dist/server.js"],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # Wait a moment for server to start
    time.sleep(2)

    return server_process


def check_data_files():
    """Verify that Python layer has generated required data files."""
    required_files = ["latest_report.json"]

    missing = []
    for fname in required_files:
        fpath = DATA_DIR / fname
        if not fpath.exists():
            missing.append(fname)

    if missing:
        logger.warning(f"Missing data files: {missing}")
        logger.warning("Run Python detection first: python -m src.main --mode cycle")
        return False

    logger.info("All required data files present")
    return True


def print_status():
    """Print current system status."""
    print("\n" + "=" * 60)
    print("Blood Fridge Anomaly Locator - System Status")
    print("=" * 60)

    # Check data
    report_path = DATA_DIR / "latest_report.json"
    if report_path.exists():
        try:
            with open(report_path, 'r', encoding='utf-8') as f:
                report = json.load(f)
            print(f"\nLatest Report: {report.get('header', {}).get('generated_at', 'unknown')}")
            print(f"Alert Summary: {report.get('alert_summary', {})}")
        except Exception as e:
            print(f"\nError reading report: {e}")

    print("\nData Files:")
    for fname in os.listdir(DATA_DIR):
        fpath = DATA_DIR / fname
        size = fpath.stat().st_size if fpath.is_file() else 0
        print(f"  {fname}: {size} bytes")

    print("\nWeb Server (if running): http://localhost:3000")
    print("  Dashboard: http://localhost:3000/fridge_dashboard")
    print("  Location:  http://localhost:3000/locate_result")
    print("=" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Blood Fridge Anomaly Locator - Integration Pipeline"
    )
    parser.add_argument(
        "--continuous",
        action="store_true",
        help="Run continuous detection cycles"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Interval between detection cycles (seconds, default: 60)"
    )
    parser.add_argument(
        "--web-only",
        action="store_true",
        help="Start web server only (skip Python detection)"
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print current system status and exit"
    )

    args = parser.parse_args()

    # Status mode
    if args.status:
        print_status()
        return

    # Web only mode
    if args.web_only:
        if not check_data_files():
            logger.error("Cannot start web server - no data files found")
            sys.exit(1)

        server = start_typescript_server()
        print("\nTypeScript Web Server started")
        print("Dashboard: http://localhost:3000/fridge_dashboard")
        print("Location:  http://localhost:3000/locate_result")
        print("\nPress Ctrl+C to stop the server")

        try:
            server.wait()
        except KeyboardInterrupt:
            logger.info("Stopping web server...")
            server.terminate()
            server.wait()
        return

    # Run detection cycle(s)
    if args.continuous:
        run_continuous_detection(args.interval)
    else:
        success = run_python_detection_cycle(with_anomaly=True)
        if success:
            print("\nDetection cycle completed successfully!")
            print_status()

            # Ask if user wants to start web server
            response = input("\nStart web server? [y/N]: ").strip().lower()
            if response == 'y':
                try:
                    server = start_typescript_server()
                    print("\nWeb Server started at http://localhost:3000")
                    print("Press Ctrl+C to stop")
                    server.wait()
                except KeyboardInterrupt:
                    logger.info("Stopping web server...")
                    server.terminate()
        else:
            logger.error("Detection cycle failed")
            sys.exit(1)


if __name__ == "__main__":
    main()