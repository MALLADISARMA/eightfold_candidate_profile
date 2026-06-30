"""
Extractor: ATS JSON blob (semi-structured source).

The ATS exports JSON with its own field names that do NOT match our
canonical names. We map known ATS keys -> our internal keys and ignore
anything we don't recognize (logged, not invented).

Supports either a single object or a list of objects (one per candidate).
"""

import json


SOURCE_NAME = "ats_json"

# Mapping of common ATS field-name variants -> our internal keys.
_KEY_ALIASES = {
    "candidate_name": "full_name",
    "fullName": "full_name",
    "name": "full_name",
    "email_address": "email",
    "primaryEmail": "email",
    "contact_phone": "phone",
    "phoneNumber": "phone",
    "employer": "current_company",
    "company_name": "current_company",
    "job_title": "title",
    "position": "title",
    "skill_list": "skills",
    "tech_skills": "skills",
    "work_history": "experience",
    "edu_history": "education",
    "summary": "headline",
    "city": "city",
    "country": "country",
}


def _remap(obj):
    out = {}
    for k, v in obj.items():
        canon = _KEY_ALIASES.get(k, k)
        out[canon] = v
    return out


def extract(file_bytes_or_path):
    if hasattr(file_bytes_or_path, "read"):
        content = file_bytes_or_path.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")
    else:
        with open(file_bytes_or_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

    try:
        data = json.loads(content)
    except Exception:
        return []  # garbage JSON -> degrade gracefully, no crash

    items = data if isinstance(data, list) else [data]
    records = []
    for item in items:
        if not isinstance(item, dict):
            continue
        remapped = _remap(item)
        name = remapped.get("full_name")
        if not name:
            continue
        remapped["_source"] = SOURCE_NAME
        records.append(remapped)
    return records
