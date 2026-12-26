import csv
import tempfile
import unittest
from pathlib import Path

from database import BudgetStore, FIELDNAMES


def transaction(**overrides):
    return dict(date="2026-12-01", type="Expense", category="Food",
                amount="12.34", description="Lunch") | overrides


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.db"
        self.csv = Path(self.temp.name) / "legacy.csv"
        self.store = BudgetStore(self.db)

    def write_csv(self, records):
        with self.csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDNAMES)
            writer.writeheader()
            writer.writerows(records)

    def test_crud_and_persistence(self):
        first = self.store.add(transaction())
        second = self.store.add(transaction(amount="2.00"))
        reopened = BudgetStore(self.db)
        self.assertEqual(reopened.get(first)["amount_cents"], 1234)
        reopened.update(first, transaction(amount="15.00"))
        reopened.delete(second)
        self.assertEqual(reopened.get(first)["amount_cents"], 1500)
        self.assertEqual(reopened.summary()["count"], 1)
        with self.assertRaises(ValueError):
            reopened.get(second)

    def test_exact_money_totals(self):
        self.store.add(transaction(type="Income", amount="0.10"))
        self.store.add(transaction(type="Income", amount="0.20"))
        self.store.add(transaction(amount="0.11"))
        self.assertEqual(self.store.summary(), {"income": 30, "expenses": 11, "count": 3})

    def test_invalid_input(self):
        for changes in ({"amount":"NaN"}, {"amount":"0"}, {"amount":"1.001"},
                        {"amount":"Infinity"}, {"type":"Other"}, {"date":"2026-02-30"},
                        {"category":""}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.store.add(transaction(**changes))
        self.assertEqual(self.store.summary()["count"], 0)

    def test_filter_search_and_sql_injection(self):
        self.store.add(transaction())
        self.store.add(transaction(category="Transport", description="O'Brien commute"))
        self.assertEqual(len(self.store.list_transactions(search="LUNCH", category="Food")), 1)
        self.assertEqual(len(self.store.list_transactions(search="O'Brien")), 1)
        self.assertEqual(self.store.list_transactions(search="' OR 1=1 --"), [])
        self.assertEqual(self.store.summary()["count"], 2)

    def test_migration_idempotent_preserves_original_and_duplicates(self):
        self.write_csv([transaction(), transaction()])
        original = self.csv.read_bytes()
        self.assertEqual(self.store.migrate_csv(self.csv), 2)
        self.assertEqual(BudgetStore(self.db, self.csv).summary()["count"], 2)
        self.assertEqual(self.csv.read_bytes(), original)

    def test_failed_migration_rolls_back(self):
        self.write_csv([transaction(), transaction(amount="bad")])
        with self.assertRaises(ValueError):
            self.store.migrate_csv(self.csv)
        self.assertEqual(self.store.summary()["count"], 0)
        self.write_csv([transaction()])
        self.assertEqual(self.store.migrate_csv(self.csv), 1)

    def test_primary_keys_not_reused(self):
        original = self.store.add(transaction())
        self.store.delete(original)
        self.assertNotEqual(original, self.store.add(transaction()))


if __name__ == "__main__":
    unittest.main()
