from fastapi import FastAPI, Response
from sqlalchemy import text

from api.routers import analytics, classification, eval, files, suppliers, tenant
from core.config import get_settings
from core.db.heartbeat import latest_beat_age_s
from core.db.session import get_engine

app = FastAPI(title="Procure Intelligence API")
app.include_router(tenant.router)
app.include_router(files.router)
app.include_router(suppliers.router)
app.include_router(classification.router)
app.include_router(analytics.router)
app.include_router(eval.router)


@app.get("/health")
def health(response: Response) -> dict[str, object]:
    status: dict[str, object] = {"api": "ok"}
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        status["db"] = "ok"
        age = latest_beat_age_s()
        fresh = age is not None and age <= get_settings().heartbeat_max_age_s
        status["worker"] = "ok" if fresh else "stale"
    except Exception:
        status["db"] = "down"
        status["worker"] = "unknown"
    if status["db"] != "ok":
        response.status_code = 503
    return status
