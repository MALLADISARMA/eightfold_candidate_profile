"""
Extractor: Recruiter CSV export (structured source).

Expected columns (case-insensitive, order-independent):
name, email, phone, current_company, title

Any missing/garbage row is skipped gracefully -- we never crash the run
on a malformed CSV; we just don't extract what we can't read.
"""

import csv
import io


SOURCE_NAME = "recruiter_csv"


def extract(file_bytes_or_path):
    """Return a list of raw candidate dicts, one per CSV row.

    Each dict has: full_name, email, phone, current_company, title
    plus a _source field marking provenance.
    """
    if hasattr(file_bytes_or_path, "read"):
        content = file_bytes_or_path.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")
    else:
        with open(file_bytes_or_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

    records = []
    try:
        reader = csv.DictReader(io.StringIO(content))
    except Exception:
        return records

    if not reader.fieldnames:
        return records

    field_map = {f.strip().lower(): f for f in reader.fieldnames}

    def get(row, key):
        col = field_map.get(key)
        if col is None:
            return None
        val = row.get(col)
        return val.strip() if isinstance(val, str) else val

    for row in reader:
        name = get(row, "name") or get(row, "full_name")
        if not name:
            # No usable identity in this row -- skip it rather than guess.
            continue
        records.append({
            "_source": SOURCE_NAME,
            "full_name": name,
            "email": get(row, "email"),
            "phone": get(row, "phone"),
            "current_company": get(row, "current_company") or get(row, "company"),
            "title": get(row, "title"),
        })
    return records
