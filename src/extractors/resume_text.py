"""
Extractor: Resume file (plain-text prose source).

Per project scope we accept .txt resumes (the underlying parsing logic
is identical once PDF/DOCX text has been extracted -- we deliberately
descoped binary parsing; see README). We pull out a best-effort name,
email, phone, and a flat skills list using lightweight regex heuristics.
This is intentionally low-confidence: free text is the least reliable
source in our weighting scheme.
"""

import re

SOURCE_NAME = "resume"

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(\+?\d[\d\-\s().]{7,}\d)")

_SKILL_HINTS = [
    "python", "javascript", "typescript", "java", "go", "golang", "react",
    "node", "node.js", "sql", "aws", "gcp", "kubernetes", "k8s", "docker",
    "machine learning", "ml", "postgresql", "postgres", "c++", "c#",
]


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

    lines = [l.strip() for l in content.splitlines() if l.strip()]
    # Heuristic: first non-empty line is usually the candidate's name.
    name = lines[0] if lines else None
    if name and (len(name.split()) > 6 or _EMAIL_RE.search(name)):
        # First line doesn't look like a name (too long / contains email)
        name = None

    email_match = _EMAIL_RE.search(content)
    phone_match = _PHONE_RE.search(content)

    lowered = content.lower()
    skills_found = sorted({s for s in _SKILL_HINTS if s in lowered})

    if not name and not email_match:
        # Nothing usable to anchor a candidate identity.
        return []

    record = {
        "_source": SOURCE_NAME,
        "full_name": name,
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0) if phone_match else None,
        "skills": skills_found,
        "raw_text_len": len(content),
    }
    return [record]
