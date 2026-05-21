/**
 * Locate Result View - Generate HTML page for blood bag location results
 *
 * Generates a visualization page showing:
 * - Blood bag posterior probability bar chart (top 10)
 * - Alert fridge annotations
 * - Relocation suggestion text box
 */

import * as fs from "fs";
import * as path from "path";

const OUTPUT_FILE = path.join(__dirname, "..", "..", "..", "public", "locate_result.html");

const LOCATE_RESULT_HTML = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>血袋定位结果</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
            background: #0a1628;
            color: #e0e6ed;
            padding: 20px;
        }
        h1 {
            text-align: center;
            color: #4fc3f7;
            margin-bottom: 20px;
            font-size: 24px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
            padding: 15px;
            background: #1a2a4a;
            border-radius: 8px;
        }
        .header-info {
            font-size: 14px;
            color: #90a4ae;
        }
        .refresh-btn {
            background: #4fc3f7;
            color: #0a1628;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-weight: bold;
        }
        .refresh-btn:hover {
            background: #81d4fa;
        }
        .main-content {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }
        .section {
            background: #1a2a4a;
            border-radius: 8px;
            padding: 20px;
        }
        .section h2 {
            color: #4fc3f7;
            margin-bottom: 15px;
            font-size: 18px;
            border-bottom: 1px solid #2d4a6a;
            padding-bottom: 10px;
        }
        .chart-container {
            height: 300px;
            margin-bottom: 20px;
        }
        .result-table {
            width: 100%;
            border-collapse: collapse;
        }
        .result-table th,
        .result-table td {
            padding: 12px 8px;
            text-align: left;
            border-bottom: 1px solid #2d4a6a;
        }
        .result-table th {
            background: #2d4a6a;
            color: #4fc3f7;
            font-weight: 600;
        }
        .result-table tr:hover {
            background: #2d4a6a;
        }
        .probability-bar {
            width: 100%;
            background: #2d4a6a;
            border-radius: 4px;
            overflow: hidden;
        }
        .probability-fill {
            height: 20px;
            background: linear-gradient(90deg, #ff8a65, #ef5350);
            border-radius: 4px;
            transition: width 0.3s;
        }
        .badge {
            padding: 4px 10px;
            border-radius: 10px;
            font-size: 11px;
            font-weight: bold;
        }
        .badge.critical { background: #ef5350; color: white; }
        .badge.high { background: #ea580c; color: white; }
        .badge.medium { background: #ffc107; color: #0a1628; }
        .badge.low { background: #66bb6a; color: white; }
        .suggestion-box {
            background: #1a2a4a;
            border-radius: 8px;
            padding: 20px;
            margin-top: 20px;
        }
        .suggestion-box h2 {
            color: #4fc3f7;
            margin-bottom: 15px;
        }
        .suggestion-content {
            background: #0d1f35;
            border-radius: 8px;
            padding: 15px;
            line-height: 1.8;
            color: #b0bec5;
            white-space: pre-wrap;
            font-size: 14px;
        }
        .fridge-alert-list {
            margin-top: 15px;
        }
        .alert-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 12px;
            background: #2d4a6a;
            border-radius: 4px;
            margin-bottom: 8px;
        }
        .alert-item .fridge-id {
            font-weight: bold;
            color: #4fc3f7;
        }
        .alert-item .alert-level {
            font-size: 12px;
            padding: 2px 8px;
            border-radius: 8px;
        }
        .no-data {
            text-align: center;
            padding: 40px;
            color: #90a4ae;
        }
        .footer {
            text-align: center;
            margin-top: 30px;
            color: #607d8b;
            font-size: 12px;
        }
        @media (max-width: 768px) {
            .main-content {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <div class="header">
        <div class="header-info">
            <div>报告时间：<span id="reportTime">-</span></div>
            <div>系统状态：<span id="systemStatus">加载中...</span></div>
        </div>
        <button class="refresh-btn" onclick="loadData()">刷新数据</button>
    </div>

    <div class="main-content">
        <div class="section">
            <h2>血袋后验概率排名 (Top 10)</h2>
            <div class="chart-container">
                <canvas id="probabilityChart"></canvas>
            </div>
            <table class="result-table">
                <thead>
                    <tr>
                        <th>排名</th>
                        <th>血袋ID</th>
                        <th>冰箱</th>
                        <th>后验概率</th>
                        <th>风险等级</th>
                    </tr>
                </thead>
                <tbody id="resultTableBody">
                </tbody>
            </table>
        </div>

        <div class="section">
            <h2>告警冰箱</h2>
            <div class="fridge-alert-list" id="fridgeAlertList">
                <div class="no-data">暂无告警数据</div>
            </div>
        </div>
    </div>

    <div class="suggestion-box">
        <h2>调拨建议</h2>
        <div class="suggestion-content" id="suggestionContent">
            正在加载调拨建议...
        </div>
    </div>

    <div class="footer">
        <p>输血科冰箱温度异常血袋定位预警系统 | 定位结果页面</p>
    </div>

    <script>
        const RISK_COLORS = {
            critical: '#ef5350',
            high: '#ea580c',
            medium: '#ffc107',
            low: '#66bb6a'
        };

        const ALERT_COLORS = {
            danger: '#ef5350',
            warning: '#ffa726',
            attention: '#ffee58',
            normal: '#66bb6a'
        };

        let probabilityChart = null;

        async function loadData() {
            try {
                const response = await fetch('/api/locate');
                const result = await response.json();

                if (!result.success || !result.data) {
                    showNoData('无定位数据');
                    return;
                }

                updateReportTime(result.data);
                updateProbabilityChart(result.data);
                updateResultTable(result.data);
                updateFridgeAlertList(result.data);
                updateSuggestion(result.data);

                document.getElementById('systemStatus').textContent =
                    result.data.system_status === 'alert' ? '告警' :
                    result.data.system_status === 'degraded' ? '降级' : '正常';
            } catch (error) {
                console.error('Failed to load data:', error);
                showNoData('数据加载失败');
            }
        }

        function showNoData(message) {
            document.getElementById('resultTableBody').innerHTML =
                \`<tr><td colspan="5" class="no-data">\${message}</td></tr>\`;
        }

        function updateReportTime(data) {
            const header = data.header || {};
            if (header.generated_at) {
                document.getElementById('reportTime').textContent =
                    new Date(header.generated_at).toLocaleString('zh-CN');
            }
        }

        function updateProbabilityChart(data) {
            const posteriors = data.posterior_results || [];
            const top10 = posteriors.slice(0, 10);

            if (top10.length === 0) return;

            const ctx = document.getElementById('probabilityChart');
            if (!ctx) return;

            const labels = top10.map(b => b.bag_id);
            const probabilities = top10.map(b => (b.posterior_prob * 100).toFixed(2));
            const backgroundColors = top10.map(b => RISK_COLORS[b.risk_level] || RISK_COLORS.low);

            if (probabilityChart) {
                probabilityChart.destroy();
            }

            probabilityChart = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: labels,
                    datasets: [{
                        label: '后验概率 (%)',
                        data: probabilities,
                        backgroundColor: backgroundColors,
                        borderColor: backgroundColors.map(c => c),
                        borderWidth: 1,
                        borderRadius: 4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            callbacks: {
                                label: function(context) {
                                    return context.parsed.y + '%';
                                }
                            }
                        }
                    },
                    scales: {
                        x: {
                            grid: { color: 'rgba(255,255,255,0.1)' },
                            ticks: { color: '#90a4ae' }
                        },
                        y: {
                            beginAtZero: true,
                            max: 100,
                            grid: { color: 'rgba(255,255,255,0.1)' },
                            ticks: {
                                color: '#90a4ae',
                                callback: function(value) {
                                    return value + '%';
                                }
                            }
                        }
                    }
                }
            });
        }

        function updateResultTable(data) {
            const tbody = document.getElementById('resultTableBody');
            const posteriors = data.posterior_results || [];
            const top10 = posteriors.slice(0, 10);

            if (top10.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" class="no-data">暂无数据</td></tr>';
                return;
            }

            tbody.innerHTML = top10.map((bag, index) => {
                const riskBadgeClass = bag.risk_level || 'low';
                return \`
                    <tr>
                        <td>\${index + 1}</td>
                        <td style="font-weight:bold;color:#4fc3f7;">\${bag.bag_id}</td>
                        <td>冰箱 #\${bag.fridge_id}</td>
                        <td>
                            <div class="probability-bar">
                                <div class="probability-fill" style="width:\${bag.posterior_prob * 100}%;background:\${RISK_COLORS[bag.risk_level] || RISK_COLORS.low}"></div>
                            </div>
                            <small>\${(bag.posterior_prob * 100).toFixed(2)}%</small>
                        </td>
                        <td><span class="badge \${riskBadgeClass}">\${getRiskText(bag.risk_level)}</span></td>
                    </tr>
                \`;
            }).join('');
        }

        function updateFridgeAlertList(data) {
            const container = document.getElementById('fridgeAlertList');
            const alerts = data.fridge_alerts || {};

            const alertFridges = Object.entries(alerts)
                .filter(([id, level]) => level !== 'normal')
                .sort((a, b) => {
                    const order = { danger: 0, warning: 1, attention: 2 };
                    return (order[a[1]] || 3) - (order[b[1]] || 3);
                });

            if (alertFridges.length === 0) {
                container.innerHTML = '<div class="no-data">暂无告警冰箱</div>';
                return;
            }

            container.innerHTML = alertFridges.map(([id, level]) => \`
                <div class="alert-item">
                    <span class="fridge-id">冰箱 #\${id}</span>
                    <span class="alert-level" style="background:\${ALERT_COLORS[level] || ALERT_COLORS.normal}">\${getAlertText(level)}</span>
                </div>
            \`).join('');
        }

        function updateSuggestion(data) {
            const container = document.getElementById('suggestionContent');
            const suggestion = data.relocation_suggestions || '暂无调拨建议';

            if (typeof suggestion === 'string') {
                container.textContent = suggestion;
            } else {
                container.textContent = JSON.stringify(suggestion, null, 2);
            }
        }

        function getRiskText(risk) {
            const map = { critical: '严重', high: '高', medium: '中', low: '低' };
            return map[risk] || risk || '低';
        }

        function getAlertText(level) {
            const map = { normal: '正常', attention: '注意', warning: '警告', danger: '危险' };
            return map[level] || level;
        }

        // Initial load and auto-refresh every 30 seconds
        loadData();
        setInterval(loadData, 30000);
    </script>
</body>
</html>
`;

export function generateLocateResultHtml(): void {
    fs.writeFileSync(OUTPUT_FILE, LOCATE_RESULT_HTML);
    console.log(`Generated: ${OUTPUT_FILE}`);
}

// Run if executed directly
if (require.main === module) {
    generateLocateResultHtml();
}