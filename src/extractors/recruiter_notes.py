"""
Extractor: Recruiter notes (.txt, free text source).

Lowest-confidence source by design (informal, subjective, often
opinion not fact). We extract only what's unambiguous: an email/phone
if present, and the rest is treated as headline/summary text.
"""

import re

SOURCE_NAME = "recruiter_notes"

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(\+?\d[\d\-\s().]{7,}\d)")
_NAME_RE = re.compile(r"(?:candidate|name)\s*:\s*(.+)", re.IGNORECASE)


def extract(file_bytes_or_path):
    if hasattr(file_bytes_or_path, "read"):
        content = file_bytes_or_path.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="ignore")
    else:
        with open(file_bytes_or_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

    if not content or not content.strip():
        return []

    name_match = _NAME_RE.search(content)
    email_match = _EMAIL_RE.search(content)
    phone_match = _PHONE_RE.search(content)

    name = name_match.group(1).strip() if name_match else None
    if not name and not email_match:
        return []

    record = {
        "_source": SOURCE_NAME,
        "full_name": name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0) if phone_match else None,
        "notes_summary": content.strip()[:400],
    }
    return [record]
