/**
 * TypeScript type definitions for interfacing with Python layer.
 * These types mirror the Python data models for JSON serialization.
 */

/** Alert levels for fridge temperature monitoring */
export enum AlertLevel {
  NORMAL = "normal",
  ATTENTION = "attention",
  WARNING = "warning",
  DANGER = "danger"
}

/** Blood bag type categories */
export type BloodType = "A" | "B" | "AB" | "O";

/** Rh factor */
export type RhFactor = "+" | "-";

/** Blood product categories */
export type BloodProduct = "全血" | "红细胞" | "血小板" | "血浆" | "冷沉淀";

/** Individual fridge temperature reading */
export interface FridgeReading {
  timestamp: string;
  fridge_id: number;
  probe_id: number;
  temperature: number;
}

/** Blood bag information */
export interface BloodBag {
  bag_id: string;
  blood_type: BloodType;
  rh_factor: RhFactor;
  product: BloodProduct;
  collection_time: string;
  fridge_id: number;
  position: {
    shelf: number;
    layer: number;
    slot: number;
  };
}

/** Alert status for a single fridge */
export interface FridgeAlert {
  fridge_id: number;
  alert_level: AlertLevel;
  drift_direction: "rising" | "falling" | "stable";
  current_temp: number;
  ewma_stat: number;
  ucl: number;
  lcl: number;
}

/** Alert summary across all fridges */
export interface AlertSummary {
  total_fridges: number;
  normal_count: number;
  attention_count: number;
  warning_count: number;
  danger_count: number;
  danger_fridge_ids: number[];
}

/** Report header/metadata */
export interface ReportHeader {
  report_id: string;
  generated_at: string;
  system_status: "normal" | "degraded" | "alert";
}

/** Posterior probability result for a blood bag */
export interface BagPosterior {
  bag_id: string;
  fridge_id: number;
  posterior_prob: number;
  prior_prob: number;
  likelihood: number;
  risk_level: "critical" | "high" | "medium" | "low";
}

/** Temperature prediction result */
export interface PredictionResult {
  fridge_id: number;
  predicted_temp: number;
  eta_hours: number;
  threshold: number;
  alert_level: AlertLevel;
  confidence: number;
}

/** Complete locator report from Python layer */
export interface LocatorReport {
  header: ReportHeader;
  alert_summary: AlertSummary;
  posterior_results: BagPosterior[];
  relocation_suggestions: string;
  raw_data: {
    fridge_alerts: Record<number, AlertLevel>;
    total_posteriors: number;
  };
}

/** Fridge status from query command */
export interface FridgeStatus {
  fridge_id: number;
  probes: {
    probe_id: number;
    current_temp: number;
    ewma_stat: number;
    alert_level: AlertLevel;
  }[];
  overall_alert: AlertLevel;
  last_update: string;
}

/** CLI output format options */
export type OutputFormat = "json" | "table" | "text";

/** API response wrapper */
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
}