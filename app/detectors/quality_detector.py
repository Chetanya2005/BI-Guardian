from app.models import Alert
from app import config


def _a(sev, src, item, msg, why, fix):
    return Alert(module="quality", severity=sev, source=src, item_name=item, message=msg,
                 explanation=why, recommended_action=fix)


def detect(findings: list[dict]) -> list[Alert]:
    alerts: list[Alert] = []
    for f in findings:
        src, n = f["file"], f["rows"]

        if f["duplicate_rows"]:
            pct = 100 * f["duplicate_rows"] / n if n else 0
            sev = "critical" if pct >= config.QUALITY_DUP_CRIT_PCT else "warning"
            alerts.append(_a(
                sev, src, "(whole file)",
                f"{f['duplicate_rows']} duplicate rows ({pct:.1f}% of {n} rows)",
                "Duplicate rows are counted twice, which inflates totals such as revenue or counts.",
                "Remove duplicates in Power Query (Remove Duplicates) or fix the source export."))

        dk = f.get("duplicate_keys")
        if dk:
            alerts.append(_a(
                "critical", src, dk["column"],
                f"First column '{dk['column']}' looks like a unique ID but {dk['count']} values repeat",
                "An ID should be unique. Repeats usually mean duplicated records or the wrong key column.",
                "Check the source for repeated records and decide which row to keep."))

        for c in f["cols"]:
            name = c["name"]
            if n and c["missing"] == n:
                alerts.append(_a("warning", src, name, "Column is completely empty",
                                 "A column with no values adds nothing and may point to a broken load.",
                                 "Remove it, or check why the source stopped filling it."))
            elif c["missing_pct"] >= config.QUALITY_MISSING_WARN:
                sev = "critical" if c["missing_pct"] >= config.QUALITY_MISSING_CRIT else "warning"
                alerts.append(_a(sev, src, name,
                                 f"{c['missing_pct']}% missing values ({c['missing']} of {n})",
                                 "Missing values can hide records from totals, charts and relationships.",
                                 "Fill the gaps at the source, or handle them in Power Query (replace values, filter rows)."))
            if c["mixed_text"]:
                alerts.append(_a("warning", src, name,
                                 f"{c['mixed_text']} text values inside a mostly numeric column",
                                 "Text in a number column can turn into errors or be dropped when loaded into Power BI.",
                                 "Clean those values (for example typos or 'N/A') before loading."))
            if c["inconsistent"]:
                ex = " | ".join(" / ".join(f"'{v}'" for v in g) for g in c["inconsistent"][:2])
                alerts.append(_a("warning", src, name, f"Same value spelled differently: {ex}",
                                 "Power BI treats each spelling as a separate category, so totals get split.",
                                 "Standardise the text in Power Query (Trim, Clean, Capitalize Each Word)."))
            if c["negatives"]:
                alerts.append(_a("warning", src, name,
                                 f"{c['negatives']} negative values in a column that is usually positive",
                                 "These may be refunds or entry mistakes, and both change the totals.",
                                 "Check those rows and confirm they are expected."))
            if c["constant"]:
                alerts.append(_a("info", src, name, "Every row has the same value",
                                 "A column that never changes adds no information and makes the model larger.",
                                 "Remove it if it is not needed."))
    return alerts
