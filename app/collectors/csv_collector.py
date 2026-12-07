"""CSV mode: reads files imported from the dashboard (or placed in data/import/).

Column names are flexible (e.g. "Dataset Name", "Start", "Error Message" all work).
The file type is detected from its columns:
  refresh   -> dataset + status
  pipeline  -> pipeline + status
  capacity  -> capacity + cu_percent
"""
import csv
import io
import json
import re
from datetime import datetime
from pathlib import Path
from .base import BaseCollector

IMPORT_DIR = Path(__file__).resolve().parents[2] / "data" / "import"

PBIX_FILE = "pbix_findings.json"
QUALITY_FILE = "data_quality.json"

FILES = {"refresh": "refresh_history.csv",
         "pipeline": "pipeline_runs.csv",
         "capacity": "capacity_metrics.csv"}

# canonical name -> accepted header spellings (lowercase, only letters/digits)
ALIASES = {
    "dataset": {"dataset", "datasetname", "semanticmodel", "semanticmodelname", "model", "modelname", "name", "item", "itemname"},
    "pipeline": {"pipeline", "pipelinename"},
    "capacity": {"capacity", "capacityname", "capacityid"},
    "status": {"status", "refreshstatus", "runstatus", "result", "state"},
    "start_time": {"starttime", "start", "started", "startedat", "begin", "refreshstart"},
    "end_time": {"endtime", "end", "ended", "endedat", "finish", "refreshend"},
    "duration_minutes": {"durationminutes", "duration", "durationmin", "durationmins", "minutes"},
    "error": {"error", "errormessage", "message", "details", "errordetails", "serviceexceptionjson", "failurereason", "reason", "exception"},
    "failed_activity": {"failedactivity", "activity", "activityname", "failedstep"},
    "time": {"time", "timestamp", "datetime", "date", "hour"},
    "cu_percent": {"cupercent", "cu", "cupct", "cu%", "utilization", "utilizationpercent", "cuutilization", "usage", "usagepercent"},
    "top_item": {"topitem", "topitemname", "heaviestitem", "item", "itemname"},
}

# which canonical columns each kind needs, and how to recognise the kind
KIND_COLUMNS = {
    "refresh": ["dataset", "status", "start_time", "end_time", "duration_minutes", "error"],
    "pipeline": ["pipeline", "status", "start_time", "failed_activity", "error"],
    "capacity": ["capacity", "time", "cu_percent", "top_item"],
}
KIND_NEEDS = {"refresh": ["dataset", "status"], "pipeline": ["pipeline", "status"],
              "capacity": ["capacity", "cu_percent"]}

HELP = ("Could not recognise this file. It needs columns like:\n"
        "- Refresh history: Dataset, Status, Start, End, Error\n"
        "- Pipeline runs: Pipeline, Status, Start, Failed Activity, Error\n"
        "- Capacity: Capacity, Time, CU Percent, Top Item")


def _norm(h: str) -> str:
    return re.sub(r"[^a-z0-9%]", "", (h or "").lower())


def _map_headers(headers: list[str], kind: str) -> dict:
    """original header -> canonical name (only for columns this kind uses)."""
    wanted = KIND_COLUMNS[kind]
    mapping, used = {}, set()
    for canon in wanted:                      # exact canonical match first
        for h in headers:
            if h not in mapping and _norm(h) == _norm(canon) and canon not in used:
                mapping[h] = canon; used.add(canon)
    for canon in wanted:                      # then aliases
        if canon in used:
            continue
        for h in headers:
            if h not in mapping and _norm(h) in ALIASES[canon]:
                mapping[h] = canon; used.add(canon); break
    return mapping


def detect_kind(headers: list[str]) -> str | None:
    for kind in ("capacity", "pipeline", "refresh"):
        got = set(_map_headers(headers, kind).values())
        if all(n in got for n in KIND_NEEDS[kind]):
            return kind
    return None


def read_headers(text: str) -> list[str]:
    first = next(csv.reader(io.StringIO(text)), [])
    return [h.strip() for h in first]


def _parse_time(value: str):
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except Exception:
        return None


def _to_float(value):
    try:
        return float(str(value).strip().replace("%", ""))
    except Exception:
        return None


class CsvCollector(BaseCollector):
    def __init__(self, base_dir: Path | None = None):
        self.dir = Path(base_dir) if base_dir else IMPORT_DIR

    def _read(self, kind: str) -> list[dict]:
        path = self.dir / FILES[kind]
        if not path.exists():
            return []
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            mapping = _map_headers([(h or "").strip() for h in (reader.fieldnames or [])], kind)
            rows = []
            for raw in reader:
                raw = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
                rows.append({canon: raw.get(orig, "") for orig, canon in mapping.items()})
            return rows

    def get_refresh_history(self):
        out = []
        for r in self._read("refresh"):
            duration = _to_float(r.get("duration_minutes", ""))
            if duration is None:
                s, e = _parse_time(r.get("start_time", "")), _parse_time(r.get("end_time", ""))
                if s and e:
                    duration = round((e - s).total_seconds() / 60, 1)
            out.append({"dataset": r.get("dataset", ""), "status": r.get("status", "").capitalize(),
                        "start_time": r.get("start_time", ""), "end_time": r.get("end_time", ""),
                        "duration_minutes": duration, "error": r.get("error", "")})
        return out

    def get_pipeline_runs(self):
        return [{"pipeline": r.get("pipeline", ""), "status": r.get("status", "").capitalize(),
                 "start_time": r.get("start_time", ""), "failed_activity": r.get("failed_activity", ""),
                 "error": r.get("error", "")} for r in self._read("pipeline")]

    def get_report_findings(self):
        return load_pbix_findings(self.dir)

    def get_quality_findings(self):
        return load_quality_findings(self.dir)

    def get_capacity_metrics(self):
        out = []
        for r in self._read("capacity"):
            pct = _to_float(r.get("cu_percent", ""))
            if pct is None:
                continue
            out.append({"capacity": r.get("capacity", ""), "time": r.get("time", ""),
                        "cu_percent": pct, "top_item": r.get("top_item", "")})
        return out


def load_pbix_findings(base_dir: Path | None = None) -> list[dict]:
    path = (Path(base_dir) if base_dir else IMPORT_DIR) / PBIX_FILE
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_pbix_finding(finding: dict, base_dir: Path | None = None) -> None:
    folder = Path(base_dir) if base_dir else IMPORT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    items = [f for f in load_pbix_findings(folder) if f.get("file") != finding["file"]]
    items.append(finding)
    (folder / PBIX_FILE).write_text(json.dumps(items, indent=1), encoding="utf-8")


def load_quality_findings(base_dir: Path | None = None) -> list[dict]:
    path = (Path(base_dir) if base_dir else IMPORT_DIR) / QUALITY_FILE
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_quality_finding(finding: dict, base_dir: Path | None = None) -> None:
    folder = Path(base_dir) if base_dir else IMPORT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    items = [f for f in load_quality_findings(folder) if f.get("file") != finding["file"]]
    items.append(finding)
    (folder / QUALITY_FILE).write_text(json.dumps(items, indent=1), encoding="utf-8")
