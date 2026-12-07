from collections import defaultdict
from app.models import Alert
from app import config


def detect(rows: list[dict]) -> list[Alert]:
    alerts: list[Alert] = []
    failures = defaultdict(int)
    durations = defaultdict(list)

    for r in rows:
        if r["status"] == "Failed":
            failures[r["dataset"]] += 1
        elif r.get("duration_minutes"):
            durations[r["dataset"]].append(r["duration_minutes"])

    # 1) Failed refreshes (report each dataset once, with count)
    reported = set()
    for r in rows:
        if r["status"] == "Failed" and r["dataset"] not in reported:
            reported.add(r["dataset"])
            alerts.append(Alert(
                module="refresh",
                severity="critical",
                item_name=r["dataset"],
                message=f"Dataset refresh failed at {r['start_time']}",
                raw_error=r.get("error", ""),
                failure_count=failures[r["dataset"]],
            ))

    # 2) Slow refreshes (latest successful run vs average)
    for name, times in durations.items():
        if len(times) < 3:
            continue
        avg = sum(times[:-1]) / len(times[:-1])
        latest = times[-1]
        if avg > 0 and latest > avg * config.SLOW_REFRESH_FACTOR:
            alerts.append(Alert(
                module="refresh",
                severity="warning",
                item_name=name,
                message=f"Refresh took {latest} min (usual average {avg:.1f} min)",
            ))
    return alerts
