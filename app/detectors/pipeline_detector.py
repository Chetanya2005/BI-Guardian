from app.models import Alert


def detect(rows: list[dict]) -> list[Alert]:
    alerts = []
    for r in rows:
        if r["status"] == "Failed":
            alerts.append(Alert(
                module="pipeline",
                severity="critical",
                item_name=r["pipeline"],
                message=f"Pipeline failed at activity '{r.get('failed_activity', '?')}'",
                raw_error=r.get("error", ""),
            ))
    return alerts
