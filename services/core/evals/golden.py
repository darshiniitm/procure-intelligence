"""Write the reviewable golden answers for family A.

python -m evals.golden          # check the committed files are current (exit 1 if not)
python -m evals.golden --write  # regenerate evals/golden/A/*.json and A_review.md
"""

import json
import sys
from pathlib import Path
from typing import Any

from evals.resolve import resolve, to_json
from evals.universe import case_ids, generate, load

OUT = Path(__file__).parent / "golden"


def build_all() -> dict[str, dict[str, Any]]:
    fam = load()["A"]
    cases = generate(fam)
    out: dict[str, dict[str, Any]] = {}
    for cid, c in zip(case_ids(fam, cases), cases, strict=True):
        r = resolve(c["data_shape"], c)
        out[cid] = {"id": cid, "coordinates": c, **r}
    return out


def headline(item: dict[str, Any]) -> str:
    g, q = item["golden"], item["request"]["question"]
    if q == "summary":
        return f"total {g['total']}, {g['lines']} lines"
    if q == "drill":
        return f"{g['total_lines']} lines, total {g['total_amount']}"
    if q == "tail":
        return f"{g['tail_suppliers']}/{g['suppliers']} tail suppliers, {g['tail_amount']}"
    if q == "export":
        return f"{g['view']} CSV, {len(g['rows'])} rows"
    return f"{len(g['rows'])} rows" + (f", first {g['rows'][0]}" if g["rows"] else "")


def review_md(items: dict[str, dict[str, Any]]) -> str:
    out = ["# Family A golden answers (generated; read these before rating)\n"]
    out.append("| case | question | dataset | filters | args | golden headline |")
    out.append("|---|---|---|---|---|---|")
    for cid, it in items.items():
        r = it["request"]
        extra = {
            **r["args"],
            **r["target"],
            **({"view": r["export_view"]} if r["export_view"] else {}),
        }
        flt = json.dumps(r["filters"], ensure_ascii=False)
        out.append(
            f"| {cid} | {r['question']} | {r['shape']} | {flt} "
            f"| {json.dumps(extra, ensure_ascii=False)} | {headline(it)} |"
        )
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    items = build_all()
    if "--write" in argv:
        (OUT / "A").mkdir(parents=True, exist_ok=True)
        for cid, it in items.items():
            (OUT / "A" / f"{cid}.json").write_text(to_json(it) + "\n")
        (OUT / "A_review.md").write_text(review_md(items))
        print(f"wrote {len(items)} golden files")
        return 0
    stale = [
        cid for cid, it in items.items()
        if not (OUT / "A" / f"{cid}.json").exists()
        or (OUT / "A" / f"{cid}.json").read_text() != to_json(it) + "\n"
    ]  # fmt: skip
    print(f"{len(items)} golden answers, {len(stale)} out of date")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
