"""The true answers for family A, computed in plain Python from the planted lines.

Deliberately independent of the system under test: no SQL, no DuckDB, nothing imported from
core.cube. Money is exact (Decimal / Fraction); outputs are rounded only at the end.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Any

from core.classify.taxonomy import load_default
from evals.datasets import Line

TAXO = {n.code: n for n in load_default()}
UNCLASSIFIED = "UNCLASSIFIED"
NONE_UNIT = "(none)"


@dataclass(frozen=True)
class Q:
    """The generic filters every question accepts."""

    date_from: date | None = None
    date_to: date | None = None
    business_unit: str | None = None
    category: str | None = None


def chain(cat: str | None) -> tuple[str | None, str | None, str | None]:
    """(level1, level2, level3) codes of a leaf code."""
    if cat is None:
        return (None, None, None)
    n = TAXO[cat]
    p = TAXO[n.parent_code]
    return (p.parent_code, p.code, n.code)


def unit_of(x: Line) -> str:
    return x.bu or NONE_UNIT


def select(lines: list[Line], q: Q) -> list[Line]:
    out = []
    for x in lines:
        if (q.date_from or q.date_to) and x.day is None:
            continue
        if q.date_from and x.day and x.day < q.date_from:
            continue
        if q.date_to and x.day and x.day > q.date_to:
            continue
        if q.business_unit and unit_of(x) != q.business_unit:
            continue
        if q.category == UNCLASSIFIED:
            if x.cat is not None:
                continue
        elif q.category and q.category not in chain(x.cat):
            continue
        out.append(x)
    return out


def money(v: Decimal | Fraction) -> float:
    return round(float(v), 2)


def ratio(a: Decimal | Fraction, b: Decimal | Fraction) -> float | None:
    return round(float(Fraction(a) / Fraction(b)), 6) if b != 0 else None


def total(ls: list[Line]) -> Decimal:
    return sum((x.amount_base for x in ls), Decimal(0))


def summary(ls: list[Line]) -> dict[str, Any]:
    dated = [x.day for x in ls if x.day]
    return {
        "total": money(total(ls)),
        "lines": len(ls),
        "suppliers": len({x.supplier for x in ls}),
        "categories": len({x.cat for x in ls if x.cat}),
        "unclassified": money(total([x for x in ls if x.cat is None])),
        "first_date": min(dated).isoformat() if dated else None,
        "last_date": max(dated).isoformat() if dated else None,
    }


def tree(ls: list[Line]) -> list[dict[str, Any]]:
    tot = total(ls)
    groups: dict[tuple[int, str, str | None], list[Line]] = {}
    for x in ls:
        l1, l2, l3 = chain(x.cat)
        groups.setdefault((1, l1 or UNCLASSIFIED, None), []).append(x)
        if l2:
            groups.setdefault((2, l2, l1), []).append(x)
            groups.setdefault((3, l3 or "", l2), []).append(x)
    rows = []
    for (level, code, parent), g in groups.items():
        name = TAXO[code].name if code in TAXO else "(unclassified)"
        rows.append(
            {
                "code": code, "name": name, "level": level, "parent_code": parent,
                "amount": money(total(g)), "lines": len(g),
                "suppliers": len({x.supplier for x in g}), "share": ratio(total(g), tot),
            }
        )  # fmt: skip
    return sorted(rows, key=lambda r: (r["level"], -r["amount"], r["code"]))


def _by_supplier(ls: list[Line]) -> list[tuple[str, list[Line]]]:
    g: dict[str, list[Line]] = {}
    for x in ls:
        g.setdefault(x.supplier, []).append(x)
    return sorted(g.items(), key=lambda kv: (-total(kv[1]), kv[0]))


def top(ls: list[Line]) -> list[dict[str, Any]]:
    tot = total(ls)
    return [
        {
            "supplier_name": s, "amount": money(total(g)), "lines": len(g),
            "categories": len({x.cat for x in g if x.cat}), "share": ratio(total(g), tot),
        }
        for s, g in _by_supplier(ls)
    ]  # fmt: skip


def count(ls: list[Line], level: int) -> list[dict[str, Any]]:
    groups: dict[str, list[Line]] = {}
    for x in ls:
        code = chain(x.cat)[level - 1] or UNCLASSIFIED
        groups.setdefault(code, []).append(x)
    rows = []
    for code, g in groups.items():
        per: dict[str, Decimal] = {}
        for x in g:
            per[x.supplier] = per.get(x.supplier, Decimal(0)) + x.amount_base
        rows.append(
            {
                "code": code, "name": TAXO[code].name if code in TAXO else "(unclassified)",
                "suppliers": len(per), "amount": money(total(g)),
                "top_supplier_share": ratio(max(per.values()), total(g)),
            }
        )  # fmt: skip
    return sorted(rows, key=lambda r: (-r["suppliers"], -r["amount"], r["code"]))


def trend(ls: list[Line], item: str) -> list[dict[str, Any]]:
    g: dict[tuple[str, str], list[Line]] = {}
    for x in ls:
        if x.item == item and x.qty and x.qty > 0 and x.day:
            g.setdefault((x.day.strftime("%Y-%m"), x.supplier), []).append(x)
    rows = []
    for (month, sup), v in sorted(g.items()):
        qty = sum((x.qty or Decimal(0) for x in v), Decimal(0))
        rows.append(
            {
                "month": month, "supplier_name": sup,
                "unit_price": money(Fraction(total(v)) / Fraction(qty)),
                "quantity": money(qty), "lines": len(v),
            }
        )  # fmt: skip
    return rows


def tail(ls: list[Line], threshold: float) -> dict[str, Any]:
    tot = total(ls)
    rows: list[dict[str, Any]] = []
    run = Fraction(0)
    thr = Fraction(str(threshold))
    for s, g in _by_supplier(ls):
        amt = total(g)
        prev = run / Fraction(tot) if tot != 0 else Fraction(0)
        run += Fraction(amt)
        rows.append(
            {
                "supplier_name": s, "amount": money(amt), "lines": len(g),
                "cum_share": ratio(run, tot), "is_tail": prev >= thr,
            }
        )  # fmt: skip
    t = [r for r in rows if r["is_tail"]]
    t_amt = round(sum(r["amount"] for r in t), 2)
    return {
        "threshold": threshold, "suppliers": len(rows), "tail_suppliers": len(t),
        "tail_amount": t_amt, "tail_share": round(t_amt / money(tot), 4) if tot else 0,
        "rows": rows,
    }  # fmt: skip


def line_key(x: Line) -> str:
    return f"{x.file}|{x.row_ref}"


def drill(ls: list[Line]) -> dict[str, Any]:
    """Lines in the system's display order: newest first, undated last, then file and row text."""
    ordered = sorted(
        ls,
        key=lambda x: (x.day is None, -(x.day.toordinal() if x.day else 0), x.file, x.row_ref),
    )
    return {
        "total_lines": len(ls),
        "total_amount": money(total(ls)),
        "lines": [line_key(x) for x in ordered],
    }
