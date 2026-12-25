# Power BI Desktop: personal finance dashboard

Use the included synthetic data, not private transactions, for your portfolio.
Power BI Desktop is a separate Windows tool. This repository provides reproducible
input CSVs and instructions, not a prebuilt or tested PBIX file.

## 1. Generate a demo data source

From the project directory in PowerShell:

```powershell
python -m pip install -r requirements.txt
python demo_data.py --db demo.db
python analytics.py --db demo.db --out reports/demo --month 2026-12
```

Run the generator once; it refuses to overwrite an existing database.
Repeat the export after changes; Power BI can refresh the CSV.

## 2. Power Query

In Power BI Desktop select Get Data > Text/CSV, then select
`reports/demo/transactions.csv`. Choose Transform Data and name the query
Transactions. Set transaction_id and all *_cents columns to Whole Number,
date to Date, and category/type/month to Text. Inspect for errors, then Close & Apply.

The transactional fact table is the source of truth. Do not append the
monthly or category summary tables to the fact table: they are already
aggregated and would double-count transactions.

## 3. Date table and relationship

In Modeling > New table, use:

```dax
Calendar = CALENDAR(MIN(Transactions[date]), MAX(Transactions[date]))
```

New calculated columns in Calendar:

```dax
Year Month = FORMAT('Calendar'[Date], "yyyy-MM")
Month Sort = YEAR('Calendar'[Date]) * 100 + MONTH('Calendar'[Date])
```

Sort Year Month by Month Sort. Mark Calendar as the date table using Date;
create a one-to-many relationship Calendar[Date] -> Transactions[date],
single-direction filter from Calendar to Transactions.

## 4. Measures (create separately using New measure)

```dax
Total Income = DIVIDE(SUM(Transactions[income_cents]), 100)
Total Expenses = DIVIDE(SUM(Transactions[expense_cents]), 100)
Net Cash Flow = [Total Income] - [Total Expenses]
Transaction Count = COUNTROWS(Transactions)
Savings Rate = DIVIDE([Net Cash Flow], [Total Income])
```

Format money measures as CAD currency and Savings Rate as percentage.
Savings Rate is undefined when income is zero; DIVIDE returns blank.

## 5. Build the visuals

| Visual | Fields |
| --- | --- |
| KPI cards | Total Income, Total Expenses, Net Cash Flow, Transaction Count |
| Clustered column chart | Calendar[Year Month], Total Income and Total Expenses |
| Line chart | Calendar[Year Month], Net Cash Flow |
| Bar chart | category, Total Expenses; visual filter type = Expense |
| Slicers | Calendar[Year Month], category, type |
| Table | date, type, category, amount_cents (or an amount measure) |

Optionally add a transaction amount column using
`Amount CAD = Transactions[amount_cents] / 100`, formatted as currency.
Compare totals to the CLI monthly report before sharing. Save PBIX locally
and take a screenshot of synthetic data only. PBIX binary files are ignored
by Git by default; review and explicitly share only synthetic-data artifacts.

## Interview explanation

Power Query performs extract/transform/load preparation. DAX measures evaluate
in filter context, so they recalculate when slicers change. The Calendar
dimension supports consistent time-based analysis. Integer cents prevent
floating-point inaccuracies during source aggregation; converting to dollars
is a presentation concern. The design separates operational CRUD from BI.
