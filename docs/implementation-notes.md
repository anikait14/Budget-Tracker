# Implementation walkthrough and interview preparation

## Phase 1: SQL database

The original app read the whole CSV into a list and rewrote every row after
every mutation. SQLite is a lightweight relational database included with
Python. It persists rows in a file, supports SQL queries, constraints and
transactions, and avoids needing a server for a single-user desktop app.

- The primary key id remains stable when rows move or are filtered. The
  treeview uses that ID, not a list index, to edit or delete the correct row.
- A database module separates persistence from presentation.
- Parameterized queries bind input as data rather than executable SQL.
- Amounts are validated with Decimal and stored as integer cents. For example,
  0.10 + 0.20 is represented as 10 + 20 = 30 cents, avoiding binary float
  rounding errors. Dollar conversion occurs only at presentation.
- CHECK constraints reject invalid types and non-positive integer amounts.
  The Python validator additionally enforces calendar dates and precision.
- The migration has an all-or-nothing transaction and an import marker;
  genuine duplicate transactions are kept, but rerunning the import does
  not add a second copy. The original CSV remains available for recovery.
- Indexes help date/category queries; the description search uses a substring
  scan, a reasonable trade-off at desktop scale.

Interview: Why SQL over CSV? What are transactions, primary keys,
parameterized queries and database constraints? What trade-offs make SQLite
appropriate versus PostgreSQL? Why not store monetary values as floats?

## Phase 2: Analytics and ETL

Extract transaction facts using a SQL SELECT, transform them with pandas
(date parsing, grouping by month and category, signed net flow, income and
expense columns), and load the resulting CSVs for BI. SQL is the source of
truth; exports are reproducible snapshots, not a second editable ledger.
Descriptions are omitted to minimize exposure.

The monthly summary and category tables allow validation independent of a
visualization. They are not additional transaction rows. Net cash flow is
income less expenses; it is not necessarily a bank account balance because
the app has no opening balances or account reconciliation.

Interview: What's ETL? Why separate raw and aggregate data? How can report
totals be reconciled? How does a groupby differ from a SQL GROUP BY?

## Phase 3: Power BI

The guide creates a fact table plus Calendar dimension, a simple star-style
model. Power Query imports/transforms data and DAX calculates measures in
filter context. Slicers change totals dynamically. The Power BI report was built on Windows and tested with the December slicer:
all five KPI cards updated, and the count changed from 336 to 28. The repository
includes the screenshot and reproducible building instructions, not the PBIX.

Interview: What's the difference between Power Query and DAX? Why does a
measure respond to a slicer? Why avoid double-counting preaggregated tables?

## Phase 4: Applied ML and risk screening

TF-IDF maps words and two-word sequences to numerical features. Logistic
regression learns categories from labeled descriptions. Duplicate examples
are collapsed and ambiguous labels are dropped. A holdout contains unseen
normalized descriptions; it tests limited generalization compared to
splitting duplicate transactions at random. The synthetic demo is not a
benchmark: only six descriptions are held out, and overlapping language can
cause wrong predictions. The UI asks for confirmation and refuses entirely
unknown vocabulary; scores are not calibrated probabilities.

Historical IQR screening computes Q1, Q3 and the upper fence Q3 + 1.5*IQR for
previous expenses in the same category. A transaction above the fence is
flagged for review. It uses no future transactions to classify an earlier
one, and requires five prior observations. It is a statistical heuristic,
not a trained fraud detector. Seasonal or one-off transactions can be valid.

The local narrative is deterministic. An optional LLM could summarize
aggregates in a future phase, but no customer records should be sent without
consent and appropriate controls. Do not claim the current version uses an LLM.

Interview: Explain supervised learning, TF-IDF, logistic regression,
data leakage, precision/recall/F1, the IQR rule, and why human review matters.

## Phase 5: Verification and safe publication

Unit/integration tests cover CRUD, exact money arithmetic, persistence,
parameterized inputs, migration rollback, reports, privacy, ML and the
outlier rule. GitHub Actions can reproduce the suite on each push. The app was launched on Windows and five test records survived restart;
additional manual edit, filter, delete, and export checks remain. Review the changes on a feature branch before merge.
Never commit private databases, report exports, credentials or a PBIX with
private data. This is an AI-assisted implementation; be ready to reproduce
and explain its design honestly in interviews rather than claiming independent
authorship of every line.
