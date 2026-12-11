"""Automatic comparison of a system answer with its golden answer.

Only a hint for the human rater: it says where to look, it does not decide the rating.
Tolerances: money 0.01; shares and ratios 0.005 (the API rounds them to two decimals).
"""

import csv
import io
from typing import Any

MONEY = 0.011
RATIO = 0.0051


def _close(a: Any, b: Any, tol: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def _fields(
    tag: str, exp: dict[str, Any], got: dict[str, Any], money: list[str], ratio: list[str],
    exact: list[str],
) -> list[str]:  # fmt: skip
    out = []
    for k in money + ratio:
        if k in exp and not _close(exp[k], got.get(k), MONEY if k in money else RATIO):
            out.append(f"{tag}: {k} expected {exp[k]}, got {got.get(k)}")
    for k in exact:
        if k in exp and exp[k] != got.get(k):
            out.append(f"{tag}: {k} expected {exp[k]!r}, got {got.get(k)!r}")
    return out


def _keyed(
    rows: list[dict[str, Any]], key: tuple[str, ...]
) -> dict[tuple[Any, ...], dict[str, Any]]:
    return {tuple(r.get(k) for k in key): r for r in rows}


def _rows_by_key(
    tag: str, exp: list[dict[str, Any]], got: list[dict[str, Any]], key: tuple[str, ...],
    money: list[str], ratio: list[str], exact: list[str],
) -> list[str]:  # fmt: skip
    e, g = _keyed(exp, key), _keyed(got, key)
    out = [f"{tag}: missing {k}" for k in e if k not in g]
    out += [f"{tag}: unexpected {k}" for k in g if k not in e]
    for k in e:
        if k in g:
            out += _fields(f"{tag} {k}", e[k], g[k], money, ratio, exact)
    return out


def compare(question: str, golden: dict[str, Any], actual: dict[str, Any]) -> list[str]:
    if actual.get("status") != 200:
        return [f"HTTP {actual.get('status')}: {str(actual.get('body'))[:200]}"]
    body = actual["body"]
    if question == "summary":
        return _fields(
            "summary", golden, body, ["total", "unclassified"], [],
            ["lines", "suppliers", "categories", "first_date", "last_date"],
        )  # fmt: skip
    if question == "tree":
        return _rows_by_key(
            "tree", golden["rows"], body, ("level", "code"), ["amount"], ["share"],
            ["lines", "suppliers", "name", "parent_code"],
        )  # fmt: skip
    if question == "top":
        return _top(golden, body)
    if question == "count":
        return _rows_by_key(
            "count", golden["rows"], body, ("code",), ["amount"], ["top_supplier_share"],
            ["suppliers", "name"],
        )  # fmt: skip
    if question == "trend":
        return _rows_by_key(
            "trend", golden["rows"], body, ("month", "supplier_name"), ["unit_price", "quantity"],
            [], ["lines"],
        )  # fmt: skip
    if question == "tail":
        out = _fields(
            "tail", golden, body, ["tail_amount"], ["tail_share"], ["suppliers", "tail_suppliers"]
        )
        out += _rows_by_key(
            "tail", golden["rows"], body["rows"], ("supplier_name",), ["amount"], ["cum_share"],
            ["is_tail", "lines"],
        )  # fmt: skip
        return out
    if question == "drill":
        return _drill(golden, body)
    return _export(golden, body)


def _top(golden: dict[str, Any], body: list[dict[str, Any]]) -> list[str]:
    exp, full = golden["rows"], golden["full"]
    out = []
    if len(body) != len(exp):
        out.append(f"top: expected {len(exp)} suppliers, got {len(body)}")
    by_amount: dict[float, set[str]] = {}
    for r in full:
        by_amount.setdefault(round(r["amount"], 2), set()).add(r["supplier_name"])
    for i, (e, g) in enumerate(zip(exp, body, strict=False)):
        if not _close(e["amount"], g.get("amount"), MONEY):
            out.append(f"top rank {i + 1}: amount expected {e['amount']}, got {g.get('amount')}")
        elif g.get("supplier_name") not in by_amount.get(round(e["amount"], 2), set()):
            out.append(f"top rank {i + 1}: supplier {g.get('supplier_name')!r} is not a tie for it")
        else:
            exp_row = next(r for r in full if r["supplier_name"] == g["supplier_name"])
            out += _fields(
                f"top {g['supplier_name']}", exp_row, g, ["amount"], ["share"],
                ["lines", "categories"],
            )  # fmt: skip
    return out


def _drill(golden: dict[str, Any], body: dict[str, Any]) -> list[str]:
    d, src = body["lines"], body.get("source")
    out = _fields("drill", golden, d, ["total_amount"], [], ["total_lines"])
    got = [f"{r['filename']}|{r['row_ref']}" for r in d["rows"]]
    exp = golden["lines"][: len(got)] if golden["total_lines"] > 500 else golden["lines"]
    if sorted(got) != sorted(exp):
        out.append(f"drill: line set differs ({len(set(got) ^ set(exp))} lines)")
    elif got != exp:
        out.append("drill: same lines, different order")
    first = golden.get("first_source")
    if first:
        if not src or src.get("status") != 200:
            out.append("drill: source of the first line could not be opened")
        else:
            s = src["body"]
            out += _fields(
                "source", {"filename": first["filename"], "row_ref": first["row_ref"]}, s, [], [],
                ["filename", "row_ref"],
            )  # fmt: skip
            row = s.get("source_row") or {}
            if row.get("Supplier") != first["supplier"] or row.get("Item") != first["item"]:
                out.append(f"source: original row shows {row!r}, expected {first['supplier']!r}")
    return out


def _num(v: str, ref: Any) -> Any:
    if ref is None:
        return None if v == "" else v
    if isinstance(ref, bool):
        return v.lower() == "true"
    if isinstance(ref, int | float):
        try:
            return float(v)
        except ValueError:
            return v
    return v


def _export(golden: dict[str, Any], text: str) -> list[str]:
    exp_rows, cols = golden["rows"], golden["columns"]
    if not text.strip():
        return ["export: file is empty, not even a header row"]
    rd = csv.DictReader(io.StringIO(text))
    header = rd.fieldnames or []
    out = [f"export: column {c!r} missing" for c in cols if c not in header]
    got = list(rd)
    if len(got) != len(exp_rows):
        out.append(f"export: expected {len(exp_rows)} rows, got {len(got)}")

    def norm(row: dict[str, Any], ref: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(
            (round(float(v), 2) if isinstance(v, int | float) and not isinstance(v, bool) else v)
            for v in (_num("" if row.get(c) is None else str(row[c]), ref.get(c)) for c in cols)
        )

    if exp_rows and len(got) == len(exp_rows):
        e = sorted((norm(r, r) for r in exp_rows), key=repr)
        g = sorted((norm(r, exp_rows[0]) for r in got), key=repr)
        bad = sum(1 for x, y in zip(e, g, strict=True) if x != y)
        if bad:
            out.append(f"export: {bad} rows differ from the golden")
    return out
