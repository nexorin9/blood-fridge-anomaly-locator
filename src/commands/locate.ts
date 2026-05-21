/**
 * Locate command - Query most likely misplaced blood bags
 * with colored probability output using chalk.
 */

import chalk from "chalk";
import { OutputFormat } from "../types";
import { loadLatestReport } from "../adapter";

/**
 * Map risk level to chalk color
 */
function getRiskColor(riskLevel: string): chalk.Chalk {
  switch (riskLevel) {
    case "critical":
      return chalk.red;
    case "high":
      return chalk.hex("#ea580c");
    case "medium":
      return chalk.yellow;
    default:
      return chalk.green;
  }
}

/**
 * Format posterior probability as percentage string
 */
function formatProb(prob: number): string {
  return (prob * 100).toFixed(1) + "%";
}

/**
 * Locate most likely misplaced blood bags
 */
export function locateBags(topN: number = 5, outputFormat: OutputFormat = "table"): void {
  const report = loadLatestReport();

  if (!report || !report.posterior_results || report.posterior_results.length === 0) {
    if (outputFormat !== "json") {
      console.log(chalk.yellow("⚠️  未找到定位数据"));
      console.log(chalk.dim("提示: 请先运行 Python 层生成报告"));
    } else {
      console.log(JSON.stringify({ error: "no data" }, null, 2));
    }
    return;
  }

  // Sort by posterior probability descending and take top N
  const sorted = [...report.posterior_results]
    .sort((a, b) => b.posterior_prob - a.posterior_prob)
    .slice(0, topN);

  if (outputFormat === "json") {
    console.log(JSON.stringify(sorted, null, 2));
  } else {
    console.log(chalk.bold(`\n🔍 血袋定位结果 (Top ${topN})\n`));
    console.log(chalk.dim("排名  血袋ID        冰箱   后验概率   风险等级"));
    console.log(chalk.dim("─".repeat(55)));

    sorted.forEach((bag, index) => {
      const riskColor = getRiskColor(bag.risk_level);
      const probPct = formatProb(bag.posterior_prob).padEnd(8);
      const bagIdDisplay = bag.bag_id.padEnd(12);
      console.log(
        `${String(index + 1).padStart(2)}. ${bagIdDisplay} 冰箱${bag.fridge_id}  ${probPct} ${riskColor(bag.risk_level.toUpperCase())}`
      );
    });
  }
}