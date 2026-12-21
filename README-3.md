# Account takeover investigation at GeoTech

This case study investigates 21 fictional transactions across three customers in September 2020. The Python scripts and SQLite query reproduce the evidence used in the analysis. The flags highlight transactions for review.

[Read the report](docs/report.pdf) for the transaction verdicts, the comparison of Rules A and B, the AI investigation workflow and the AI use declaration. Part 3 is a design exercise and requires no API keys.

## 1. Set up the project

Open a terminal in the repository root, where `requirements.txt` is located. The commands below were tested with Python 3.12.

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the dependencies once the environment is active.

```bash
python -m pip install -r requirements.txt
```

Run all commands from the repository root. Both scripts read [transactions.csv](data/transactions.csv) and print results in the terminal. [customers.csv](data/customers.csv) provides background for the written investigation. No notebook or results folder is required.

## 2. Part 1 · Check data quality and travel

```bash
python src/investigation.py
```

The script checks latitude, longitude and IPv4 format. It then compares each transaction with the same customer's previous transaction in time order (GMT+7). Implied speed is the geodesic distance in kilometres divided by elapsed hours.

| Check | Expected result for the supplied data |
| --- | --- |
| Transactions checked | 21 |
| Invalid latitude | #7 (`-92.253425`) |
| Invalid longitude | None |
| Invalid IPv4 address | #9 (`156.33.341.9`) |
| Example trip | #2 → #3 covers 13,380.44 km in 8.77 hours, implying 1,526.29 km/h |

The script calculates speed before rounding the displayed values. A dash means the calculation is unavailable. Each customer's first transaction has no previous location. The invalid latitude at #7 prevents distance and speed calculations for both #6 → #7 and #7 → #8.

## 3. Part 1 · Find devices shared by customers

Use Python's built-in SQLite support to run [shared_devices.sql](sql/shared_devices.sql) in a temporary database. No database server or separate SQLite installation is needed.

Start Python in the same terminal.

```bash
python
```

At the `>>>` prompt, paste the following block. The last line returns you to the terminal.

```python
import sqlite3
from pathlib import Path
import pandas as pd

db = sqlite3.connect(":memory:")
transactions = pd.read_csv("data/transactions.csv")
transactions.to_sql("transactions", db, index=False)
query = Path("sql/shared_devices.sql").read_text()
print(pd.read_sql_query(query, db).to_string(index=False))
db.close()
exit()
```

The query counts distinct customers per device across the full dataset. It should return one row.

| Device ID | customer_count |
| --- | ---: |
| `A8:20:66:58:8D:41` | 2 |

## 4. Part 2 · Flag device reuse

```bash
python src/new_signal_rule.py
```

The rule flags a transaction only if a different customer used the same device at an earlier timestamp. There is no time limit. Missing customer, device or time information leaves the flag unset.

The five flagged transactions are #8, #17, #18, #19 and #20. The device appears six times across Thao’s and Lan’s accounts. Its first use (#2) stays unflagged. Although #8 has a lower ID than #17–19, it happened later that evening, so the rule flags it.

## 5. Run the unit tests

```bash
python -m unittest discover -s tests -v
```

The tests check how the script handles invalid coordinates and IPv4 addresses. A successful run ends with `OK`.

## 6. Try a new transaction

Add a row to `data/transactions.csv` using the original headers and a unique numeric transaction ID. Use `YYYY-MM-DD HH:MM` in GMT+7 and quote amounts containing commas, such as `"1,000,000"`. Repeat steps 2–4 to see how the new transaction affects travel evidence, shared devices and flags.
