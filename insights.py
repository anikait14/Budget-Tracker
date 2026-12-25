"""Local ML category suggestions and explainable unusual-expense screening."""
import argparse
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline

from database import BudgetStore


def labeled_descriptions(store, kind="Expense"):
    """Deduplicate normalized descriptions; omit ambiguous or blank labels."""
    examples = {}
    for row in store.list_transactions():
        if row["type"] != kind:
            continue
        text = " ".join(row["description"].lower().split())
        if text:
            examples.setdefault(text, set()).add(row["category"])
    return sorted((text, next(iter(labels))) for text, labels in examples.items() if len(labels) == 1)


def make_classifier():
    return make_pipeline(TfidfVectorizer(ngram_range=(1, 2)), LogisticRegression(max_iter=500))


def train_classifier(store, kind="Expense"):
    examples = labeled_descriptions(store, kind)
    if len(examples) < 4 or len({label for _, label in examples}) < 2:
        raise ValueError("At least four distinct descriptions and two categories are required.")
    classifier = make_classifier()
    classifier.fit([text for text, _ in examples], [label for _, label in examples])
    return classifier


def suggest_category(store, description, kind="Expense"):
    if not description.strip():
        raise ValueError("Enter a transaction description.")
    model = train_classifier(store, kind)
    normalized = " ".join(description.lower().split())
    if model[0].transform([normalized]).nnz == 0:
        return None  # Unknown text: decline instead of guessing.
    scores = model.predict_proba([normalized])[0]
    top = int(scores.argmax())
    # This is an uncalibrated model score, not a guarantee of accuracy.
    return str(model.classes_[top]), float(scores[top])


def evaluate_classifier(store, kind="Expense"):
    """Hold out a distinct normalized description from every category.

    Repeated transaction descriptions cannot leak between the two sets.
    This is a small demonstration, not a production accuracy estimate.
    """
    groups = {}
    for text, label in labeled_descriptions(store, kind):
        groups.setdefault(label, []).append(text)
    if len(groups) < 2 or any(len(texts) < 3 for texts in groups.values()):
        raise ValueError("Evaluation needs at least three distinct descriptions per category.")
    training, testing = [], []
    rng = np.random.default_rng(327)
    for label, texts in sorted(groups.items()):
        shuffled = rng.permutation(texts).tolist()
        testing.append((shuffled[0], label))
        training.extend((text, label) for text in shuffled[1:])
    model = make_classifier()
    model.fit([t for t, _ in training], [label for _, label in training])
    predictions = model.predict([t for t, _ in testing])
    return classification_report([label for _, label in testing], predictions, zero_division=0), len(testing)


def unusual_expenses(store, minimum_history=5):
    """Compare each expense to earlier same-category amounts using Tukey's IQR fence."""
    if minimum_history < 3:
        raise ValueError("Minimum history must be at least three.")
    history, flags = {}, []
    rows = sorted(store.list_transactions(), key=lambda row: (row["date"], row["id"]))
    for row in rows:
        if row["type"] != "Expense":
            continue
        past = history.setdefault(row["category"], [])
        if len(past) >= minimum_history:
            q1, q3 = np.percentile(past, [25, 75])
            upper = q3 + 1.5 * (q3 - q1)
            if row["amount_cents"] > upper:
                flags.append({"id": row["id"], "date": row["date"], "category": row["category"],
                              "amount_cents": row["amount_cents"], "upper_cents": float(upper)})
        past.append(row["amount_cents"])
    return flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="budget_data.db")
    parser.add_argument("--type", choices=["Income", "Expense"], default="Expense")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--suggest", metavar="DESCRIPTION")
    group.add_argument("--evaluate", action="store_true")
    group.add_argument("--outliers", action="store_true")
    args = parser.parse_args()
    if not Path(args.db).is_file():
        parser.error("Database does not exist.")
    store = BudgetStore(args.db)
    try:
        if args.suggest is not None:
            result = suggest_category(store, args.suggest, args.type)
            if result is None:
                print("Unknown wording; select a category manually.")
            else:
                print(f"Suggested category: {result[0]} (uncalibrated model score: {result[1]:.2f})")
        elif args.evaluate:
            report, count = evaluate_classifier(store, args.type)
            print(f"Distinct held-out descriptions: {count}\n{report}")
        else:
            flags = unusual_expenses(store)
            for row in flags:
                print(f"{row['date']}: {row['category']} - ${row['amount_cents']/100:,.2f} "
                      f"(historical upper fence ${row['upper_cents']/100:,.2f})")
            print(f"{len(flags)} unusual expenses; a flag is not evidence of fraud.")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
