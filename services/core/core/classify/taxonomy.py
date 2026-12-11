"""The default 3-level taxonomy (direct and indirect spend) and its per-tenant copy."""

import csv
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Connection, text

DEFAULT_PATH = Path(__file__).parent / "default_taxonomy.csv"


@dataclass(frozen=True)
class Node:
    code: str
    name: str
    level: int
    parent_code: str


def load_default(path: Path = DEFAULT_PATH) -> list[Node]:
    with open(path, newline="") as f:
        return [
            Node(r["code"], r["name"], int(r["level"]), r["parent_code"]) for r in csv.DictReader(f)
        ]


def ensure_taxonomy(conn: Connection) -> dict[str, str]:
    """Insert any missing default categories for this tenant. Returns code -> category id."""
    ids = {str(r[0]): str(r[1]) for r in conn.execute(text("SELECT code, id FROM category"))}
    for n in sorted(load_default(), key=lambda n: n.level):
        if n.code in ids:
            continue
        ids[n.code] = str(
            conn.execute(
                text(
                    "INSERT INTO category (tenant_id, code, name, level, parent_id) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :c, :n, :l, :p) RETURNING id"
                ),
                {"c": n.code, "n": n.name, "l": n.level, "p": ids.get(n.parent_code)},
            ).scalar_one()
        )
    return ids


def leaf_paths(nodes: list[Node] | None = None) -> dict[str, str]:
    """Leaf code -> 'Level1 > Level2 > Level3' for prompts and screens."""
    nodes = nodes or load_default()
    by = {n.code: n for n in nodes}
    out = {}
    for n in nodes:
        if n.level == 3:
            p2 = by[n.parent_code]
            out[n.code] = f"{by[p2.parent_code].name} > {p2.name} > {n.name}"
    return out
