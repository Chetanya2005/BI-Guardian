from app.models import Alert
from app import config


def detect(rows: list[dict]) -> list[Alert]:
    alerts = []
    for r in rows:
        pct = r["cu_percent"]
        if pct >= config.CAPACITY_CRITICAL_PCT:
            sev = "critical"
        elif pct >= config.CAPACITY_WARN_PCT:
            sev = "warning"
        else:
            continue
        alerts.append(Alert(
            module="capacity",
            severity=sev,
            item_name=r["capacity"],
            message=f"CU usage reached {pct}% at {r['time']} (top item: {r.get('top_item', '?')})",
        ))
    return alerts
