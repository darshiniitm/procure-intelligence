import json
from decimal import Decimal
from pathlib import Path

import pytest

from core.ingest.sniff import detect_kind
from core.ingest.tabular import (
    missing_required,
    parse_date,
    parse_number,
    parse_rows,
    read_rows,
    rule_mapping,
    validate_mapping,
)

SAMPLES = Path(__file__).parents[3] / "data" / "samples"
EXPECTED = {
    k: v
    for k, v in json.loads((SAMPLES / "expected.json").read_text()).items()
    if not k.endswith(".pdf")
}


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        ("1,234.50", "1234.50"), ("₹1,234.50", "1234.50"), ("1.234,50", "1234.50"),
        ("(500.00)", "-500.00"), ("12,5", "12.5"), ("1,234", "1234"), (7, "7"), ("n/a", None),
        ("", None), (None, None),
    ],
)  # fmt: skip
def test_parse_number(raw, want) -> None:  # type: ignore[no-untyped-def]
    got = parse_number(raw)
    assert (got is None) if want is None else got == Decimal(want)


def test_parse_date_dayfirst() -> None:
    assert str(parse_date("03/04/2026", True)) == "2026-04-03"
    assert str(parse_date("03/04/2026", False)) == "2026-03-04"
    assert parse_date("garbage", True) is None


@pytest.mark.parametrize("name", list(EXPECTED))
def test_samples_reconcile(name: str) -> None:
    exp = EXPECTED[name]
    kind = "xlsx" if name.endswith("xlsx") else "csv"
    with open(SAMPLES / name, "rb") as f:
        assert detect_kind(f, name) == kind
        rows = read_rows(f, kind)  # type: ignore[arg-type]
    m = rule_mapping(rows)
    assert missing_required(m) == [] and validate_mapping(m, rows[m.header_row]) == []
    res = parse_rows(rows, m, "USD")
    assert len(res.lines) == exp["rows"]
    assert {ln.currency for ln in res.lines} == {exp["currency"]}
    assert abs(sum(ln.amount for ln in res.lines) - Decimal(exp["total"])) <= Decimal("0.01")
    # every row is accounted for: imported + skipped == non-blank data rows
    assert res.rows_seen == len(res.lines) + len(res.skipped)
    assert all(ln.row_ref.startswith("row ") for ln in res.lines)
    if kind == "xlsx":
        assert [why for _, why, _ in res.skipped] == ["total_row"]


def test_sniff_rejects_mismatch(tmp_path) -> None:  # type: ignore[no-untyped-def]
    p = tmp_path / "x.csv"
    p.write_bytes(b"%PDF-1.4 fake")
    with open(p, "rb") as f:
        assert detect_kind(f, "x.csv") is None
    p.write_bytes(b"PK\x03\x04junk")
    with open(p, "rb") as f:
        assert detect_kind(f, "x.xlsx") is None
