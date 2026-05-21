# Blood Fridge Anomaly Locator — Temperature Anomaly Blood Bag Localization and Early Warning System for Blood Bank

## Project Overview

Integrates multi-fridge temperature sensor data, uses Bayesian updating to infer which blood bag is most likely responsible for a temperature anomaly (locating the misplaced blood bag), outputs a localization list and cross-fridge transfer recommendations, replacing the existing system that only alarms for temperature without locating the blood bag.

## Core Modules

1. **Data Adapter Layer** (`src/data/`)
   - Fridge temperature sensor data simulation
   - Blood bag position mapping (RFID, product type, blood type, storage location)
   - Temperature-blood bag joint data generation

2. **Bayesian Localization Engine** (`src/bayesian/`)
   - Prior distribution modeling (normal fridge operation probability, uniform blood bag prior)
   - Conditional probability calculation (likelihood function)
   - Posterior updating and inference

3. **EWMA Temperature Drift Detection** (`src/ewma/`)
   - Baseline modeling (historical normal data)
   - Drift detection and tiered alerting
   - Forward probability prediction (ETA calculation)

4. **LLM Transfer Recommendation Generation** (`src/llm/`)
   - Prompt template design
   - API integration and fallback path

5. **CLI Interface** (`src/cli.py`)
   - Query fridge status
   - Locate most likely misplaced blood bag
   - Predict temperature drift ETA

6. **Visualization** (`public/`)
   - Fridge status dashboard (HTML)
   - Localization result page (HTML)

## Tech Stack

- **Python** (core engine): data processing, Bayesian inference, EWMA control chart
- **TypeScript/Node.js** (CLI + HTML): command-line tool, web visualization
- **Express.js**: local web server

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Data Simulation Layer                  │
│  (Fridge temp probes + Blood bag positions + Joint data) │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                   Core Analysis Engine                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │ EWMA Ctrl   │→│ Bayesian Loc │→│ LLM Transfer  │   │
│  └──────────────┘  └──────────────┘  └──────────────┘   │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│                      Interface Layer                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  │  Python CLI  │  │ TS CLI      │  │ Express API  │   │
│  └──────────────┘  └──────────────┘  └──────────────┘   │
└─────────────────────────────────────────────────────────┘
```

## Core Algorithms

### Bayesian Update

Given a temperature anomaly observation, update the posterior probability that blood bag X is in fridge Y:

$$P(\text{Blood Bag X in Fridge Y} | \text{Temperature Anomaly}) \propto P(\text{Temperature Anomaly} | \text{Blood Bag X in Fridge Y}) \cdot P(\text{Blood Bag X in Fridge Y})$$

### EWMA Control Chart

$$\text{EWMA}_t = \lambda \cdot x_t + (1-\lambda) \cdot \text{EWMA}_{t-1}$$

Where λ = 0.3 is the smoothing coefficient, and control limits are calculated based on historical standard deviation.

## Quick Start

### Environment Requirements

- Python 3.9+
- Node.js 18+
- npm

### Installation

```bash
# Python dependencies
pip install -r requirements.txt

# Node.js dependencies
npm install

# Compile TypeScript
npm run build
```

### Running

```bash
# Generate example data
python scripts/generate_examples.py

# Run full detection pipeline
python -m src.main

# CLI query examples
python -m src.cli query --fridge-id 1
python -m src.cli locate --top-n 5
python -m src.cli alert

# Start web visualization
npm start
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `python -m src.cli query --fridge-id 1` | Query current status of fridge #1 |
| `python -m src.cli alert` | Output all alerts |
| `python -m src.cli locate --top-n 5` | Output most likely misplaced blood bags |
| `python -m src.cli predict --fridge-id 1` | Predict temperature drift ETA for fridge #1 |

## Data Dictionary

### FridgeReading

| Field | Type | Description |
|-------|------|-------------|
| timestamp | datetime | Reading time |
| fridge_id | int | Fridge ID |
| probe_id | int | Probe ID |
| temperature | float | Temperature value (°C) |

### BloodBag

| Field | Type | Description |
|-------|------|-------------|
| bag_id | str | Blood bag unique identifier |
| blood_type | str | Blood type (A/B/AB/O) |
| rh_factor | str | Rh factor (+/-) |
| collection_time | datetime | Collection time |
| fridge_id | int | Current fridge |
| position | str | Storage location (shelf/layer/bin) |

## Alert Levels

| Level | Color | Description |
|-------|-------|-------------|
| Normal | Green | Temperature within control limits |
| Attention | Yellow | Slight deviation, recommend attention |
| Warning | Orange | Significant drift, requires handling |
| Danger | Red | Temperature approaching threshold, urgent handling needed |

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
