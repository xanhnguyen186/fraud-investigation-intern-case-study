# Intern Case Study — Account Takeover at GeoTech

This repository contains the Python scripts, SQL query, unit tests and supporting data for the case study.

The full analysis and findings are available in the [report](docs/report.pdf).

## 1. Setup

Open a terminal in the repository root directory.

Create and activate a virtual environment.

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies.

```bash
python -m pip install -r requirements.txt
```

## 2. Part 1 – Transaction Investigation

### Data validation and travel calculations

```bash
python src/investigation.py
```

### Shared device identification (SQLite)

Open SQLite.

```bash
sqlite3 :memory:
```

Import the transaction data and execute the query.

```sql
.mode csv
.import data/transactions.csv transactions
.headers on
.mode column
.read sql/shared_devices.sql
.quit
```

## 3. Part 2 – Device Reuse Detection

```bash
python src/new_signal_rule.py
```

## 4. Unit Tests

```bash
python -m unittest discover -s tests -v
```

## 5. Adding New Transactions

Append new transactions to `data/transactions.csv`, keeping the original column names and timestamp format (`YYYY-MM-DD HH:MM`, GMT+7).

Rerun the commands above to process the updated data.

---

All commands should be run from the repository root. Results are displayed directly in the terminal.

Part 3 is design-only and is included in the report. No additional setup or API keys are required.
