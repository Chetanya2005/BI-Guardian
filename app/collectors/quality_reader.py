"""Data-quality scan of a table. Only summary numbers are kept, not the data."""
import re
from collections import Counter, defaultdict

MISSING = {"", "null", "none", "na", "n/a", "nan", "nil", "-", "--", "#n/a"}
NEGATIVE_WORDS = ("quantity", "qty", "revenue", "amount", "price", "sales", "cost", "age", "count")


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def _num(v: str):
    try:
        return float(v.replace(",", "").replace("$", "").replace("\u20b9", "").replace("%", "").strip())
    except Exception:
        return None


def _is_id_name(name: str) -> bool:
    n = _norm(name)
    return n in {"id", "key", "uuid", "guid"} or n.endswith("id") and len(n) <= 20


def analyze_table(headers: list[str], rows: list[list[str]], filename: str) -> dict:
    n = len(rows)
    width = len(headers)
    padded = [tuple((r + [""] * width)[:width]) for r in rows]

    counts = Counter(padded)
    dup_rows = sum(c - 1 for c in counts.values() if c > 1)

    cols = []
    for i, h in enumerate(headers):
        vals = [r[i].strip() for r in padded]
        present = [v for v in vals if v.lower() not in MISSING]
        missing = n - len(present)
        nums = [_num(v) for v in present]
        num_count = sum(1 for x in nums if x is not None)
        share = num_count / len(present) if present else 0
        is_numeric = share >= 0.8

        inconsistent = []
        if share < 0.5 and present:
            groups = defaultdict(set)
            for v in present:
                groups[re.sub(r"\s+", " ", v.lower())].add(v)
            if len(groups) <= 200:
                inconsistent = [sorted(g)[:3] for g in groups.values() if len(g) > 1][:3]

        negatives = 0
        if is_numeric and any(w in _norm(h) for w in NEGATIVE_WORDS):
            negatives = sum(1 for x in nums if x is not None and x < 0)

        distinct = len(set(present))
        cols.append({
            "name": h,
            "missing": missing,
            "missing_pct": round(100 * missing / n, 1) if n else 0,
            "distinct": distinct,
            "numeric": is_numeric,
            "mixed_text": (len(present) - num_count) if is_numeric and num_count < len(present) else 0,
            "inconsistent": inconsistent,
            "negatives": negatives,
            "constant": n >= 5 and distinct == 1 and missing == 0,
        })

    dup_keys = None
    if headers and _is_id_name(headers[0]):
        first = [r[0].strip() for r in padded if r[0].strip().lower() not in MISSING]
        repeats = len(first) - len(set(first))
        if repeats > 0:
            dup_keys = {"column": headers[0], "count": repeats}

    return {"file": filename, "rows": n, "columns": width,
            "duplicate_rows": dup_rows, "duplicate_keys": dup_keys, "cols": cols}
