"""Reads a .pbix / .pbit file (it is a zip) and summarises it.

What is read:   report layout (pages and visuals), Power Query code (data sources).
What is NOT read: the data itself and DAX measures (they are in a compressed part).
Everything happens on your own computer.
"""
import io
import json
import re
import zipfile

DECORATIVE = {"textbox", "image", "shape", "basicShape", "actionButton",
              "pageNavigator", "bookmarkNavigator"}

STANDARD = {
    "barChart", "clusteredBarChart", "columnChart", "clusteredColumnChart",
    "hundredPercentStackedBarChart", "hundredPercentStackedColumnChart",
    "lineChart", "areaChart", "stackedAreaChart", "lineStackedColumnComboChart",
    "lineClusteredColumnComboChart", "ribbonChart", "waterfallChart", "funnel",
    "scatterChart", "pieChart", "donutChart", "treemap", "map", "filledMap",
    "shapeMap", "azureMap", "gauge", "card", "multiRowCard", "kpi", "slicer",
    "tableEx", "pivotTable", "matrix", "table", "decompositionTreeVisual",
    "keyDriversVisual", "qnaVisual", "scriptVisual", "pythonVisual", "rdlVisual",
    "advancedSlicerVisual", "cardVisual", "listSlicer", "textSlicer",
    "boxAndWhisker", "paginator", "aiNarratives",
}
TABLE_TYPES = {"tableEx", "pivotTable", "matrix", "table"}

SOURCE_LABELS = {
    "Sql.Database": "SQL Server", "Sql.Databases": "SQL Server",
    "Excel.Workbook": "Excel file", "Csv.Document": "CSV / text file",
    "Web.Contents": "Web / API", "SharePoint.Files": "SharePoint",
    "SharePoint.Tables": "SharePoint", "Odbc.DataSource": "ODBC",
    "OleDb.DataSource": "OLE DB", "Oracle.Database": "Oracle",
    "Snowflake.Databases": "Snowflake", "AzureStorage.Blobs": "Azure Blob",
    "Folder.Files": "Folder", "Json.Document": "JSON",
    "Lakehouse.Contents": "Fabric Lakehouse", "PowerPlatform.Dataflows": "Dataflow",
}


def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="ignore")
    if len(raw) > 1 and raw[1:2] == b"\x00":
        return raw.decode("utf-16-le", errors="ignore").lstrip("\ufeff")
    return raw.decode("utf-8-sig", errors="ignore")


def _json(value, default):
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default


def _page(name: str, hidden: bool, types: list[str]) -> dict:
    data_visuals = [t for t in types if t not in DECORATIVE]
    return {
        "name": name,
        "hidden": hidden,
        "visuals": len(data_visuals),
        "total": len(types),
        "slicers": sum(1 for t in data_visuals if "slicer" in t.lower()),
        "tables": sum(1 for t in data_visuals if t in TABLE_TYPES),
        "custom": sorted({t for t in data_visuals if t not in STANDARD}),
    }


def _read_legacy(zf: zipfile.ZipFile):
    layout = _json(_decode(zf.read("Report/Layout")), None)
    if not isinstance(layout, dict):
        return None
    pages = []
    for i, sec in enumerate(layout.get("sections") or []):
        cfg = _json(sec.get("config") or "{}", {})
        hidden = cfg.get("visibility") == 1
        types = []
        for vc in sec.get("visualContainers") or []:
            vcfg = _json(vc.get("config") or "{}", {})
            vt = (vcfg.get("singleVisual") or {}).get("visualType")
            if vt:
                types.append(vt)
        pages.append(_page(sec.get("displayName") or sec.get("name") or f"Page {i + 1}", hidden, types))
    return pages


def _read_pbir(zf: zipfile.ZipFile):
    page_re = re.compile(r"^Report/definition/pages/([^/]+)/page\.json$")
    vis_re = re.compile(r"^Report/definition/pages/([^/]+)/visuals/[^/]+/visual\.json$")
    names = zf.namelist()
    pages = {}
    for n in names:
        m = page_re.match(n)
        if m:
            d = _json(_decode(zf.read(n)), {})
            pages[m.group(1)] = {"name": d.get("displayName") or m.group(1),
                                 "hidden": d.get("visibility") == "HiddenInViewMode", "types": []}
    for n in names:
        m = vis_re.match(n)
        if m and m.group(1) in pages:
            d = _json(_decode(zf.read(n)), {})
            vt = (d.get("visual") or {}).get("visualType")
            if vt:
                pages[m.group(1)]["types"].append(vt)
    if not pages:
        return None
    return [_page(p["name"], p["hidden"], p["types"]) for p in pages.values()]


def _read_mashup(zf: zipfile.ZipFile) -> str:
    if "DataMashup" not in zf.namelist():
        return ""
    try:
        raw = zf.read("DataMashup")
        pkg_len = int.from_bytes(raw[4:8], "little")
        pkg = zipfile.ZipFile(io.BytesIO(raw[8:8 + pkg_len]))
        for n in pkg.namelist():
            if n.lower().endswith("section1.m"):
                return pkg.read(n).decode("utf-8-sig", errors="ignore")
    except Exception:
        return ""
    return ""


def _analyse_m(m: str) -> dict:
    sources = sorted({SOURCE_LABELS[f] for f in SOURCE_LABELS
                      if re.search(re.escape(f) + r"\s*\(", m)})
    paths = re.findall(r'(?:File\.Contents|Folder\.Files|Folder\.Contents)\(\s*"([^"]+)"', m)
    local = sorted({p for p in paths if re.match(r"^[A-Za-z]:\\|^\\\\", p)})
    return {
        "queries": len(re.findall(r"^\s*shared\s+", m, re.M)),
        "sources": sources,
        "local_paths": local,
        "password_hits": len(re.findall(r'(?i)\b(?:password|pwd)\s*=\s*[^\s;"\)]+', m)),
    }


def _has_live_connection(zf: zipfile.ZipFile) -> bool:
    if "Connections" not in zf.namelist():
        return False
    d = _json(_decode(zf.read("Connections")), {})
    return bool(d.get("Connections")) if isinstance(d, dict) else False


def analyze_pbix(data: bytes, filename: str = "report.pbix") -> dict:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ValueError("This is not a valid .pbix or .pbit file.")

    names = zf.namelist()
    pages, fmt = None, "none"
    if "Report/Layout" in names:
        pages, fmt = _read_legacy(zf), "legacy"
    if pages is None:
        pages = _read_pbir(zf)
        fmt = "pbir" if pages is not None else "none"

    m = _analyse_m(_read_mashup(zf))
    live = _has_live_connection(zf)
    if pages is None and not m["queries"] and not live:
        raise ValueError("Could not find a report layout or Power Query code in this file.")

    return {"file": filename, "format": fmt, "pages": pages or [],
            "live_connection": live, **m}
