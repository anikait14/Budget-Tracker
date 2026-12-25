"""Prepare consistent, description-free datasets for Power BI and monthly reports."""
import argparse
from pathlib import Path

import pandas as pd

from database import BudgetStore


def transaction_frame(store):
    with store.connection() as conn:
        frame = pd.read_sql_query("""
            SELECT id AS transaction_id, date, type, category, amount_cents
            FROM transactions ORDER BY date, id
        """, conn)
    frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d")
    frame["month"] = frame["date"].dt.strftime("%Y-%m")
    frame["category"] = frame["category"].str.strip()
    # Keep cents as integers throughout aggregations.
    frame["income_cents"] = frame["amount_cents"].where(frame["type"] == "Income", 0)
    frame["expense_cents"] = frame["amount_cents"].where(frame["type"] == "Expense", 0)
    frame["net_cents"] = frame["income_cents"] - frame["expense_cents"]
    return frame


def monthly_summary(frame):
    result = frame.groupby("month", as_index=False).agg(
        income_cents=("income_cents", "sum"),
        expense_cents=("expense_cents", "sum"),
        transaction_count=("transaction_id", "count"),
    )
    result["net_cents"] = result["income_cents"] - result["expense_cents"]
    return result


def expenses_by_category(frame):
    return (frame.loc[frame["type"] == "Expense"]
            .groupby(["month", "category"], as_index=False)
            .agg(expense_cents=("expense_cents", "sum"),
                 transaction_count=("transaction_id", "count")))


def export_reports(store, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    frame = transaction_frame(store)
    outputs = {
        "transactions.csv": frame,
        "monthly_summary.csv": monthly_summary(frame),
        "expenses_by_category.csv": expenses_by_category(frame),
    }
    for filename, data in outputs.items():
        # Category names are user input: neutralize spreadsheet formulas.
        output = data.copy()
        if "category" in output:
            output["category"] = output["category"].map(
                lambda value: "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
            )
        output.to_csv(destination / filename, index=False, date_format="%Y-%m-%d")
    return len(frame)


def narrative_report(store, month):
    """Deterministic local summary; no external AI service or financial advice."""
    frame = transaction_frame(store)
    current = monthly_summary(frame)
    selected = current[current["month"] == month]
    if selected.empty:
        return f"No transactions recorded for {month}."
    row = selected.iloc[0]
    categories = expenses_by_category(frame)
    categories = categories[categories["month"] == month].sort_values("expense_cents", ascending=False)
    result = (
        f"{month}: {int(row['transaction_count'])} transactions. "
        f"Income ${int(row['income_cents']) / 100:,.2f}; "
        f"expenses ${int(row['expense_cents']) / 100:,.2f}; "
        f"net cash flow ${int(row['net_cents']) / 100:,.2f}."
    )
    if not categories.empty:
        top = categories.iloc[0]
        result += f" Largest expense category: {top['category']} (${int(top['expense_cents']) / 100:,.2f})."
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="budget_data.db")
    parser.add_argument("--out", default="reports")
    parser.add_argument("--month", help="Print a local summary for YYYY-MM.")
    args = parser.parse_args()
    if not Path(args.db).is_file():
        parser.error("Database does not exist; run the app or generate demo data first.")
    store = BudgetStore(args.db)
    print(f"Exported {export_reports(store, args.out)} transactions to {args.out}")
    if args.month:
        print(narrative_report(store, args.month))


if __name__ == "__main__":
    main()
