"""Generate clearly synthetic transactions in a separate SQLite database."""
import argparse
import random
from datetime import date
from pathlib import Path

from database import BudgetStore

EXPENSES = {
    "Groceries": (["grocery supermarket", "fresh produce market", "weekly grocery shop"], 2500, 14000),
    "Transport": (["bus fare transit", "train ticket", "metro pass"], 300, 4000),
    "Dining": (["coffee cafe", "restaurant meal", "takeout lunch"], 400, 5000),
    "Utilities": (["internet bill", "electricity payment", "mobile phone plan"], 3500, 13000),
    "Entertainment": (["cinema movie", "music subscription", "concert ticket"], 900, 5500),
    "Housing": (["monthly rent payment", "apartment rent", "rent transfer"], 85000, 95000),
}


def generate(path, seed=327):
    path = Path(path)
    if path.exists():
        raise FileExistsError("Demo database already exists; choose a new path.")
    rng = random.Random(seed)
    store = BudgetStore(path)
    for month in range(1, 13):
        for day in (1, 15):
            store.add(dict(date=date(2026, month, day).isoformat(), type="Income",
                           category="Employment", amount="1450.00", description="synthetic pay deposit"))
        for category, (descriptions, low, high) in EXPENSES.items():
            count = 1 if category == "Housing" else 5
            for _ in range(count):
                cents = rng.randint(low, high)
                store.add(dict(date=date(2026, month, rng.randint(1, 28)).isoformat(),
                               type="Expense", category=category, amount=f"{cents / 100:.2f}",
                               description=rng.choice(descriptions)))
    return store


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="demo.db")
    args = parser.parse_args()
    try:
        store = generate(args.db)
    except FileExistsError as error:
        parser.error(str(error))
    print(f"Created {store.summary()['count']} synthetic transactions in {args.db}")
