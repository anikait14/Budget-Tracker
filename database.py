"""SQLite persistence and validation for the personal finance tracker."""
import csv
import sqlite3
from contextlib import closing, contextmanager
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDNAMES = ["date", "type", "category", "amount", "description"]
MAX_CENTS = 100_000_000_000  # one billion dollars per transaction


def validate_transaction(record):
    """Return validated fields in database order, with money in integer cents."""
    try:
        raw_date = str(record["date"]).strip()
        transaction_date = date.fromisoformat(raw_date).isoformat()
        if raw_date != transaction_date:
            raise ValueError("Date must be YYYY-MM-DD.")
        kind = str(record["type"]).strip()
        category = str(record["category"]).strip()
        description = str(record.get("description") or "").strip()
        amount = Decimal(str(record["amount"]).strip())
        if kind not in ("Income", "Expense") or not category:
            raise ValueError("Choose Income or Expense and enter a category.")
        if not amount.is_finite() or not 0 < amount <= Decimal(MAX_CENTS) / 100:
            raise ValueError("Amount must be positive and within the supported range.")
        cents = amount * 100
        if cents != cents.to_integral_value():
            raise ValueError("Amount must have at most two decimal places.")
        return transaction_date, kind, category, int(cents), description
    except (KeyError, InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid transaction fields.") from exc


class BudgetStore:
    def __init__(self, db_path="budget_data.db", legacy_csv=None):
        self.path = Path(db_path)
        with self.connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    type TEXT NOT NULL CHECK(type IN ('Income', 'Expense')),
                    category TEXT NOT NULL CHECK(length(trim(category)) > 0),
                    amount_cents INTEGER NOT NULL
                        CHECK(typeof(amount_cents) = 'integer' AND amount_cents > 0),
                    description TEXT NOT NULL DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date);
                CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category);
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
            """)
        self.migrated_count = self.migrate_csv(legacy_csv) if legacy_csv else 0

    @contextmanager
    def connection(self):
        # The connection context commits on success and rolls back on error.
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            yield conn

    def migrate_csv(self, csv_path):
        """Import the original CSV once; reject invalid input without partial writes."""
        path = Path(csv_path)
        if not path.exists():
            return 0
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM metadata WHERE key = 'legacy_csv_imported'").fetchone():
                return 0
            rows = []
            with path.open(newline="", encoding="utf-8-sig") as source:
                reader = csv.DictReader(source)
                if not reader.fieldnames or not set(FIELDNAMES).issubset(reader.fieldnames):
                    raise ValueError("Legacy CSV is missing required transaction columns.")
                for row in reader:
                    try:
                        rows.append(validate_transaction(row))
                    except ValueError as exc:
                        raise ValueError(f"Legacy CSV line {reader.line_num}: {exc}") from exc
            conn.executemany(
                "INSERT INTO transactions(date,type,category,amount_cents,description) VALUES (?,?,?,?,?)",
                rows,
            )
            conn.execute("INSERT INTO metadata VALUES ('legacy_csv_imported', ?)", (str(len(rows)),))
        return len(rows)

    @staticmethod
    def as_record(row):
        record = dict(row)
        record["amount"] = Decimal(record["amount_cents"]) / 100
        return record

    def list_transactions(self, search="", category=None):
        sql = """SELECT * FROM transactions WHERE
            instr(lower(date || ' ' || type || ' ' || category || ' ' ||
                  printf('%.2f', amount_cents / 100.0) || ' ' || description), lower(?)) > 0"""
        # Empty search should show every record (SQLite instr(text, '') is 1).
        args = [search.strip()]
        if category is not None:
            sql += " AND category = ?"
            args.append(category)
        sql += " ORDER BY date DESC, id DESC"
        with self.connection() as conn:
            return [self.as_record(row) for row in conn.execute(sql, args)]

    def get(self, transaction_id):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,)).fetchone()
        if row is None:
            raise ValueError("Transaction no longer exists.")
        return self.as_record(row)

    def add(self, transaction):
        values = validate_transaction(transaction)
        with self.connection() as conn:
            cursor = conn.execute(
                "INSERT INTO transactions(date,type,category,amount_cents,description) VALUES (?,?,?,?,?)",
                values,
            )
            return cursor.lastrowid

    def update(self, transaction_id, transaction):
        values = validate_transaction(transaction)
        with self.connection() as conn:
            cursor = conn.execute(
                """UPDATE transactions SET date=?, type=?, category=?, amount_cents=?,
                   description=? WHERE id=?""", (*values, transaction_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Transaction no longer exists.")

    def delete(self, transaction_id):
        with self.connection() as conn:
            if conn.execute("DELETE FROM transactions WHERE id=?", (transaction_id,)).rowcount != 1:
                raise ValueError("Transaction no longer exists.")

    def categories(self):
        with self.connection() as conn:
            return [row[0] for row in conn.execute("SELECT DISTINCT category FROM transactions ORDER BY category")]

    def summary(self):
        with self.connection() as conn:
            result = conn.execute("""
                SELECT COALESCE(SUM(CASE WHEN type='Income' THEN amount_cents ELSE 0 END),0) income,
                       COALESCE(SUM(CASE WHEN type='Expense' THEN amount_cents ELSE 0 END),0) expenses,
                       COUNT(*) count FROM transactions
            """).fetchone()
        return dict(result)
