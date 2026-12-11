# Output-quality evaluation

| File | What it is |
|---|---|
| `universe.toml` | Every question family, parameter and value we test. Edit this, then regenerate. |
| `UNIVERSE.md`, `cases/*.json` | Generated case grid (`python -m evals.coverage --write`). |
| `datasets.py`, `oracle.py`, `resolve.py` | Family A planted data, plain-Python true answers, case to request. |
| `golden/A/*.json`, `golden/A_review.md` | Golden answers to read before rating (`python -m evals.golden --write`). |
| `rubric.md` | What each score means. |
| `run.py`, `diff.py` | Runner (calls the real API) and the automatic hint. |

Run family A and rate it in the app (admin account, page `/eval`):

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec api \
  python -m evals.run --email you@example.com --label baseline
```
