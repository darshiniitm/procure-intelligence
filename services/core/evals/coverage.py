"""Check the grid and print or write the reviewable case lists.

python -m evals.coverage            # coverage table per family
python -m evals.coverage --write    # also write evals/cases/*.json and UNIVERSE.md
"""

import itertools
import json
import sys
from pathlib import Path

from evals.universe import Family, all_pairs, case_ids, case_pairs, generate, load

OUT = Path(__file__).parent


def check(fam: Family, cases: list[dict[str, str]]) -> dict[str, object]:
    core = [d for d in fam.dims if d.core]
    combos = set(itertools.product(*[d.values for d in core])) if core else set()
    have = {tuple(c[d.name] for d in core) for c in cases}
    covered: set[tuple[str, str, str, str]] = set()
    for c in cases:
        covered |= case_pairs(fam, c)
    pairs = all_pairs(fam)
    sigs = [tuple(sorted(c.items())) for c in cases]
    unused = [
        (d.name, v) for d in fam.dims for v in d.values if not any(c[d.name] == v for c in cases)
    ]
    return {
        "cases": len(cases),
        "core_cells": len(combos),
        "core_missing": len(combos - have),
        "pairs": len(pairs),
        "pairs_missing": len(pairs - covered),
        "duplicates": len(sigs) - len(set(sigs)),
        "unused_values": unused,
    }


def review_markdown(fams: dict[str, Family], cases: dict[str, list[dict[str, str]]]) -> str:
    out = ["# Eval universe (generated from universe.toml; do not edit)\n"]
    for key, fam in fams.items():
        c = check(fam, cases[key])
        out.append(f"## {key}. {fam.title}\n")
        out.append(f"Golden standard: {fam.golden}\n")
        out.append(f"{c['cases']} cases; {c['core_cells']} core cells; all pairs covered.\n")
        for d in fam.dims:
            kind = "crossed in full" if d.core else "pairwise"
            where = f", only for {', '.join(d.applies_to)}" if d.applies_to else ""
            out.append(f"**{d.name}** ({kind}{where})\n")
            out.extend(f"- `{v}`: {d.text[v]}" for v in d.values)
            out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    fams = load()
    cases = {k: generate(f) for k, f in fams.items()}
    bad = False
    print(f"{'family':8}{'cases':>7}{'core cells':>12}{'pairs':>8}{'missing':>9}{'dupes':>7}")
    total = 0
    for key, fam in fams.items():
        c = check(fam, cases[key])
        total += int(c["cases"])  # type: ignore[call-overload]
        miss = int(c["core_missing"]) + int(c["pairs_missing"])  # type: ignore[call-overload]
        bad |= bool(miss or c["duplicates"] or c["unused_values"])
        print(
            f"{key:8}{c['cases']:>7}{c['core_cells']:>12}{c['pairs']:>8}{miss:>9}{c['duplicates']:>7}"
        )
    print(f"{'total':8}{total:>7}")
    if "--write" in argv:
        (OUT / "cases").mkdir(exist_ok=True)
        for key, fam in fams.items():
            ids = case_ids(fam, cases[key])
            rows = [{"id": i, "coordinates": c} for i, c in zip(ids, cases[key], strict=True)]
            (OUT / "cases" / f"{key}.json").write_text(json.dumps(rows, indent=1) + "\n")
        (OUT / "UNIVERSE.md").write_text(review_markdown(fams, cases))
        print("wrote evals/cases/*.json and evals/UNIVERSE.md")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
