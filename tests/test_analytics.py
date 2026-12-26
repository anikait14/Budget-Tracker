import tempfile
import unittest
from pathlib import Path

import pandas as pd

from analytics import transaction_frame, monthly_summary, expenses_by_category, export_reports, narrative_report
from database import BudgetStore
from demo_data import generate
from insights import suggest_category, unusual_expenses, labeled_descriptions, evaluate_classifier


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = BudgetStore(self.root / "test.db")

    def add(self, amount, category="Food", kind="Expense", day=1, description="lunch"):
        return self.store.add(dict(date=f"2026-12-{day:02d}", type=kind, category=category,
                                   amount=amount, description=description))

    def test_monthly_totals_and_export(self):
        self.add("100", kind="Income", category="Employment")
        self.add("12.34")
        self.add("0.10", description="private description")
        frame = transaction_frame(self.store)
        row = monthly_summary(frame).iloc[0]
        self.assertEqual((row.income_cents, row.expense_cents, row.net_cents), (10000, 1244, 8756))
        self.assertEqual(expenses_by_category(frame).iloc[0].expense_cents, 1244)
        output = self.root / "reports"
        self.assertEqual(export_reports(self.store, output), 3)
        exported = pd.read_csv(output / "transactions.csv")
        self.assertNotIn("description", exported.columns)
        self.assertNotIn("private description", (output / "transactions.csv").read_text())
        self.assertIn("$87.56", narrative_report(self.store, "2026-12"))

    def test_empty_exports(self):
        self.assertEqual(export_reports(self.store, self.root / "empty"), 0)
        self.assertEqual(len(pd.read_csv(self.root / "empty" / "transactions.csv")), 0)
        self.assertIn("No transactions", narrative_report(self.store, "2026-12"))

    def test_outlier_uses_prior_history_only(self):
        for day in range(1, 6):
            self.add("10.00", day=day)
        flagged = self.add("1000.00", day=6)
        self.assertEqual([row["id"] for row in unusual_expenses(self.store)], [flagged])
        self.add("1000.00", category="Other", day=7)
        self.assertEqual(len(unusual_expenses(self.store)), 1)

    def test_demo_generation_evaluation_and_unknown_text(self):
        path = self.root / "demo.db"
        demo = generate(path)
        self.assertEqual(demo.summary()["count"], 336)
        with self.assertRaises(FileExistsError):
            generate(path)
        self.assertEqual(suggest_category(demo, "grocery supermarket")[0], "Groceries")
        self.assertIsNone(suggest_category(demo, "xyzzyplugh"))
        report, count = evaluate_classifier(demo)
        self.assertEqual(count, 6)
        self.assertIn("macro avg", report)

    def test_deduplicate_and_exclude_conflicting_labels(self):
        self.add("10", description="same text")
        self.add("10", description="same text")
        self.assertEqual(labeled_descriptions(self.store), [("same text", "Food")])
        self.add("10", category="Other", description="same text")
        self.assertEqual(labeled_descriptions(self.store), [])


if __name__ == "__main__":
    unittest.main()
