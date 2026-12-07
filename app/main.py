from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse, JSONResponse
from app import config
from app.collectors.csv_collector import IMPORT_DIR, FILES, PBIX_FILE, QUALITY_FILE
from app.ingest import ingest, IngestError
from app.services.monitor_service import run_checks, get_collector

app = FastAPI(title="BI Guardian", version="0.5.0")

STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.get("/")
def home():
    return RedirectResponse("/dashboard")


@app.get("/status")
def status():
    return {"app": "BI Guardian", "status": "running",
            "data_mode": config.DATA_MODE, "ai_enabled": config.USE_AI}


@app.get("/dashboard")
def dashboard():
    return FileResponse(STATIC_DIR / "dashboard.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/check")
def check():
    """Run all detectors and return health + alerts."""
    return run_checks()


@app.post("/import")
async def import_file(request: Request):
    """Accept any file; work out what it is from its content."""
    body = await request.body()
    name = request.query_params.get("name", "file")[:120]
    try:
        return ingest(body, name)
    except IngestError as e:
        content = {"error": str(e)}
        if e.columns:
            content["columns_found"] = e.columns
        return JSONResponse(content, status_code=e.status)
    except Exception as e:                      # never show a raw server error in the UI
        print(f"[IMPORT ERROR] {name}: {e}")
        return JSONResponse({"error": "Could not read this file."}, status_code=500)


@app.post("/import/clear")
def clear_data():
    """Delete all imported files so the dashboard is blank again."""
    for name in [*FILES.values(), PBIX_FILE, QUALITY_FILE]:
        f = IMPORT_DIR / name
        if f.exists():
            f.unlink()
    return {"cleared": True}


@app.get("/data/refreshes")
def refreshes():
    return get_collector().get_refresh_history()


@app.get("/data/pipelines")
def pipelines():
    return get_collector().get_pipeline_runs()


@app.get("/data/capacity")
def capacity():
    return get_collector().get_capacity_metrics()
