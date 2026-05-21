/**
 * Data Adapter Layer - TypeScript
 *
 * Interfaces with Python layer output JSON report files.
 * Loads fridge status, Bayesian location results, and EWMA alert states.
 */

import * as fs from "fs";
import * as path from "path";
import {
  AlertLevel,
  FridgeStatus,
  LocatorReport,
  BagPosterior,
  FridgeAlert,
  PredictionResult
} from "./types";

// Default data directory relative to project root
const DEFAULT_DATA_DIR = path.join(__dirname, "..", "data");

/**
 * Load JSON from file, returning null if not found or parse fails
 */
function loadJsonFile<T>(filePath: string): T | null {
  if (!fs.existsSync(filePath)) {
    return null;
  }
  try {
    const content = fs.readFileSync(filePath, "utf-8");
    return JSON.parse(content) as T;
  } catch {
    return null;
  }
}

/**
 * Load the latest locator report from Python layer.
 * Returns null if no report exists yet.
 */
export function loadLatestReport(): LocatorReport | null {
  const dataDir = process.env.DATA_DIR || DEFAULT_DATA_DIR;
  const reportPath = path.join(dataDir, "latest_report.json");
  return loadJsonFile<LocatorReport>(reportPath);
}

/**
 * Load all fridge alerts from the latest report.
 * Returns a map of fridge_id -> AlertLevel.
 */
export function loadFridgeAlerts(): Record<number, AlertLevel> | null {
  const report = loadLatestReport();
  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    return null;
  }
  return report.raw_data.fridge_alerts;
}

/**
 * Load all posterior results (blood bag location probabilities).
 * Returns array of BagPosterior sorted by probability descending.
 */
export function loadPosteriorResults(): BagPosterior[] | null {
  const report = loadLatestReport();
  if (!report || !report.posterior_results) {
    return null;
  }
  return report.posterior_results;
}

/**
 * Load fridge status with probe-level details.
 * Falls back to data derived from latest_report.json if no dedicated status file.
 */
export function loadFridgeStatus(fridgeId: number): FridgeStatus | null {
  const dataDir = process.env.DATA_DIR || DEFAULT_DATA_DIR;

  // Try to load dedicated status file first
  const statusPath = path.join(dataDir, `fridge_status_${fridgeId}.json`);
  const status = loadJsonFile<FridgeStatus>(statusPath);

  if (status) {
    return status;
  }

  // Fall back to deriving status from latest report
  const report = loadLatestReport();
  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    return null;
  }

  const alerts = report.raw_data.fridge_alerts;
  const alertLevel = alerts[fridgeId] || AlertLevel.NORMAL;

  // Derive a basic FridgeStatus from the report
  return {
    fridge_id: fridgeId,
    probes: [],
    overall_alert: alertLevel,
    last_update: report.header?.generated_at || new Date().toISOString()
  };
}

/**
 * Load Bayesian location results for a specific fridge.
 * Returns blood bags most likely misplaced in the given fridge.
 */
export function loadBayesianResult(fridgeId?: number): BagPosterior[] | null {
  const posteriors = loadPosteriorResults();
  if (!posteriors) {
    return null;
  }

  if (fridgeId !== undefined) {
    return posteriors.filter(p => p.fridge_id === fridgeId);
  }

  return posteriors;
}

/**
 * Load EWMA alert status for all fridges.
 * Returns array of FridgeAlert objects.
 */
export function loadEwmaAlerts(): FridgeAlert[] | null {
  const dataDir = process.env.DATA_DIR || DEFAULT_DATA_DIR;
  const alertsPath = path.join(dataDir, "ewma_alerts.json");
  const alerts = loadJsonFile<FridgeAlert[]>(alertsPath);

  if (alerts) {
    return alerts;
  }

  // Fallback: derive from latest report
  const report = loadLatestReport();
  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    return null;
  }

  const fridgeAlerts = report.raw_data.fridge_alerts;
  return Object.entries(fridgeAlerts).map(([id, level]) => ({
    fridge_id: parseInt(id, 10),
    alert_level: level,
    drift_direction: "stable" as const,
    current_temp: 4.0, // Default; would be from detailed data
    ewma_stat: 4.0,
    ucl: 6.0,
    lcl: 2.0
  }));
}

/**
 * Load prediction results for a specific fridge.
 */
export function loadPrediction(fridgeId: number): PredictionResult | null {
  const dataDir = process.env.DATA_DIR || DEFAULT_DATA_DIR;
  const predPath = path.join(dataDir, `prediction_${fridgeId}.json`);
  return loadJsonFile<PredictionResult>(predPath);
}

/**
 * Get top N most likely misplaced blood bags.
 */
export function getMostLikelyBags(topN: number = 5): BagPosterior[] {
  const posteriors = loadPosteriorResults();
  if (!posteriors || posteriors.length === 0) {
    return [];
  }

  return [...posteriors]
    .sort((a, b) => b.posterior_prob - a.posterior_prob)
    .slice(0, topN);
}

/**
 * Get all fridges with alert level at or above the specified threshold.
 */
export function getFridgesByAlertLevel(minLevel: AlertLevel): number[] {
  const alerts = loadFridgeAlerts();
  if (!alerts) {
    return [];
  }

  const levelOrder: Record<AlertLevel, number> = {
    [AlertLevel.NORMAL]: 0,
    [AlertLevel.ATTENTION]: 1,
    [AlertLevel.WARNING]: 2,
    [AlertLevel.DANGER]: 3
  };

  const threshold = levelOrder[minLevel];
  const result: number[] = [];

  for (const [fridgeIdStr, level] of Object.entries(alerts)) {
    if (levelOrder[level] >= threshold) {
      result.push(parseInt(fridgeIdStr, 10));
    }
  }

  return result.sort((a, b) => a - b);
}

/**
 * Check if the data directory exists and contains report files.
 */
export function hasData(): boolean {
  const dataDir = process.env.DATA_DIR || DEFAULT_DATA_DIR;
  if (!fs.existsSync(dataDir)) {
    return false;
  }
  const reportPath = path.join(dataDir, "latest_report.json");
  return fs.existsSync(reportPath);
}