# 输血科冰箱温度异常血袋定位预警系统

## 项目概述

对接多台冰箱温度传感器数据，用贝叶斯更新推断温度异常最可能由哪袋血引起（定位被误放的血袋），输出定位清单和跨冰箱调拨建议，替代现有只报警温度不定位血袋的系统。

## 核心模块

1. **数据适配层** (`src/data/`)
   - 冰箱温度传感器数据模拟
   - 血袋位置映射（RFID、品种、血型、存储位置）
   - 温度-血袋联合数据生成

2. **贝叶斯定位引擎** (`src/bayesian/`)
   - 先验分布建模（冰箱正常运行概率、血袋均匀分布先验）
   - 条件概率计算（似然函数）
   - 后验更新与推断

3. **EWMA温度漂移检测** (`src/ewma/`)
   - 基线建模（历史正常数据）
   - 漂移检测与分级告警
   - 前向概率预测（ETA 计算）

4. **LLM调拨建议生成** (`src/llm/`)
   - 提示词模板设计
   - API 集成与降级路径

5. **CLI 接口** (`src/cli.py`)
   - 查询冰箱状态
   - 定位最可能误放的血袋
   - 预测温度漂移 ETA

6. **可视化** (`public/`)
   - 冰箱状态大屏（HTML）
   - 定位结果页面（HTML）

## 技术栈

- **Python**（核心引擎）：数据处理、贝叶斯推断、EWMA 控制图
- **TypeScript/Node.js**（CLI + HTML）：命令行工具、Web 可视化
- **Express.js**：本地 Web 服务器

## 系统架构

```
┌─────────────────────────────────────────────────────────┐
│                    数据模拟层                             │
│  (冰箱温度探头 + 血袋位置 + 联合数据生成)                   │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                 核心分析引擎                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  EWMA 控制图  │→│ 贝叶斯定位引擎 │→│ LLM 调拨建议  │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                    接口层                                │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  Python CLI  │  │ TS CLI       │  │ Express API  │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## 核心算法

### 贝叶斯更新

给定温度异常观测，更新血袋 X 在冰箱 Y 的后验概率：

$$P(\text{血袋X在冰箱Y} | \text{温度异常}) \propto P(\text{温度异常} | \text{血袋X在冰箱Y}) \cdot P(\text{血袋X在冰箱Y})$$

### EWMA 控制图

$$\text{EWMA}_t = \lambda \cdot x_t + (1-\lambda) \cdot \text{EWMA}_{t-1}$$

其中 λ = 0.3 为平滑系数，控制限基于历史标准差计算。

## 快速开始

### 环境要求

- Python 3.9+
- Node.js 18+
- npm

### 安装

```bash
# Python 依赖
pip install -r requirements.txt

# Node.js 依赖
npm install

# 编译 TypeScript
npm run build
```

### 运行

```bash
# 生成示例数据
python scripts/generate_examples.py

# 运行完整检测流程
python -m src.main

# CLI 查询示例
python -m src.cli query --fridge-id 1
python -m src.cli locate --top-n 5
python -m src.cli alert

# 启动 Web 可视化
npm start
```

## CLI 命令

| 命令 | 说明 |
|------|------|
| `python -m src.cli query --fridge-id 1` | 查询1号冰箱当前状态 |
| `python -m src.cli alert` | 输出所有告警 |
| `python -m src.cli locate --top-n 5` | 输出最可能误放的血袋 |
| `python -m src.cli predict --fridge-id 1` | 预测1号冰箱温度漂移 ETA |

## 数据字典

### FridgeReading

| 字段 | 类型 | 说明 |
|------|------|------|
| timestamp | datetime | 读数时间 |
| fridge_id | int | 冰箱编号 |
| probe_id | int | 探头编号 |
| temperature | float | 温度值 (°C) |

### BloodBag

| 字段 | 类型 | 说明 |
|------|------|------|
| bag_id | str | 血袋唯一标识 |
| blood_type | str | 血型 (A/B/AB/O) |
| rh_factor | str | Rh因子 (+/-) |
| collection_time | datetime | 采血时间 |
| fridge_id | int | 当前所在冰箱 |
| position | str | 存储位置 (架/层/格) |

## 告警级别

| 级别 | 颜色 | 说明 |
|------|------|------|
| 正常 | 绿色 | 温度在控制限内 |
| 注意 | 黄色 | 轻微偏离，建议关注 |
| 警告 | 橙色 | 明显漂移，需要处理 |
| 危险 | 红色 | 温度接近阈值，紧急处理 |

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |