# Personal Finance Analytics Platform

An upgrade of the original Python/Tkinter Budget Tracker. It combines
transaction management, a persistent SQL database, a pandas reporting
pipeline, and local machine-learning category suggestions.

## Features

- Add, search, filter, edit and delete income and expense transactions.
- SQLite persistence, stable transaction IDs and exact integer-cent arithmetic.
- One-time migration from the original CSV (the CSV is left untouched).
- CSV and formatted Excel exports; analytics exports omit descriptions.
- Monthly income, expense, net cash flow and category reporting.
- Category suggestions using TF-IDF and logistic regression; users approve
  suggestions before the UI fills the category.
- Unusual-expense screening using the interquartile range (IQR) of earlier
  expenses in the same category. This is not fraud detection.
- Reproducible synthetic demo data and a Power BI build guide.
- Automated regression tests.

## Setup

Requires Python 3.10+ with Tkinter (install Python 3.12 for the tested environment).
From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe Budget_Project.py
```

Inputs and reports are local. The app opens `budget_data.db` in the current
working directory. If `budget_data.csv` from the old version exists there,
the initial migration validates and imports every row in a single SQL
transaction, records a marker to avoid duplicate imports, and never modifies
the source file. Invalid CSV rows stop migration with a line number; correct
the source after making a backup, then restart. Do not edit or delete the
database just to retry migration. Back up your database before upgrades.
The desktop app also supports the standard CSV/Excel exports.

## Run analytics on synthetic data

```powershell
.venv\Scripts\python.exe demo_data.py --db demo.db
.venv\Scripts\python.exe analytics.py --db demo.db --out reports/demo --month 2026-12
.venv\Scripts\python.exe insights.py --db demo.db --suggest "grocery supermarket"
.venv\Scripts\python.exe insights.py --db demo.db --evaluate
.venv\Scripts\python.exe insights.py --db demo.db --outliers
```

The demo generator creates 336 fictional transactions and refuses to overwrite
an existing database. The reports contain transaction facts, monthly totals
and expenses by category. Replace demo.db with budget_data.db for local
analysis of your own data, but never publish personal financial data.

Follow [Power BI Desktop setup](docs/power-bi.md) for the Power Query steps,
date dimension, DAX measures, and chart layout. No PBIX file is included:
build and validate that part on Windows.

## Architecture

```mermaid
flowchart TD
    GUI[Tkinter transaction manager] --> DB[BudgetStore: SQLite]
    CSV[Legacy CSV] -->|one-time validated import| DB
    DB --> Analytics[pandas aggregation and exports]
    Analytics --> BI[Power BI Desktop]
    DB --> ML[TF-IDF and logistic regression]
    DB --> IQR[Historical IQR screening]
    ML -->|user-approved suggestion| GUI
```

| File | Purpose |
| --- | --- |
| Budget_Project.py | Existing desktop interface and UI integration |
| database.py | Validation, SQL queries, migration and exact money totals |
| analytics.py | Reporting pipeline and deterministic local monthly narrative |
| demo_data.py | Reproducible synthetic financial dataset |
| insights.py | Category suggestions, evaluation, and unusual expense screening |
| docs/power-bi.md | Power Query, data model, DAX and visualization instructions |
| docs/implementation-notes.md | Interview-ready explanation of design and trade-offs |
| tests/ | Automated regression checks |

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use temporary databases and never read real financial records.
CI runs the same suite using Python 3.12. The graphical Tkinter interface
requires a desktop display and still needs a manual smoke test on Windows.

## Limitations and future work

This is a single-user educational prototype, not a production banking system.
SQLite is not encrypted in this app, and data is stored locally. A local
deterministic narrative is included; no LLM API or secret key is needed or
implemented yet. Category suggestions require enough history and are not
automatically saved. The demonstration evaluation uses a tiny synthetic
holdout: it is not evidence of production performance. More diverse labeled
data, calibrated confidence thresholds, temporal evaluation and monitoring
would be needed for real-world use. Power BI Desktop setup and PBIX validation
must be completed separately.
