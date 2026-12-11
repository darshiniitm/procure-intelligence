"""The family A runner against the real API and a real database."""

import json
from dataclasses import replace
from typing import Any

import pytest
from sqlalchemy import text

from core.cube.queries import Filters
from core.db.tenant import tenant_conn
from evals import golden, run
from tests.test_suppliers import new_tenant


@pytest.fixture
def rater(env: Any, app_url: str) -> str:
    return new_tenant(app_url)["tenant_id"]


def results(tenant: str, run_id: str) -> list[Any]:
    with tenant_conn(tenant) as c:
        return list(
            c.execute(
                text(
                    "SELECT case_id, auto_pass, auto_diff, error FROM eval_result "
                    "WHERE run_id = :r ORDER BY case_id"
                ),
                {"r": run_id},
            )
        )


def test_golden_files_are_current() -> None:
    assert golden.main([]) == 0, "run `python -m evals.golden --write`"


KNOWN_DEFECT = "export: file is empty, not even a header row"


def test_correct_system_matches_golden_except_known_defects(rater: str) -> None:
    """Every other difference is either a system defect or an oracle mistake: read each one."""
    rows = results(rater, run.run(rater, "test", []))
    assert len(rows) == 152 and not [r for r in rows if r.error]
    bad = {r.case_id: r.auto_diff for r in rows if not r.auto_pass}
    unexpected = {k: v for k, v in bad.items() if v != [KNOWN_DEFECT]}
    assert not unexpected, json.dumps(unexpected, indent=1)[:4000]
    assert len(bad) == 9  # empty CSV exports have no header row (logged for review before M7)


def test_the_suite_can_fail(rater: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A deliberately broken system (date filters ignored) must be caught."""
    orig = Filters.where
    monkeypatch.setattr(
        Filters, "where", lambda self: orig(replace(self, date_from=None, date_to=None))
    )
    rows = results(rater, run.run(rater, "broken", []))
    failing = [r for r in rows if not r.auto_pass]
    assert len(failing) > 40


def test_rating_api_report_and_permissions(env: Any, app_url: str) -> None:
    from fastapi.testclient import TestClient

    from api.main import app
    from tests.helpers import hdr

    who = new_tenant(app_url)
    run_id = run.run(who["tenant_id"], "api", ["A-001", "A-002", "A-094"])
    c, h = TestClient(app), hdr(who)
    listed = c.get("/eval/runs", headers=h).json()
    assert listed[0]["id"] == run_id and listed[0]["cases"] == 3 and listed[0]["rated"] == 0
    rs = c.get(f"/eval/runs/{run_id}/results", headers=h).json()
    assert [r["case_id"] for r in rs] == ["A-001", "A-002", "A-094"]
    one = c.get(f"/eval/results/{rs[2]['id']}", headers=h).json()
    assert one["golden"] and one["actual"] and one["auto_diff"] and one["score"] is None

    put = lambda rid, **b: c.put(f"/eval/results/{rid}/rating", json=b, headers=h)  # noqa: E731
    assert put(rs[0]["id"], score=9, verdict="pass").status_code == 422
    assert put(rs[0]["id"], score=3, verdict="partial", tags=["nope"]).status_code == 422
    assert put(rs[0]["id"], score=5, verdict="pass", tags=["wrong_number"]).status_code == 422
    assert put(rs[0]["id"], score=5, verdict="pass").status_code == 200
    assert put(rs[2]["id"], score=2, verdict="fail", tags=["unclear_output"], note="no header")
    assert put(rs[0]["id"], score=4, verdict="pass").status_code == 200  # re-rating replaces
    assert [
        r["case_id"] for r in c.get(f"/eval/runs/{run_id}/results?unrated=true", headers=h).json()
    ] == ["A-002"]

    rep = c.get(f"/eval/runs/{run_id}/report", headers=h).json()
    assert rep["overall"]["rated"] == 2 and rep["overall"]["mean_score"] == 3.0
    assert rep["tags"] == {"unclear_output": 1}
    assert any(x["dimension"] == "question" and x["value"] == "export" for x in rep["cells"])
    lines = c.get(f"/eval/runs/{run_id}/export", headers=h).text.strip().splitlines()
    assert len(lines) == 3 and json.loads(lines[0])["score"] == 4

    other = new_tenant(app_url)  # another tenant sees none of it
    assert c.get("/eval/runs", headers=hdr(other)).json() == []
    assert c.get(f"/eval/results/{rs[0]['id']}", headers=hdr(other)).status_code == 404
    viewer = c.get("/eval/runs", headers=hdr(env["viewer"]))
    assert viewer.status_code == 403
