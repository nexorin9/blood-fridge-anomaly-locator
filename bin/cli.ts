#!/usr/bin/env node
/**
 * TypeScript CLI entry point for Blood Fridge Anomaly Locator.
 * Provides commands to query fridge status, locate blood bags, and view predictions.
 */

import { Command } from "commander";
import chalk from "chalk";
import {
  AlertLevel,
  OutputFormat
} from "../src/types";
import {
  queryStatus,
  listAllStatuses,
  locateBags,
  predictDrift
} from "../src/commands";

/**
 * Main CLI setup
 */
function main(): void {
  const program = new Command();

  program
    .name("bfa-locator")
    .description("输血科冰箱温度异常血袋定位预警系统 - TypeScript CLI")
    .version("1.0.0");

  // Status command - query single fridge or list all
  program
    .command("status")
    .description("查询冰箱状态（单个或全部）")
    .option("-f, --fridge-id <id>", "冰箱ID（不指定则列出所有）", "")
    .option("-o, --output <format>", "输出格式 (json|table|text)", "table")
    .action((options) => {
      const outputFormat = options.output as OutputFormat;
      if (options.fridgeId) {
        const fridgeId = parseInt(options.fridgeId, 10);
        if (isNaN(fridgeId)) {
          console.log(chalk.red("错误: 无效的冰箱ID"));
          process.exit(1);
        }
        queryStatus(fridgeId, outputFormat);
      } else {
        listAllStatuses(outputFormat);
      }
    });

  // Alert command - list all alerts
  program
    .command("alert")
    .description("列出所有冰箱的告警状态")
    .option("-o, --output <format>", "输出格式 (json|table|text)", "table")
    .action((options) => {
      const outputFormat = options.output as OutputFormat;
      listAllStatuses(outputFormat);
    });

  // Locate command - locate misplaced blood bags
  program
    .command("locate")
    .description("定位最可能误放的血袋")
    .option("-n, --top-n <number>", "返回前N个最可疑血袋", "5")
    .option("-o, --output <format>", "输出格式 (json|table|text)", "table")
    .action((options) => {
      const topN = parseInt(options.topN, 10);
      const outputFormat = options.output as OutputFormat;
      if (isNaN(topN) || topN < 1) {
        console.log(chalk.red("错误: 无效的top-n值"));
        process.exit(1);
      }
      locateBags(topN, outputFormat);
    });

  // Predict command - temperature drift ETA
  program
    .command("predict")
    .description("预测指定冰箱温度到达危险阈值的时间")
    .option("-f, --fridge-id <id>", "冰箱ID", "1")
    .option("-o, --output <format>", "输出格式 (json|table|text)", "table")
    .action((options) => {
      const fridgeId = parseInt(options.fridgeId, 10);
      const outputFormat = options.output as OutputFormat;
      if (isNaN(fridgeId)) {
        console.log(chalk.red("错误: 无效的冰箱ID"));
        process.exit(1);
      }
      predictDrift(fridgeId, outputFormat);
    });

  // Server command (placeholder for starting web server)
  program
    .command("server")
    .description("启动 Web 服务器")
    .option("-p, --port <port>", "端口号", "3000")
    .action((options) => {
      console.log(chalk.blue("ℹ️  Web 服务器功能由 Express 提供"));
      console.log(chalk.dim("提示: 运行 npm run start 启动服务器"));
    });

  program.parse(process.argv);

  // If no command provided, show help
  if (!process.argv.slice(2).length) {
    program.outputHelp();
  }
}

// Run the CLI
main();