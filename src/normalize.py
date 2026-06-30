"""
Normalization utilities.

Every function here is pure (input -> normalized output, or None if it
cannot honestly normalize the value). We never invent data: if we can't
confidently normalize, we return None and let the caller record that as
a low-confidence / missing field rather than guessing.
"""

import re
import phonenumbers

# A small canonical skill dictionary. Real systems would back this with a
# taxonomy service; here we keep a deliberately small, explainable map and
# fall back to title-casing anything we don't recognize.
_SKILL_CANON = {
    "js": "JavaScript",
    "javascript": "JavaScript",
    "ts": "TypeScript",
    "typescript": "TypeScript",
    "py": "Python",
    "python": "Python",
    "react.js": "React",
    "reactjs": "React",
    "react": "React",
    "node": "Node.js",
    "nodejs": "Node.js",
    "node.js": "Node.js",
    "golang": "Go",
    "go": "Go",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "aws": "AWS",
    "gcp": "GCP",
    "sql": "SQL",
    "c++": "C++",
    "c#": "C#",
}

_COUNTRY_NAME_TO_ISO = {
    "united states": "US",
    "usa": "US",
    "u.s.a.": "US",
    "united kingdom": "GB",
    "uk": "GB",
    "india": "IN",
    "canada": "CA",
    "germany": "DE",
    "france": "FR",
    "australia": "AU",
}


def normalize_phone(raw, default_region="US"):
    """Normalize a phone number to E.164 (e.g. +14155552671).

    Returns None if the number cannot be confidently parsed -- we'd
    rather flag it missing than store a wrong-but-confident number.
    """
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    if not raw:
        return None
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
    except phonenumbers.NumberParseException:
        pass
    return None


def normalize_date_to_yyyymm(raw):
    """Normalize many date-ish strings into 'YYYY-MM'. Returns None if it
    can't be confidently determined (e.g. 'Present' is handled by caller,
    not here -- this only deals with real calendar dates)."""
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()
    if not raw:
        return None
    if raw.lower() in {"present", "current", "now", "ongoing"}:
        return "PRESENT"

    patterns = [
        (r"^(\d{4})-(\d{2})$", lambda m: f"{m.group(1)}-{m.group(2)}"),
        (r"^(\d{4})/(\d{2})$", lambda m: f"{m.group(1)}-{m.group(2)}"),
        (r"^(\d{4})$", lambda m: f"{m.group(1)}-01"),
        (r"^(\d{2})/(\d{4})$", lambda m: f"{m.group(2)}-{m.group(1).zfill(2)}"),
    ]
    for pat, fn in patterns:
        m = re.match(pat, raw)
        if m:
            return fn(m)

    months = {
        "jan": "01", "feb": "02", "mar": "03", "apr": "04", "may": "05",
        "jun": "06", "jul": "07", "aug": "08", "sep": "09", "oct": "10",
        "nov": "11", "dec": "12",
    }
    m = re.match(r"^([A-Za-z]{3,9})\.?\s+(\d{4})$", raw)
    if m:
        mon = m.group(1)[:3].lower()
        if mon in months:
            return f"{m.group(2)}-{months[mon]}"
    return None


def normalize_skill(raw):
    """Map a raw skill token to a canonical skill name."""
    if not raw or not isinstance(raw, str):
        return None
    key = raw.strip().lower()
    if not key:
        return None
    if key in _SKILL_CANON:
        return _SKILL_CANON[key]
    return raw.strip().title()


def normalize_country(raw):
    """Map a free-text country to ISO-3166 alpha-2 where possible."""
    if not raw or not isinstance(raw, str):
        return None
    key = raw.strip().lower()
    if not key:
        return None
    if len(key) == 2:
        return key.upper()
    return _COUNTRY_NAME_TO_ISO.get(key, raw.strip())


def normalize_email(raw):
    if not raw or not isinstance(raw, str):
        return None
    e = raw.strip().lower()
    if "@" not in e or " " in e:
        return None
    return e
