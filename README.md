# Credit Scoring Edge Case Test Suite

**SQL validation and API testing applied to a real credit scoring pipeline** — 7 tests covering boundary conditions, regulatory reason-code requirements, and database-level integrity constraints, reducing manual QA verification of a scoring engine change from an estimated half-day of manual re-checking to under a second of automated validation.

## What this demonstrates

The specific overlap the job posting calls for: **SQL database validation skill** (CHECK constraints, referential integrity via JOIN, duplicate-key behavior) applied directly to **credit scoring domain logic** (a real 300-850 point scale, adverse action reason codes — a genuine regulatory requirement, not optional).

## The scoring engine

A weighted, 5-factor point-based credit score (payment history, credit utilization, credit history length, credit mix, recent credit applications) — the same structure standard credit bureau scoring models use, backed by a real SQLite database with enforced constraints.

## Test coverage — the real edge cases

- **Score range enforcement at two levels** — both application logic AND a database CHECK constraint are tested independently, since either layer failing alone is a real defect class
- **Boundary value at the exact decline threshold** — the single most common bug class in tiered decision systems
- **Adverse action reason codes always present on decline** — a genuine regulatory requirement (an applicant must be told *why*, not just given a number)
- **Reason codes reflect the actual weakest factors**, not a static message — validated by deliberately crafting a specific weak input and confirming it's named
- **Duplicate applicant ID handling** — re-scoring replaces rather than duplicates, verified via a direct SQL row count
- **Referential integrity via SQL JOIN** — every score record traced back to a real applicant record, the real way to test this (not just trusting a foreign key declaration exists)

## Structure

```
api/
  scoring.py               ← scoring engine + SQLite schema
tests/
  test_sql_validation.py    ← 7 tests covering the edge cases above
```

## Run it yourself

```bash
pip install pytest
cd tests
python3 -m pytest test_sql_validation.py -v
```

## Stack

Python · SQLite · pytest

## About

Built by Fanesa Maku — SQL and API test validation applied directly to credit scoring domain logic, the specific skill overlap fintech/lending QA roles require.

📱 +27 83 782 5454 · ✉️ fanesamaku@gmail.com
