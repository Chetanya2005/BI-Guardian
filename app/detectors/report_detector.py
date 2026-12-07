from app.models import Alert
from app import config


def _alert(sev, source, item, message, why, fix):
    return Alert(module="report", severity=sev, source=source, item_name=item, message=message,
                 explanation=why, recommended_action=fix)


def detect(reports: list[dict]) -> list[Alert]:
    alerts: list[Alert] = []
    for rep in reports:
        name = rep["file"]
        pages = rep.get("pages", [])

        for p in pages:
            where = p["name"]
            n = p["visuals"]
            if n >= config.REPORT_VISUALS_CRIT or n >= config.REPORT_VISUALS_WARN:
                sev = "critical" if n >= config.REPORT_VISUALS_CRIT else "warning"
                alerts.append(_alert(
                    sev, name, where, f"Page has {n} visuals (guideline: under {config.REPORT_VISUALS_WARN})",
                    "Every visual sends its own query, so many visuals on one page make it load slowly.",
                    "Split the page, remove visuals nobody uses, or use bookmarks and drill-through."))
            if p["slicers"] >= config.REPORT_SLICERS_WARN:
                alerts.append(_alert(
                    "warning", name, where, f"Page has {p['slicers']} slicers",
                    "Many slicers add queries and make the page harder to use.",
                    "Keep only the slicers people really need, or move some into a filter pane."))
            if p["tables"] >= config.REPORT_TABLES_WARN:
                alerts.append(_alert(
                    "warning", name, where, f"Page has {p['tables']} tables or matrices",
                    "Tables and matrices with many rows and columns are some of the slowest visuals.",
                    "Show fewer columns, add filters, or use summary visuals with drill-through."))

        if len(pages) >= config.REPORT_PAGES_WARN:
            alerts.append(_alert(
                "warning", name, "(whole report)", f"Report has {len(pages)} pages",
                "A very large report is hard to maintain and slow to open.",
                "Split it into smaller reports by topic or audience."))

        custom = sorted({c for p in pages for c in p["custom"]})
        if custom:
            alerts.append(_alert(
                "info", name, "(whole report)", "Uses visual types outside the standard list: " + ", ".join(custom[:5]),
                "Custom visuals come from other publishers and can run slower or stop working after updates.",
                "Check that each custom visual is still needed and supported by its publisher."))

        if rep.get("local_paths"):
            shown = "; ".join(rep["local_paths"][:2])
            alerts.append(_alert(
                "warning", name, "(whole report)", f"Power Query reads local files: {shown}",
                "Files on a personal computer cannot be reached by the Power BI service, so scheduled refresh will fail.",
                "Move the files to SharePoint or OneDrive, or load them into a database or Lakehouse."))

        if rep.get("password_hits"):
            alerts.append(_alert(
                "critical", name, "(whole report)", "A password may be written inside the Power Query code",
                "Passwords stored in the file can be read by anyone who gets the file.",
                "Remove it from the query and enter credentials in the data source settings instead."))
    return alerts
