"""Turn a grid case into a concrete request on a planted dataset, plus its golden answer."""

import json
from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Any

from evals import oracle
from evals.datasets import LEAVES, UNITS, Line, build
from evals.oracle import UNCLASSIFIED, Q

ANCHOR = date(2025, 6, 15)
ODD_UNIT_REQUEST = UNITS[3]
EXPORT_COLUMNS = {
    "tree": ["code", "name", "level", "parent_code", "amount", "lines", "suppliers", "share"],
    "top": ["supplier_name", "amount", "lines", "categories", "share"],
    "count": ["code", "name", "suppliers", "amount", "top_supplier_share"],
    "tail": ["supplier_name", "amount", "lines", "cum_share", "is_tail"],
    "trend": ["month", "supplier_name", "unit_price", "quantity", "lines"],
    "lines": [
        "spend_date", "supplier_name", "category", "item_description", "amount_base",
        "business_unit", "filename", "row_ref",
    ],
}  # fmt: skip
VIEW_NAME = {
    "tree": "category-tree", "top": "top-suppliers", "count": "supplier-count",
    "tail": "tail-spend", "trend": "price-trend", "lines": "lines",
}  # fmt: skip


def _dates(lines: list[Line]) -> list[date]:
    return sorted({x.day for x in lines if x.day})


def _date_filter(kind: str, lines: list[Line]) -> tuple[date | None, date | None]:
    d = _dates(lines)
    if not d:
        d = [ANCHOR]
    lo, hi, mid = d[0], d[-1], d[len(d) // 2]
    days = Counter(x.day for x in lines if x.day)
    busiest = days.most_common(1)[0][0] if days else mid
    return {
        "none": (None, None),
        "inside": (d[len(d) // 4], d[(3 * len(d)) // 4]),
        "boundaries": (lo, hi),
        "from_only": (mid, None),
        "to_only": (None, mid),
        "reversed": (hi, lo) if hi != lo else (date(hi.year, 12, 31), date(hi.year, 1, 1)),
        "outside": (date(2000, 1, 1), date(2000, 1, 31)),
        "single_day": (busiest, busiest),
    }[kind]


def _top_code(lines: list[Line], level: int) -> str | None:
    c: Counter[str] = Counter()
    for x in lines:
        code = oracle.chain(x.cat)[level - 1]
        if code:
            c[code] += int(x.amount_base * 100)
    return c.most_common(1)[0][0] if c else None


def _items(lines: list[Line]) -> dict[str, dict[str, set[Any]]]:
    out: dict[str, dict[str, set[Any]]] = {}
    for x in lines:
        if x.qty and x.qty > 0 and x.day:
            e = out.setdefault(x.item, {"sup": set(), "mon": set(), "n": set()})
            e["sup"].add(x.supplier)
            e["mon"].add(x.day.strftime("%Y-%m"))
            e["n"].add(x.row_ref + x.file)
    return out


def _pick_item(kind: str, lines: list[Line]) -> str:
    it = _items(lines)
    if kind == "unknown":
        return "no such item"
    if not it:
        return "hex bolt m8"

    def best(pred: Any, key: Any) -> str | None:
        c = [k for k, v in it.items() if pred(v)]
        return max(sorted(c), key=lambda k: key(it[k])) if c else None

    choice = {
        "one_supplier": best(lambda v: len(v["sup"]) == 1, lambda v: len(v["n"])),
        "several_suppliers": best(lambda v: len(v["sup"]) > 1, lambda v: len(v["sup"])),
        "one_month": best(lambda v: len(v["mon"]) == 1, lambda v: len(v["n"])),
        "many_months": best(lambda v: len(v["mon"]) > 1, lambda v: len(v["mon"])),
    }[kind]
    return choice or max(sorted(it), key=lambda k: len(it[k]["n"]))


def resolve(shape: str, coord: dict[str, str]) -> dict[str, Any]:
    """Concrete request and golden answer for one case. Pure and deterministic."""
    lines = build(shape)
    notes: list[str] = []

    d_from, d_to = _date_filter(coord["date_range"], lines)
    dated = Q(d_from, d_to)
    in_range = oracle.select(lines, dated)

    bu_kind = coord["business_unit"]
    bu: str | None = None
    if bu_kind == "with_data":
        c = Counter(x.bu for x in (in_range or lines) if x.bu)
        bu = c.most_common(1)[0][0] if c else UNITS[0]
    elif bu_kind == "without_data":
        used = {oracle.unit_of(x) for x in in_range}
        bu = next((u for u in [*UNITS, "Plant 3"] if u not in used), "Plant 9")
    elif bu_kind == "unassigned":
        bu = oracle.NONE_UNIT
    elif bu_kind == "unknown":
        bu = "Nonexistent Unit"
    elif bu_kind == "odd_chars":
        bu = ODD_UNIT_REQUEST

    scope = oracle.select(lines, Q(d_from, d_to, bu)) or in_range or lines
    cat_kind = coord["category"]
    cat: str | None = {
        "none": None,
        "unclassified": UNCLASSIFIED,
        "unknown": "99.99.99",
        "no_spend": next((c for c in LEAVES if all(x.cat != c for x in lines)), "10.10.10"),
        "l1": _top_code(scope, 1) or oracle.chain(LEAVES[0])[0],
        "l2": _top_code(scope, 2) or oracle.chain(LEAVES[0])[1],
        "l3": _top_code(scope, 3) or LEAVES[0],
    }[cat_kind]

    pick_from = oracle.select(lines, Q(d_from, d_to, bu, cat)) or scope
    question = coord["question"]
    args: dict[str, Any] = {}
    target: dict[str, str] = {}
    export_view = None

    if question == "top":
        args["limit"] = {"one": 1, "default": None, "over": 50}[coord["limit"]]
    if question == "count":
        args["level"] = {"l1": 1, "l2": 2, "l3": 3}[coord["level"]]
    if question == "tail":
        args["threshold"] = {"low": 0.5, "default": 0.8, "high": 0.95}[coord["threshold"]]
    if question == "trend":
        args["item_key"] = _pick_item(coord["item_choice"], pick_from)
    if question == "drill":
        kind = coord["drill_by"]
        if kind == "supplier":
            top = oracle.top(pick_from)
            target["supplier"] = top[0]["supplier_name"] if top else "No Such Supplier"
        elif kind == "category":
            if cat is None:
                cat = _top_code(scope, 3) or LEAVES[0]
                notes.append("drill by category used the busiest leaf category")
        elif kind == "month":
            m = Counter(x.day.strftime("%Y-%m") for x in pick_from if x.day)
            target["month"] = m.most_common(1)[0][0] if m else "2025-06"
        elif kind == "item":
            c2 = Counter(x.item for x in pick_from)
            target["item"] = c2.most_common(1)[0][0] if c2 else "hex bolt m8"
        elif kind == "file":
            target["file"] = "a.csv"
    if question == "export":
        export_view = coord["export_view"]
        if export_view == "trend":
            args["item_key"] = _pick_item("many_months", pick_from)
        if export_view == "count":
            args["level"] = 2

    filters = {
        k: v
        for k, v in {
            "date_from": d_from.isoformat() if d_from else None,
            "date_to": d_to.isoformat() if d_to else None,
            "business_unit": bu,
            "category": cat,
        }.items()
        if v
    }
    request = {
        "shape": shape, "question": question, "filters": filters, "args": args,
        "target": target, "export_view": export_view, "notes": notes,
    }  # fmt: skip

    q = Q(d_from, d_to, bu, cat)
    ls = oracle.select(lines, q)
    return {"request": request, "golden": _golden(question, ls, args, target, export_view)}


def _golden(
    question: str,
    ls: list[Line],
    args: dict[str, Any],
    target: dict[str, str],
    export_view: str | None,
) -> dict[str, Any]:
    if question == "summary":
        return oracle.summary(ls)
    if question == "tree":
        return {"rows": oracle.tree(ls)}
    if question == "top":
        full = oracle.top(ls)
        lim = args["limit"] or 20
        return {"limit": lim, "rows": full[:lim], "full": full}
    if question == "count":
        return {"level": args["level"], "rows": oracle.count(ls, args["level"])}
    if question == "trend":
        return {"item_key": args["item_key"], "rows": oracle.trend(ls, args["item_key"])}
    if question == "tail":
        return oracle.tail(ls, args["threshold"])
    if question == "drill":
        sel = _narrow(ls, target)
        g = oracle.drill(sel)
        first = _first_line(sel)
        g["first_source"] = (
            None
            if first is None
            else {
                "filename": first.file, "row_ref": first.row_ref, "supplier": first.supplier,
                "item": first.item, "amount_base": oracle.money(first.amount_base),
            }
        )  # fmt: skip
        return g
    assert export_view
    return _export_golden(export_view, ls, args)


def _narrow(ls: list[Line], t: dict[str, str]) -> list[Line]:
    return [
        x
        for x in ls
        if ("supplier" not in t or x.supplier == t["supplier"])
        and ("month" not in t or (x.day and x.day.strftime("%Y-%m") == t["month"]))
        and ("item" not in t or x.item == t["item"])
        and ("file" not in t or x.file == t["file"])
    ]


def _first_line(ls: list[Line]) -> Line | None:
    keys = oracle.drill(ls)["lines"]
    by = {oracle.line_key(x): x for x in ls}
    return by[keys[0]] if keys else None


def neutral(v: Any) -> Any:
    """Expected spreadsheet-safe text: a leading = + - @ must not reach the file as is."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v


def _export_golden(view: str, ls: list[Line], args: dict[str, Any]) -> dict[str, Any]:
    if view == "tree":
        rows = oracle.tree(ls)
    elif view == "top":
        rows = oracle.top(ls)
    elif view == "count":
        rows = oracle.count(ls, args.get("level", 3))
    elif view == "tail":
        rows = oracle.tail(ls, 0.8)["rows"]
    elif view == "trend":
        rows = oracle.trend(ls, args["item_key"])
    else:
        rows = [
            {
                "spend_date": x.day.isoformat() if x.day else None, "supplier_name": x.supplier,
                "category": oracle.TAXO[x.cat].name if x.cat else "(unclassified)",
                "item_description": x.item,
                "amount_base": oracle.money(x.amount_base), "business_unit": oracle.unit_of(x),
                "filename": x.file, "row_ref": x.row_ref,
            }
            for x in ls
        ]  # fmt: skip
    cols = EXPORT_COLUMNS[view]
    rows = [{c: neutral(r.get(c)) for c in cols} for r in rows]
    return {"view": view, "columns": cols, "rows": rows, "expect_header_when_empty": True}


def to_json(obj: Any) -> str:
    def conv(o: Any) -> Any:
        if isinstance(o, Decimal):
            return float(o)
        raise TypeError(type(o))

    return json.dumps(obj, indent=1, default=conv, sort_keys=False, ensure_ascii=False)
