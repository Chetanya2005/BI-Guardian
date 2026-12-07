import json
from pathlib import Path
from .base import BaseCollector

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def _load(name: str) -> list[dict]:
    with open(SAMPLE_DIR / name, encoding="utf-8") as f:
        return json.load(f)


class SampleCollector(BaseCollector):
    """Step 1-2: reads fake data from data/sample/*.json"""

    def get_refresh_history(self):
        return _load("refresh_history.json")

    def get_pipeline_runs(self):
        return _load("pipeline_runs.json")

    def get_capacity_metrics(self):
        return _load("capacity_metrics.json")
