"""
Credit Scoring Engine — a simplified point-based scoring model (300-850
range, matching standard credit bureau scales) backed by SQLite, with
adverse action reason codes: a REAL regulatory requirement (under both
the NCA and international credit reporting standards) that a declined
or lower-scored applicant must be told the specific top reasons why —
not just a number.
"""
import sqlite3
from pathlib import Path
from dataclasses import dataclass

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "credit_scoring.db"

SCORE_MIN, SCORE_MAX = 300, 850
DECLINE_THRESHOLD = 580

SCORING_FACTORS = [
    ("payment_history_score", 0.35, "Payment history"),
    ("credit_utilization_score", 0.30, "Credit utilization"),
    ("credit_history_length_score", 0.15, "Length of credit history"),
    ("credit_mix_score", 0.10, "Credit mix"),
    ("new_credit_score", 0.10, "Recent credit applications"),
]


def init_database():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applicants (
            applicant_id TEXT PRIMARY KEY,
            payment_history_score INTEGER,
            credit_utilization_score INTEGER,
            credit_history_length_score INTEGER,
            credit_mix_score INTEGER,
            new_credit_score INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS credit_scores (
            applicant_id TEXT PRIMARY KEY,
            final_score INTEGER NOT NULL CHECK (final_score BETWEEN 300 AND 850),
            decision TEXT NOT NULL,
            top_reason_codes TEXT,
            FOREIGN KEY (applicant_id) REFERENCES applicants(applicant_id)
        )
    """)
    conn.commit()
    return conn


def insert_applicant(conn, applicant_id, factor_scores: dict):
    """factor_scores: dict of the 5 sub-scores, each 0-100."""
    conn.execute(
        """INSERT OR REPLACE INTO applicants
           (applicant_id, payment_history_score, credit_utilization_score,
            credit_history_length_score, credit_mix_score, new_credit_score)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (applicant_id, factor_scores["payment_history_score"], factor_scores["credit_utilization_score"],
         factor_scores["credit_history_length_score"], factor_scores["credit_mix_score"],
         factor_scores["new_credit_score"]),
    )
    conn.commit()


def compute_score_and_reasons(factor_scores: dict):
    """
    Weighted composite, scaled to the 300-850 range. Adverse action reason
    codes are generated from the LOWEST-scoring factors — the real
    regulatory practice of explaining a decision by its weakest inputs,
    not just returning a number.
    """
    weighted_sum = sum(factor_scores[key] * weight for key, weight, _ in SCORING_FACTORS)
    final_score = int(SCORE_MIN + (weighted_sum / 100) * (SCORE_MAX - SCORE_MIN))
    final_score = max(SCORE_MIN, min(SCORE_MAX, final_score))

    decision = "Decline" if final_score < DECLINE_THRESHOLD else "Approve"

    # Reason codes: the 2 lowest-scoring factors, by weighted contribution
    sorted_factors = sorted(SCORING_FACTORS, key=lambda f: factor_scores[f[0]])
    top_reasons = [label for _, _, label in sorted_factors[:2]]

    return final_score, decision, ", ".join(top_reasons)


def score_applicant(conn, applicant_id, factor_scores: dict):
    insert_applicant(conn, applicant_id, factor_scores)
    final_score, decision, reasons = compute_score_and_reasons(factor_scores)

    conn.execute(
        """INSERT OR REPLACE INTO credit_scores
           (applicant_id, final_score, decision, top_reason_codes)
           VALUES (?, ?, ?, ?)""",
        (applicant_id, final_score, decision, reasons),
    )
    conn.commit()
    return {"applicant_id": applicant_id, "final_score": final_score, "decision": decision, "top_reason_codes": reasons}
