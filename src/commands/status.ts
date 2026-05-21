/**
 * Status command - Query fridge current temperature and alert level
 * with colored output using chalk.
 */

import chalk from "chalk";
import { AlertLevel, OutputFormat } from "../types";
import { loadLatestReport } from "../adapter";

/**
 * Format alert level with color and icon
 */
export function formatAlertLevel(level: AlertLevel): string {
  switch (level) {
    case AlertLevel.NORMAL:
      return chalk.green("● 正常");
    case AlertLevel.ATTENTION:
      return chalk.yellow("● 注意");
    case AlertLevel.WARNING:
      return chalk.hex("#ea580c")("● 警告");
    case AlertLevel.DANGER:
      return chalk.red("● 危险");
    default:
      return String(level);
  }
}

/**
 * Format temperature with color based on alert level
 */
export function formatTemp(temp: number, level: AlertLevel): string {
  const tempStr = `${temp.toFixed(2)}°C`;
  switch (level) {
    case AlertLevel.NORMAL:
      return chalk.green(tempStr);
    case AlertLevel.ATTENTION:
      return chalk.yellow(tempStr);
    case AlertLevel.WARNING:
      return chalk.hex("#ea580c")(tempStr);
    case AlertLevel.DANGER:
      return chalk.red.bold(tempStr);
    default:
      return tempStr;
  }
}

/**
 * Query fridge status by ID
 */
export function queryStatus(fridgeId: number, outputFormat: OutputFormat = "table"): void {
  const report = loadLatestReport();

  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    if (outputFormat !== "json") {
      console.log(chalk.yellow(`⚠️  未找到冰箱 ${fridgeId} 的数据`));
      console.log(chalk.dim("提示: 请先运行 Python 层生成报告: python -m src.main"));
    } else {
      console.log(JSON.stringify({ error: "no data", fridge_id: fridgeId }, null, 2));
    }
    return;
  }

  const alerts = report.raw_data.fridge_alerts as Record<number, AlertLevel>;
  const level = alerts[fridgeId] || AlertLevel.NORMAL;

  if (outputFormat === "json") {
    console.log(JSON.stringify({
      fridge_id: fridgeId,
      alert_level: level,
      timestamp: new Date().toISOString()
    }, null, 2));
  } else {
    console.log(chalk.bold(`\n📦 冰箱 ${fridgeId} 状态\n`));
    console.log(`告警级别: ${formatAlertLevel(level)}`);
    console.log(`更新时间: ${new Date().toLocaleString("zh-CN")}`);
  }
}

/**
 * List all fridge statuses
 */
export function listAllStatuses(outputFormat: OutputFormat = "table"): void {
  const report = loadLatestReport();

  if (!report || !report.raw_data || !report.raw_data.fridge_alerts) {
    if (outputFormat !== "json") {
      console.log(chalk.yellow("⚠️  未找到冰箱状态数据"));
      console.log(chalk.dim("提示: 请先运行 Python 层生成报告"));
    } else {
      console.log(JSON.stringify({ error: "no data" }, null, 2));
    }
    return;
  }

  const alerts = report.raw_data.fridge_alerts as Record<number, AlertLevel>;
  const fridgeIds = Object.keys(alerts).map(Number).sort((a, b) => a - b);

  if (outputFormat === "json") {
    const statuses = fridgeIds.map(id => ({
      fridge_id: id,
      alert_level: alerts[id]
    }));
    console.log(JSON.stringify({ fridges: statuses }, null, 2));
  } else {
    console.log(chalk.bold("\n📦 所有冰箱状态\n"));
    console.log(chalk.dim("冰箱ID    告警级别"));
    console.log(chalk.dim("─".repeat(30)));

    fridgeIds.forEach(id => {
      const level = alerts[id];
      const padding = " ".repeat(6 - String(id).length);
      console.log(`${id}${padding} ${formatAlertLevel(level)}`);
    });
  }
}