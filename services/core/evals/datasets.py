"""Planted spend datasets for family A, one per data shape.

Everything is generated from a fixed seed, so the same lines (and therefore the same true
answers) come out on every machine. Amounts are exact decimals. The oracle reads these lines
directly; it never looks at what the system stored.
"""

import random
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from core.classify.taxonomy import load_default

RATES = {
    "USD": Decimal("1"),
    "EUR": Decimal("1.08"),
    "GBP": Decimal("1.27"),
    "INR": Decimal("0.012"),
}
ODD_UNIT = 'Lab "North"; 5% é'
UNITS = ["Plant 1", "Plant 2", "HQ", ODD_UNIT]
LEAVES = [n.code for n in load_default() if n.level == 3][::4][:14]
CENTS = Decimal("0.01")


def q2(x: Decimal) -> Decimal:
    return x.quantize(CENTS, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Line:
    file: str
    row: int
    supplier: str
    cat: str | None
    bu: str | None
    day: date | None
    item: str
    qty: Decimal | None
    unit_price: Decimal | None
    currency: str
    amount: Decimal
    amount_base: Decimal

    @property
    def row_ref(self) -> str:
        return f"row {self.row}"


ITEMS = [  # (item, leaf category index, base unit price)
    ("hex bolt m8", 0, "0.40"),
    ("pallet wrap 500mm", 1, "12.50"),
    ("safety gloves l", 2, "3.20"),
    ("corrugated box 40x30", 3, "0.95"),
    ("hydraulic oil 20l", 4, "58.00"),
    ("cable tie 300mm", 5, "0.06"),
    ("forklift service", 6, "240.00"),
    ("printer paper a4", 7, "4.10"),
]


def _months(first: tuple[int, int], n: int) -> list[date]:
    y, m = first
    out = []
    for _ in range(n):
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _make(
    rng: random.Random,
    n: int,
    suppliers: list[str],
    months: list[date],
    *,
    classified: bool = True,
    currencies: tuple[str, ...] = ("USD",),
    weights: list[float] | None = None,
    trend: Decimal = Decimal("0"),
) -> list[Line]:
    out: list[Line] = []
    for i in range(n):
        # every 20th line of a classified dataset stays unclassified
        item, ci, price = ITEMS[rng.randrange(len(ITEMS))]
        sup = rng.choices(suppliers, weights)[0] if weights else suppliers[i % len(suppliers)]
        mo = months[rng.randrange(len(months))]
        day = mo.replace(day=rng.randint(1, 28))
        steps = months.index(mo)
        qty = Decimal(rng.randint(1, 200))
        price_d = Decimal(price) * (1 + trend * steps) * Decimal(1 + (_h(sup) % 7) / 100)
        up = q2(price_d) if price_d >= 1 else price_d.quantize(Decimal("0.0001"))
        cur = currencies[rng.randrange(len(currencies))]
        amount = q2(qty * up)
        bu = UNITS[rng.randrange(len(UNITS))] if i % 9 else None
        out.append(
            Line(
                "a.csv" if i % 2 == 0 else "b.csv", i // 2 + 2, sup,
                LEAVES[ci] if classified and i % 20 != 19 else None,
                bu, day, item, qty, up, cur, amount, q2(amount * RATES[cur]),
            )
        )  # fmt: skip
    return out


def _h(s: str) -> int:
    """A stable hash (str hash() is salted per process) so prices are reproducible."""
    return sum(ord(c) * (i + 1) for i, c in enumerate(s))


SUPPLIERS = [
    "Acme Fasteners", "Borealis Packaging", "Café Müller GmbH", "Delta Tools",
    "Evergreen Oils", "Falcon Logistics", "Granite Office", "=SUM(A1) Traders",
    "Helix Plastics", "O'Neil & Sons, Inc.", "Juniper Safety", "Kestrel Cables",
]  # fmt: skip


def build(shape: str) -> list[Line]:
    rng = random.Random(f"eval-A-{shape}")
    y25 = _months((2025, 1), 12)
    if shape == "one_supplier":
        return _make(rng, 40, ["Solo Supply Co"], y25)
    if shape == "many":
        return _make(rng, 120, SUPPLIERS, y25)
    if shape == "ties":
        out = []
        for k, s in enumerate(["Tie A", "Tie B", "Tie C", "Tie D"]):  # identical spend
            for j in range(3):
                out.append(_line(s, k * 3 + j, "100.00", "10", y25[j], j))
        for k, s in enumerate(["Small X", "Small Y"]):
            out.append(_line(s, 20 + k, "50.00", "5", y25[k], k))
        return out
    if shape == "dominant":
        big = _make(rng, 40, ["Giant Corp"], y25)
        rest = _make(rng, 20, SUPPLIERS[:7], y25)
        scale = (
            sum(x.amount_base for x in big) * Decimal("0.15") / sum(x.amount_base for x in rest)
        )  # others are ~15% in total
        rest = [_scaled(x, scale) for x in rest]
        return _renumber(big + rest)
    if shape == "long_tail":
        big = _make(rng, 45, ["Alpha Mega", "Beta Mega", "Gamma Mega"], y25)
        tiny = [_line(f"Tiny {i:02d}", 200 + i, "12.00", "1", y25[i % 12], i) for i in range(30)]
        return _renumber(big + tiny)
    if shape == "unclassified":
        return _make(rng, 60, SUPPLIERS[:6], y25, classified=False)
    if shape == "multi_currency":
        return _make(rng, 80, SUPPLIERS[:6], y25, currencies=("USD", "EUR", "GBP", "INR"))
    if shape == "credit_notes":
        base = _make(rng, 80, SUPPLIERS[:6], y25)
        return [_credit(x) if i % 8 == 7 else x for i, x in enumerate(base)]
    if shape == "zero_qty":
        base = _make(rng, 60, SUPPLIERS[:5], y25)
        out = []
        for i, x in enumerate(base):
            if i % 4 == 0:
                x = _with(x, qty=Decimal("0"), unit_price=Decimal("0"))
            elif i % 4 == 1:
                x = _with(x, qty=None, unit_price=None)
            out.append(x)
        return out
    if shape == "no_dates":
        base = _make(rng, 60, SUPPLIERS[:6], y25)
        return [_with(x, day=None) if i % 2 else x for i, x in enumerate(base)]
    if shape == "one_month":
        return _make(rng, 50, SUPPLIERS[:6], [date(2025, 5, 1)])
    if shape == "two_years":
        return _make(rng, 200, SUPPLIERS[:6], _months((2024, 1), 24), trend=Decimal("0.01"))
    if shape == "empty":
        return []
    raise KeyError(shape)


def _line(supplier: str, row: int, unit: str, qty: str, mo: date, i: int) -> Line:
    item, ci, _ = ITEMS[i % len(ITEMS)]
    up, q = Decimal(unit), Decimal(qty)
    amt = q2(up * q)
    return Line(
        "a.csv" if row % 2 == 0 else "b.csv", row + 2, supplier, LEAVES[ci], UNITS[i % 3],
        mo.replace(day=10 + i % 5), item, q, up, "USD", amt, amt,
    )  # fmt: skip


def _with(x: Line, **kw: object) -> Line:
    return Line(**{**x.__dict__, **kw})


def _scaled(x: Line, f: Decimal) -> Line:
    amt = q2(x.amount * f)
    return _with(x, amount=amt, amount_base=q2(amt * RATES[x.currency]))


def _credit(x: Line) -> Line:
    return _with(
        x,
        qty=-(x.qty or Decimal(1)),
        amount=-x.amount,
        amount_base=-x.amount_base,
    )


def _renumber(lines: list[Line]) -> list[Line]:
    return [
        _with(x, file="a.csv" if i % 2 == 0 else "b.csv", row=i // 2 + 2)
        for i, x in enumerate(lines)
    ]


SHAPES = [
    "one_supplier", "many", "ties", "dominant", "long_tail", "unclassified", "multi_currency",
    "credit_notes", "zero_qty", "no_dates", "one_month", "two_years", "empty",
]  # fmt: skip
