from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


@dataclass
class Alert:
    module: str              # refresh | pipeline | capacity
    severity: str            # critical | warning | info
    item_name: str
    message: str
    raw_error: str = ""
    source: str = ""          # file / dataset the alert belongs to (for grouping)
    explanation: str = ""
    recommended_action: str = ""
    failure_count: int = 1
    detected_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def to_dict(self):
        return asdict(self)
