import json
from datetime import datetime, timezone
from pathlib import Path

from app import config
from app.collectors.sample_collector import SampleCollector
from app.collectors.csv_collector import CsvCollector
from app.detectors import (refresh_detector, pipeline_detector, capacity_detector,
                           report_detector, quality_detector, suggestions)
from app.ai.explainer import explain

LOG_FILE = Path(__file__).resolve().parents[2] / "logs" / "alerts.jsonl"


def get_collector():
    if config.DATA_MODE == "sample":
        return SampleCollector()
    if config.DATA_MODE == "csv":
        return CsvCollector()
    raise NotImplementedError("Live mode is built in Step 3 and 4")


def run_checks() -> dict:
    c = get_collector()
    refreshes = c.get_refresh_history()
    pipelines = c.get_pipeline_runs()
    capacity = c.get_capacity_metrics()
    reports = c.get_report_findings()
    quality = c.get_quality_findings()
    has_data = bool(refreshes or pipelines or capacity or reports or quality)

    alerts = []
    alerts += refresh_detector.detect(refreshes)
    alerts += pipeline_detector.detect(pipelines)
    alerts += capacity_detector.detect(capacity)
    alerts += report_detector.detect(reports)
    alerts += quality_detector.detect(quality)
    alerts = [explain(a) for a in alerts]
    ideas = suggestions.suggest(reports, quality)

    critical = sum(a.severity == "critical" for a in alerts)
    warning = sum(a.severity == "warning" for a in alerts)
    info = sum(a.severity == "info" for a in alerts)
    health = "red" if critical else ("yellow" if warning else "green")
    # 100 = no problems. Each alert lowers the score a little (never below 0).
    score = round(100 * (0.85 ** critical) * (0.95 ** warning) * (0.99 ** info)) if has_data else None

    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_mode": config.DATA_MODE,
        "has_data": has_data,
        "rows": {"refresh": len(refreshes), "pipeline": len(pipelines), "capacity": len(capacity),
                 "report": len(reports), "quality": len(quality)},
        "health": health,
        "score": score,
        "summary": {"critical": critical, "warning": warning, "info": info, "total": len(alerts)},
        "alerts": [a.to_dict() for a in alerts],
        "suggestions": ideas,
    }
    _log(result)
    return result


def _log(result: dict) -> None:
    """Simple audit log (one JSON line per check)."""
    LOG_FILE.parent.mkdir(exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"checked_at": result["checked_at"],
                            "health": result["health"],
                            "summary": result["summary"]}) + "\n")
