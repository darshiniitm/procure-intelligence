import itertools
import json
from pathlib import Path

import pytest

from evals.coverage import check
from evals.universe import NA, Family, generate, load

FAMS = load()
CASES_DIR = Path(__file__).parent.parent / "evals" / "cases"


@pytest.mark.parametrize("key", list(FAMS))
def test_grid_is_complete_and_exclusive(key: str) -> None:
    fam = FAMS[key]
    c = check(fam, generate(fam))
    assert c["core_missing"] == 0, "a full-cross cell has no case"
    assert c["pairs_missing"] == 0, "a required value pair is never exercised"
    assert c["duplicates"] == 0, "two cases share the same coordinates"
    assert c["unused_values"] == [], "a value is never used"


@pytest.mark.parametrize("key", list(FAMS))
def test_cases_respect_applicability(key: str) -> None:
    fam = FAMS[key]
    for case in generate(fam):
        for d in fam.dims:
            v = case[d.name]
            if fam.selector and d.applies_to is not None:
                assert (v != NA) == (case[fam.selector] in d.applies_to)
            else:
                assert v in d.values


def test_generation_is_deterministic() -> None:
    assert generate(FAMS["A"]) == generate(FAMS["A"])


def test_core_dimensions_are_crossed_in_full() -> None:
    fam: Family = FAMS["A"]
    seen = {(c["question"], c["data_shape"]) for c in generate(fam)}
    q, s = fam.dim("question").values, fam.dim("data_shape").values
    assert seen == set(itertools.product(q, s))


def test_committed_case_files_are_up_to_date() -> None:
    """Fail when universe.toml changed but `python -m evals.coverage --write` was not rerun."""
    for key, fam in FAMS.items():
        committed = json.loads((CASES_DIR / f"{key}.json").read_text())
        assert [r["coordinates"] for r in committed] == generate(fam)
