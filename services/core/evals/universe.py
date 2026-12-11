"""Load the universe of eval questions and build the case grid.

Rules (see universe.toml): dimensions marked `core` are crossed in full; all other dimensions
are covered pairwise, meaning every pair of values from any two dimensions that can occur
together appears in at least one case. Dimensions with `applies_to` only exist for those
values of the family's selector dimension.
"""

import itertools
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

UNIVERSE_PATH = Path(__file__).parent / "universe.toml"
NA = "n/a"

Pair = tuple[str, str, str, str]  # (dim_a, value_a, dim_b, value_b), dim_a before dim_b


@dataclass(frozen=True)
class Dim:
    name: str
    core: bool
    values: tuple[str, ...]
    text: dict[str, str]
    applies_to: tuple[str, ...] | None
    pair_with: tuple[str, ...] | None = None
    solo: frozenset[str] = frozenset()
    neutral: str | None = None


@dataclass
class Family:
    key: str
    title: str
    golden: str
    selector: str | None
    dims: list[Dim] = field(default_factory=list)

    def dim(self, name: str) -> Dim:
        return next(d for d in self.dims if d.name == name)


def load(path: Path = UNIVERSE_PATH) -> dict[str, Family]:
    raw: dict[str, Any] = tomllib.loads(path.read_text())
    fams: dict[str, Family] = {}
    for key, body in raw.items():
        fam = Family(key, body["title"], body["golden"], body.get("selector"))
        for name, d in body.items():
            if not isinstance(d, dict):
                continue
            ids = tuple(v["id"] for v in d["values"])
            if len(set(ids)) != len(ids):
                raise ValueError(f"{key}.{name}: duplicate value ids")
            fam.dims.append(
                Dim(
                    name,
                    bool(d["core"]),
                    ids,
                    {v["id"]: v["text"] for v in d["values"]},
                    tuple(d["applies_to"]) if "applies_to" in d else None,
                    tuple(d["pair_with"]) if "pair_with" in d else None,
                    frozenset(v["id"] for v in d["values"] if v.get("solo")),
                    d.get("neutral"),
                )
            )
        if fam.selector and not any(d.name == fam.selector and d.core for d in fam.dims):
            raise ValueError(f"{key}: selector must be a core dimension")
        fams[key] = fam
    return fams


Case = dict[str, str]  # dimension -> value id, or NA when the dimension does not apply


def _applies(fam: Family, d: Dim, case: Case) -> bool:
    if d.applies_to is None or fam.selector is None:
        return True
    sel = case.get(fam.selector)
    return sel is None or sel in d.applies_to


def _pair(fam: Family, a: tuple[str, str], b: tuple[str, str]) -> Pair:
    order = [d.name for d in fam.dims]
    (da, va), (db, vb) = sorted([a, b], key=lambda x: order.index(x[0]))
    return (da, va, db, vb)


def _coverable(fam: Family, a: tuple[str, str], b: tuple[str, str]) -> bool:
    """Can these two (dimension, value) facts ever be in the same case?"""
    if fam.selector is None:
        return True
    sels: set[str] | None = None
    for dim_name, val in (a, b):
        d = fam.dim(dim_name)
        if dim_name == fam.selector:
            allowed = {val}
        elif d.applies_to is not None:
            allowed = set(d.applies_to)
        else:
            continue
        sels = allowed if sels is None else sels & allowed
    return sels is None or bool(sels)


def _required(fam: Family, a: tuple[str, str], b: tuple[str, str]) -> bool:
    """Is this value pair one the grid must cover? Solo values only pair with the selector."""
    da, db = fam.dim(a[0]), fam.dim(b[0])
    if not _wanted(da, db):
        return False
    a_solo, b_solo = a[1] in da.solo, b[1] in db.solo
    if a_solo or b_solo:
        other = db.name if a_solo else da.name
        return other == fam.selector
    return True


def _wanted(d1: Dim, d2: Dim) -> bool:
    return (d1.pair_with is None or d2.name in d1.pair_with) and (
        d2.pair_with is None or d1.name in d2.pair_with
    )


def all_pairs(fam: Family) -> set[Pair]:
    out: set[Pair] = set()
    for d1, d2 in itertools.combinations(fam.dims, 2):
        for v1, v2 in itertools.product(d1.values, d2.values):
            if _required(fam, (d1.name, v1), (d2.name, v2)) and _coverable(
                fam, (d1.name, v1), (d2.name, v2)
            ):
                out.add(_pair(fam, (d1.name, v1), (d2.name, v2)))
    return out


def case_pairs(fam: Family, case: Case) -> set[Pair]:
    facts = [(k, v) for k, v in case.items() if v != NA]
    return {_pair(fam, a, b) for a, b in itertools.combinations(facts, 2) if _required(fam, a, b)}


def _gain(fam: Family, case: Case, dim: str, value: str, uncovered: set[Pair]) -> int:
    return sum(
        1
        for k, v in case.items()
        if v != NA and k != dim and _pair(fam, (dim, value), (k, v)) in uncovered
    )


def _pick(fam: Family, d: Dim, case: Case, uncovered: set[Pair], salt: int) -> str:
    n = len(d.values)
    ok = [i for i in range(n) if d.values[i] not in d.solo]
    best = max(
        ok,
        key=lambda i: (_gain(fam, case, d.name, d.values[i], uncovered), -((i - salt) % n)),
    )
    return d.values[best]


def _fill(fam: Family, case: Case, uncovered: set[Pair], salt: int) -> None:
    """Choose a value for every still-open dimension, preferring uncovered pairs."""
    for d in fam.dims:
        if d.name in case:
            continue
        if not _applies(fam, d, case):
            case[d.name] = NA
            continue
        case[d.name] = _pick(fam, d, case, uncovered, salt)


def generate(fam: Family) -> list[Case]:
    """Full cross of core dimensions, then the fewest extra cases to cover every pair."""
    uncovered = all_pairs(fam)
    cases: list[Case] = []
    core = [d for d in fam.dims if d.core]
    for n, combo in enumerate(itertools.product(*[d.values for d in core])):
        case: Case = {d.name: v for d, v in zip(core, combo, strict=True)}
        _fill(fam, case, uncovered, n)
        uncovered -= case_pairs(fam, case)
        cases.append(case)
    salt = len(cases)
    while uncovered:
        da, va, db, vb = sorted(uncovered)[0]
        case = {da: va, db: vb}
        if fam.selector and fam.selector not in case:
            sel_name = fam.selector
            sel = fam.dim(sel_name)
            ok = [
                v
                for v in sel.values
                if all((d := fam.dim(x)).applies_to is None or v in d.applies_to for x in (da, db))
            ]
            case[fam.selector] = max(
                ok, key=lambda v: (_gain(fam, case, sel_name, v, uncovered), -salt % 7)
            )
        has_solo = any(v in fam.dim(k).solo for k, v in case.items())
        for d in fam.dims:
            if d.name in case:
                continue
            if not _applies(fam, d, case):
                case[d.name] = NA
            elif has_solo and d.neutral:
                case[d.name] = d.neutral
            else:
                case[d.name] = _pick(fam, d, case, uncovered, salt)
        uncovered -= case_pairs(fam, case)
        cases.append(case)
        salt += 1
    return cases


def case_ids(fam: Family, cases: list[Case]) -> list[str]:
    return [f"{fam.key}-{i + 1:03d}" for i in range(len(cases))]
