"""Golden regression coverage for the checked-in analytics fixture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.analysis import iter_records, read_records, run_digest
from test_record_schema import _OUTCOME_VOCABULARY

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "analysis"
RECORDS_FIXTURE = FIXTURE_DIR / "records.jsonl"
BASE_FIELDS = {
    "id",
    "timestamp",
    "request_id",
    "method",
    "path",
    "query",
    "request_headers",
    "request_body",
    "attempt",
    "max_attempts",
    "duration",
    "outcome",
}
PASS_RUNG_FIELDS = {"extract", "coast", "empty_stop", "loop_retry", "runaway"}


def test_analytics_fixture_matches_record_schema_and_covers_event_kinds():
    fixture_bytes = RECORDS_FIXTURE.read_bytes()
    assert b'{"id":"torn","timestamp"' in fixture_bytes
    assert b"\x00" * 256 in fixture_bytes

    records = list(iter_records(RECORDS_FIXTURE))
    assert records

    for record in records:
        assert BASE_FIELDS <= record.keys(), sorted(BASE_FIELDS - record.keys())
        assert record["outcome"] in _OUTCOME_VOCABULARY

    abort_records = [record for record in records if "abort_kind" in record]
    pass_records = [record for record in records if PASS_RUNG_FIELDS & record.keys()]
    attempt_records = [
        record
        for record in records
        if "abort_kind" not in record
        and not (PASS_RUNG_FIELDS & record.keys())
        and "rounds" not in record
    ]
    final_records = [record for record in records if "rounds" in record]

    assert abort_records
    assert pass_records
    assert attempt_records
    assert final_records

    assert any(record.get("abort_kind") == "loop" for record in records)
    assert any(
        record.get("outcome") == "loop_aborted" and record.get("loop_retry") for record in records
    )
    assert any(record.get("outcome") == "success" and record.get("extract") for record in records)


def test_analytics_fixture_has_realistic_tool_conversation():
    records = read_records(RECORDS_FIXTURE)
    tool_records = [record for record in records if record["request_id"] == "req-tools"]

    assert len(tool_records) == 2
    for record in tool_records:
        request_body = json.loads(record["request_body"])
        roles = [message["role"] for message in request_body["messages"]]
        assert roles == ["system", "user", "assistant", "tool", "user"]


@pytest.mark.parametrize("digest", ["stuck", "endpoint", "remediation", "narrative"])
def test_analytics_digest_golden(digest):
    records = read_records(RECORDS_FIXTURE)
    expected = json.loads((FIXTURE_DIR / f"{digest}.json").read_text(encoding="utf-8"))

    assert run_digest(digest, records) == expected


def test_truncated_tail_is_tolerated_end_to_end():
    valid_records = read_records(RECORDS_FIXTURE)
    assert valid_records
    assert all(record["id"] != "torn" for record in valid_records)

    for digest in ("stuck", "endpoint", "remediation", "narrative"):
        assert run_digest(digest, valid_records)["digest"] == digest
