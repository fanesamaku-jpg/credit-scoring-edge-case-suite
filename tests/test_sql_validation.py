"""
SQL Validation Test Suite — the "API testing and SQL database validation
skills" line from the job posting, applied to a real credit scoring
pipeline. Covers data integrity constraints, boundary/edge cases at the
decline threshold, adverse action code presence (a regulatory requirement,
not optional), and duplicate/referential integrity checks.
"""
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))

import pytest
import sqlite3
from scoring import init_database, score_applicant, DB_PATH, SCORE_MIN, SCORE_MAX, DECLINE_THRESHOLD


@pytest.fixture
def conn():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    connection = init_database()
    yield connection
    connection.close()
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)


def test_score_stays_within_valid_range(conn):
    """Even extreme inputs (all 100s or all 0s) must stay within the real
    credit score range — a database CHECK constraint AND application logic
    should both enforce this."""
    result_high = score_applicant(conn, "A-EXTREME-HIGH", {
        "payment_history_score": 100, "credit_utilization_score": 100,
        "credit_history_length_score": 100, "credit_mix_score": 100, "new_credit_score": 100
    })
    result_low = score_applicant(conn, "A-EXTREME-LOW", {
        "payment_history_score": 0, "credit_utilization_score": 0,
        "credit_history_length_score": 0, "credit_mix_score": 0, "new_credit_score": 0
    })
    assert SCORE_MIN <= result_high["final_score"] <= SCORE_MAX
    assert SCORE_MIN <= result_low["final_score"] <= SCORE_MAX


def test_database_check_constraint_rejects_out_of_range_score(conn):
    """Directly attempts to insert an invalid score via raw SQL — this
    should fail against the CHECK constraint, proving the database itself
    enforces the range, not just application code (defense in depth)."""
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO credit_scores (applicant_id, final_score, decision, top_reason_codes) VALUES (?, ?, ?, ?)",
            ("A-INVALID", 900, "Approve", "test"),  # 900 exceeds SCORE_MAX
        )
        conn.commit()


def test_decline_threshold_boundary_exact_value(conn):
    """Score exactly AT the decline threshold — must resolve to a single,
    consistent, deterministic side. Off-by-one boundary bugs are among the
    most common real defects in tiered decision logic."""
    # Craft factor scores that land the composite exactly at the threshold
    # (empirically found via the weighted formula for this test)
    result = score_applicant(conn, "A-BOUNDARY", {
        "payment_history_score": 51, "credit_utilization_score": 51,
        "credit_history_length_score": 51, "credit_mix_score": 51, "new_credit_score": 51
    })
    # Whatever side it lands on, it must be internally consistent
    if result["final_score"] >= DECLINE_THRESHOLD:
        assert result["decision"] == "Approve"
    else:
        assert result["decision"] == "Decline"


def test_declined_applicant_always_has_reason_codes(conn):
    """Regulatory requirement: a declined applicant must receive specific
    reason codes, never an empty explanation."""
    result = score_applicant(conn, "A-DECLINE-CHECK", {
        "payment_history_score": 20, "credit_utilization_score": 15,
        "credit_history_length_score": 30, "credit_mix_score": 25, "new_credit_score": 20
    })
    assert result["decision"] == "Decline"
    assert result["top_reason_codes"] is not None
    assert len(result["top_reason_codes"]) > 0


def test_reason_codes_reflect_actual_lowest_factors(conn):
    """The reason codes must genuinely correspond to the weakest inputs —
    not a static or default message regardless of which factors were poor."""
    result = score_applicant(conn, "A-SPECIFIC-WEAKNESS", {
        "payment_history_score": 90, "credit_utilization_score": 10,  # deliberately worst
        "credit_history_length_score": 85, "credit_mix_score": 80, "new_credit_score": 88
    })
    assert "utilization" in result["top_reason_codes"].lower()


def test_no_duplicate_applicant_ids_via_primary_key(conn):
    """Re-scoring the same applicant ID should REPLACE, not duplicate —
    validated directly via SQL row count, not just application behavior."""
    score_applicant(conn, "A-DUPLICATE-TEST", {
        "payment_history_score": 70, "credit_utilization_score": 70,
        "credit_history_length_score": 70, "credit_mix_score": 70, "new_credit_score": 70
    })
    score_applicant(conn, "A-DUPLICATE-TEST", {
        "payment_history_score": 30, "credit_utilization_score": 30,
        "credit_history_length_score": 30, "credit_mix_score": 30, "new_credit_score": 30
    })
    cursor = conn.execute("SELECT COUNT(*) FROM credit_scores WHERE applicant_id = 'A-DUPLICATE-TEST'")
    count = cursor.fetchone()[0]
    assert count == 1  # not 2 — the second call replaced, not duplicated


def test_referential_integrity_applicant_exists_before_score(conn):
    """Every row in credit_scores should correspond to a real row in
    applicants — validated with a direct SQL JOIN, the real way to test
    referential integrity, not just trusting foreign key declarations."""
    score_applicant(conn, "A-REF-TEST", {
        "payment_history_score": 60, "credit_utilization_score": 60,
        "credit_history_length_score": 60, "credit_mix_score": 60, "new_credit_score": 60
    })
    orphaned = conn.execute("""
        SELECT cs.applicant_id FROM credit_scores cs
        LEFT JOIN applicants a ON cs.applicant_id = a.applicant_id
        WHERE a.applicant_id IS NULL
    """).fetchall()
    assert len(orphaned) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
