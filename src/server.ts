/**
 * Express Web Server
 *
 * Provides REST API endpoints for the blood fridge anomaly locator system.
 * Serves static HTML pages for visualization.
 */

import express, { Request, Response } from "express";
import * as path from "path";
import { loadLatestReport, loadFridgeAlerts, loadPosteriorResults, loadEwmaAlerts, getMostLikelyBags, getFridgesByAlertLevel } from "./adapter";
import { AlertLevel } from "./types";

const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(express.json());
app.use((req, res, next) => {
  res.header("Access-Control-Allow-Origin", "*");
  res.header("Access-Control-Allow-Headers", "Origin, X-Requested-With, Content-Type, Accept");
  next();
});

// Static files
const PUBLIC_DIR = path.join(__dirname, "..", "public");
app.use(express.static(PUBLIC_DIR));

// API Routes

/**
 * GET /api/status
 * Returns status of all fridges
 */
app.get("/api/status", (req: Request, res: Response) => {
  const report = loadLatestReport();
  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    res.status(404).json({ success: false, error: "no data" });
    return;
  }

  const alerts = report.raw_data.fridge_alerts;
  const statuses = Object.entries(alerts).map(([fridge_id, alert_level]) => ({
    fridge_id: parseInt(fridge_id, 10),
    alert_level,
    timestamp: report.header?.generated_at || new Date().toISOString()
  }));

  res.json({ success: true, data: statuses });
});

/**
 * GET /api/locate
 * Returns blood bag location probabilities
 */
app.get("/api/locate", (req: Request, res: Response) => {
  const topN = parseInt(req.query.top as string) || 10;
  const fridgeId = req.query.fridge_id ? parseInt(req.query.fridge_id as string) : undefined;

  const posteriors = fridgeId !== undefined
    ? loadPosteriorResults()?.filter(p => p.fridge_id === fridgeId)
    : loadPosteriorResults();

  if (!posteriors || posteriors.length === 0) {
    res.status(404).json({ success: false, error: "no location data" });
    return;
  }

  const sorted = [...posteriors]
    .sort((a, b) => b.posterior_prob - a.posterior_prob)
    .slice(0, topN);

  res.json({ success: true, data: sorted });
});

/**
 * GET /api/ewma
 * Returns EWMA alert states
 */
app.get("/api/ewma", (req: Request, res: Response) => {
  const alerts = loadEwmaAlerts();
  if (!alerts || alerts.length === 0) {
    res.status(404).json({ success: false, error: "no ewma data" });
    return;
  }

  res.json({ success: true, data: alerts });
});

/**
 * GET /api/alert
 * Returns alert summary
 */
app.get("/api/alert", (req: Request, res: Response) => {
  const report = loadLatestReport();
  if (!report || !report.alert_summary) {
    res.status(404).json({ success: false, error: "no alert data" });
    return;
  }

  res.json({ success: true, data: report.alert_summary });
});

/**
 * GET /api/fridge/:id
 * Returns specific fridge details
 */
app.get("/api/fridge/:id", (req: Request, res: Response) => {
  const fridgeId = parseInt(req.params.id, 10);
  const alerts = loadFridgeAlerts();
  const alertLevel = alerts?.[fridgeId] || AlertLevel.NORMAL;

  res.json({
    success: true,
    data: {
      fridge_id: fridgeId,
      alert_level: alertLevel,
      timestamp: new Date().toISOString()
    }
  });
});

/**
 * GET /api/prediction/:id
 * Returns temperature prediction for a fridge
 */
app.get("/api/prediction/:id", (req: Request, res: Response) => {
  const fridgeId = parseInt(req.params.id, 10);
  const predictions = loadEwmaAlerts();
  const prediction = predictions?.find(p => p.fridge_id === fridgeId);

  if (!prediction) {
    res.status(404).json({ success: false, error: "no prediction data" });
    return;
  }

  res.json({ success: true, data: prediction });
});

/**
 * GET /api/danger-fridges
 * Returns list of fridges with danger alert level
 */
app.get("/api/danger-fridges", (req: Request, res: Response) => {
  const dangerFridgeIds = getFridgesByAlertLevel(AlertLevel.DANGER);
  res.json({ success: true, data: dangerFridgeIds });
});

// Serve HTML pages
app.get("/fridge_dashboard", (req: Request, res: Response) => {
  res.sendFile(path.join(PUBLIC_DIR, "fridge_dashboard.html"));
});

app.get("/locate_result", (req: Request, res: Response) => {
  res.sendFile(path.join(PUBLIC_DIR, "locate_result.html"));
});

// Root redirect to dashboard
app.get("/", (req: Request, res: Response) => {
  res.redirect("/fridge_dashboard");
});

// Start server
function startServer(): void {
  app.listen(PORT, () => {
    console.log(`Blood Fridge Anomaly Locator Web Server`);
    console.log(`Server running at http://localhost:${PORT}`);
    console.log(`Dashboard: http://localhost:${PORT}/fridge_dashboard`);
    console.log(`Location Result: http://localhost:${PORT}/locate_result`);
  });
}

// Export for testing
export { app, startServer };

// Start if run directly
if (require.main === module) {
  startServer();
}