"""Accepts almost any file and works out what it is from its content.

Supported: CSV / TSV / semicolon text, Excel (.xlsx), JSON (including Power BI
refresh-history JSON), and Power BI files (.pbix, .pbit).
"""
import csv
import io
import json
import zipfile
from datetime import date, datetime
from pathlib import Path

from app.collectors import csv_collector as cc
from app.collectors.pbix_reader import analyze_pbix
from app.collectors.quality_reader import analyze_table

SUPPORTED = "CSV, Excel (.xlsx), JSON, and Power BI files (.pbix, .pbit)"
MAX_TEXT_BYTES = 10 * 1024 * 1024
MAX_PBIX_BYTES = 400 * 1024 * 1024
KIND_NAME = {"refresh": "Refresh history", "pipeline": "Pipeline runs",
             "capacity": "Capacity usage", "data": "Data file (quality check)"}


class IngestError(Exception):
    def __init__(self, message: str, status: int = 400, columns: list | None = None):
        super().__init__(message)
        self.status = status
        self.columns = columns


def _ext(name: str) -> str:
    return Path(name).suffix.lower()


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (dict, list)):
        return json.dumps(v)
    return str(v).strip()


def _save_table(headers, rows, name, base_dir, label=None):
    headers = [str(h or "").strip() for h in headers]
    kind = cc.detect_kind(headers)
    if not kind:
        # Power BI REST API refresh history has no dataset column: use the file name
        norm = {cc._norm(h) for h in headers}
        if "status" in norm and norm & {"starttime", "start"} and \
                norm & {"refreshtype", "requestid", "serviceexceptionjson"}:
            stem = Path(name).stem
            headers = headers + ["Dataset"]
            rows = [list(r) + [stem] for r in rows]
            kind = cc.detect_kind(headers)
    folder = Path(base_dir) if base_dir else cc.IMPORT_DIR
    if kind:
        folder.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(headers)
        w.writerows(rows)
        (folder / cc.FILES[kind]).write_text(buf.getvalue(), encoding="utf-8", newline="")
        return kind, len(rows)
    # not a monitoring file: treat it as a normal data table and check its quality
    if len(headers) >= 2 and rows:
        cc.save_quality_finding(analyze_table(headers, rows, label or name), base_dir)
        return "data", len(rows)
    raise IngestError(cc.HELP, columns=headers)


def _decode_text(body: bytes):
    if body[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return body.decode("utf-16", errors="replace")
    if b"\x00" in body[:2000] or body[:4] == b"%PDF":
        return None
    try:
        return body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return body.decode("cp1252", errors="replace")


def _find_records(obj):
    if isinstance(obj, list) and obj and all(isinstance(x, dict) for x in obj):
        return obj
    if isinstance(obj, dict):
        if isinstance(obj.get("value"), list):
            r = _find_records(obj["value"])
            if r:
                return r
        for v in obj.values():
            r = _find_records(v)
            if r:
                return r
    return None


def _json_table(text: str):
    try:
        data = json.loads(text)
    except Exception:
        raise IngestError("This JSON file could not be read (invalid JSON).")
    records = _find_records(data)
    if not records:
        raise IngestError("No list of records was found in this JSON file.")
    headers = []
    for rec in records:
        for k in rec:
            if k not in headers:
                headers.append(k)
    return headers, [[_cell(rec.get(h)) for h in headers] for rec in records]


def _csv_table(text: str):
    text = text.lstrip("\r\n")
    first = text.splitlines()[0] if text.strip() else ""
    counts = {d: first.count(d) for d in (",", ";", "\t", "|")}
    delim = max(counts, key=counts.get) if max(counts.values()) > 0 else ","
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delim)
                if any(c.strip() for c in r)]
    except csv.Error:
        raise IngestError(f"This file could not be read as a table. Supported: {SUPPORTED}.")
    if not rows:
        raise IngestError("The file is empty.")
    return rows[0], [[c.strip() for c in r] for r in rows[1:]]


def _excel(body: bytes, name: str, base_dir):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise IngestError("Excel files need one extra package. In the terminal run: "
                          "python -m pip install openpyxl")
    try:
        wb = load_workbook(io.BytesIO(body), read_only=True, data_only=True)
    except Exception:
        raise IngestError("Could not open this Excel file.")
    found, first_headers = [], None
    for ws in wb.worksheets:
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i > 100000:
                break
            cells = [_cell(c) for c in row]
            if any(cells):
                rows.append(cells)
        if not rows:
            continue
        first_headers = first_headers or rows[0]
        try:
            kind, n = _save_table(rows[0], rows[1:], name, base_dir, label=f"{name} [{ws.title}]")
            found.append(f"sheet '{ws.title}' = {KIND_NAME[kind]} ({n} rows)")
        except IngestError:
            continue
    if not found:
        raise IngestError(cc.HELP, columns=first_headers)
    return {"kind": "excel", "summary": "; ".join(found)}


def _zip_file(body: bytes, name: str, base_dir):
    try:
        names = zipfile.ZipFile(io.BytesIO(body)).namelist()
    except zipfile.BadZipFile:
        raise IngestError("This file looks damaged.")
    if "xl/workbook.xml" in names:
        return _excel(body, name, base_dir)
    if len(body) > MAX_PBIX_BYTES:
        raise IngestError("File is too large (max 400 MB).", 413)
    try:
        finding = analyze_pbix(body, name)
    except ValueError:
        raise IngestError(f"'{_ext(name) or 'This'}' file is not a Power BI report. "
                          f"Supported: {SUPPORTED}.")
    cc.save_pbix_finding(finding, base_dir)
    visuals = sum(p["visuals"] for p in finding["pages"])
    return {"kind": "pbix",
            "summary": f"{len(finding['pages'])} pages, {visuals} visuals, "
                       f"{finding['queries']} Power Query queries"}


def ingest(body: bytes, name: str = "file", base_dir=None) -> dict:
    if not body:
        raise IngestError("The file is empty.")
    if body[:4] == b"PK\x03\x04":
        return _zip_file(body, name, base_dir)
    if len(body) > MAX_TEXT_BYTES:
        raise IngestError("File is too large (max 10 MB for text files).", 413)
    text = _decode_text(body)
    if text is None:
        raise IngestError(f"'{_ext(name) or 'This'}' files are not supported yet. "
                          f"Supported: {SUPPORTED}.")
    headers, rows = _json_table(text) if text.lstrip()[:1] in ("{", "[") else _csv_table(text)
    kind, n = _save_table(headers, rows, name, base_dir)
    note = "rows checked for data quality" if kind == "data" else "rows"
    return {"kind": kind, "summary": f"{n} {note}"}
