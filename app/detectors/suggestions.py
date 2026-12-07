"""Suggestions = ideas to make files better. They are NOT problems and do not change the score."""
import re
from app import config

GENERAL_TIPS = [
    ("Review your files on a regular schedule",
     "Import the files again every month and compare the health score.",
     "Small problems are cheaper to fix before they grow."),
    ("Write down what each report is for",
     "Add a short description (owner, purpose, refresh time) to each report.",
     "New team members understand the report faster."),
    ("Refresh outside busy hours",
     "Schedule dataset refreshes early in the morning or late at night.",
     "Heavy refreshes will not slow down people using reports."),
]


def _s(area, source, title, detail, benefit):
    return {"area": area, "source": source, "title": title, "detail": detail, "benefit": benefit}


def _names(items, limit=3):
    shown = ", ".join(f"'{n}'" for n in items[:limit])
    return shown + (f" and {len(items) - limit} more" if len(items) > limit else "")


def _report(rep) -> list[dict]:
    out, src = [], rep["file"]
    pages = [p for p in rep.get("pages", [])]
    if pages:
        default = [p["name"] for p in pages if re.match(r"^page\s*\d+$", p["name"].strip(), re.I)]
        if default:
            out.append(_s("report", src, "Give pages meaningful names",
                          f"These pages still use default names: {_names(default)}.",
                          "Clear names help people find the right page and make navigation easier."))
        dup = [p["name"] for p in pages if re.search(r"duplicate of|\bcopy\b", p["name"], re.I)]
        if dup:
            out.append(_s("report", src, "Remove or rename duplicate pages",
                          f"Pages that look like copies: {_names(dup)}.",
                          "Copies confuse users and make the report larger and slower to open."))
        empty = [p["name"] for p in pages if p["total"] == 0 and not p["hidden"]]
        if empty:
            out.append(_s("report", src, "Remove empty pages",
                          f"These pages have no visuals: {_names(empty)}.",
                          "Empty pages look unfinished to the people who open the report."))
        near = [f"{p['name']} ({p['visuals']})" for p in pages
                if 0.75 * config.REPORT_VISUALS_WARN <= p["visuals"] < config.REPORT_VISUALS_WARN]
        if near:
            out.append(_s("report", src, "A page is close to the visual limit",
                          f"Pages near {config.REPORT_VISUALS_WARN} visuals: {_names(near)}.",
                          "Splitting a busy page now keeps it fast as the report grows."))
        hidden = [p["name"] for p in pages if p["hidden"]]
        if hidden:
            out.append(_s("report", src, "Check the hidden pages",
                          f"{len(hidden)} hidden page(s): {_names(hidden)}.",
                          "Keep hidden pages only if they are used (tooltips or drill-through). Delete the rest."))
        total_visuals = sum(p["visuals"] for p in pages)
        if total_visuals >= 5 and sum(p["slicers"] for p in pages) == 0:
            out.append(_s("report", src, "Add a slicer for easy filtering",
                          "The report has no slicers.",
                          "A date or category slicer lets users explore the data without asking you."))
        if len(pages) >= 8:
            out.append(_s("report", src, "Add a start page with navigation",
                          f"The report has {len(pages)} pages.",
                          "A start page with buttons helps people find what they need quickly."))
    files = [s for s in rep.get("sources", []) if s in ("Excel file", "CSV / text file")]
    if files and not rep.get("local_paths"):
        out.append(_s("report", src, "Use a shared location for file data",
                      f"Data comes from: {', '.join(files)}.",
                      "SharePoint, OneDrive or a database makes scheduled refresh reliable."))
    return out


def _quality(f) -> list[dict]:
    out, src = [], f["file"]
    small = [f"{c['name']} ({c['missing_pct']}%)" for c in f["cols"]
             if 0 < c["missing_pct"] < config.QUALITY_MISSING_WARN]
    if small:
        out.append(_s("quality", src, "Fix small gaps before they grow",
                      f"Some columns have a few empty cells: {_names(small)}.",
                      "Filling gaps early keeps totals and charts accurate."))
    if any("date" in c["name"].lower() for c in f["cols"]):
        out.append(_s("quality", src, "Use a dedicated Date table",
                      "This file has date columns.",
                      "A Date table makes time reports (year, month, quarter) simpler and more correct."))
    return out


def suggest(reports: list[dict], quality: list[dict]) -> list[dict]:
    out = []
    for r in reports:
        out += _report(r)
    for q in quality:
        out += _quality(q)
    if (reports or quality) and len(out) < 2:
        for title, detail, benefit in GENERAL_TIPS[: 3 - len(out)]:
            out.append(_s("general", "General tip", title, detail, benefit))
    return out