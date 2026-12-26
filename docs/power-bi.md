# Power BI Desktop: personal finance dashboard

Use the included synthetic data, not private transactions, for your portfolio.
Power BI Desktop is a separate Windows tool. This repository provides reproducible
input CSVs, instructions and a screenshot of the completed report; the local
PBIX is not distributed.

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
date to Date, category/type to Text, and month to Date (first day of month). Inspect for errors, then Close & Apply.

The transactional fact table is the source of truth. Do not append the
monthly or category summary tables to the fact table: they are already
aggregated and would double-count transactions.

## 3. Date table and relationship

In Modeling > New table, use:

```dax
Calendar =
ADDCOLUMNS(
    CALENDAR(
        DATE(YEAR(MIN(Transactions[date])), 1, 1),
        DATE(YEAR(MAX(Transactions[date])), 12, 31)
    ),
    "Year Month", FORMAT([Date], "yyyy-MM"),
    "Month Sort", YEAR([Date]) * 100 + MONTH([Date])
)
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
| KPI cards | Total Income, Total Expenses, Net Cash Flow, Transaction Count, Savings Rate |
| Clustered column chart | Calendar[Year Month], Total Income and Total Expenses |
| Line chart | Calendar[Year Month], Net Cash Flow |
| Bar chart | category, Total Expenses; visual filter type = Expense |
| Month dropdown slicer | Calendar[Year Month] |

Optionally add a transaction amount column using
`Amount CAD = Transactions[amount_cents] / 100`, formatted as currency.
Compare totals to the CLI monthly report before sharing. Save PBIX locally
and take a screenshot of synthetic data only. PBIX binary files are ignored
by Git by default; review and explicitly share only synthetic-data artifacts.

## Verified dashboard

![Completed synthetic-data dashboard](../assets/power-bi-dashboard.webp)

With December 2026 selected: income $2,900.00, expenses $2,150.54,
net cash flow $749.46, transaction count 28 and savings rate 25.84%.
Clearing the slicer restores all 336 transactions. The expense breakdown
uses a visual-level Expense filter so the income KPI remains unaffected.
The screenshot is for portfolio demonstration; only synthetic data is shown.

## Interview explanation

Power Query performs extract/transform/load preparation. DAX measures evaluate
in filter context, so they recalculate when slicers change. The Calendar
dimension supports consistent time-based analysis. Integer cents prevent
floating-point inaccuracies during source aggregation; converting to dollars
is a presentation concern. The design separates operational CRUD from BI.
