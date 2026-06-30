"""
Detect: given an uploaded file (name + content sniff), decide which
extractor should handle it. Detection order matters -- we check the
most specific signals first (filename hints, then content sniffing).
"""

import json


def detect_source_type(filename, content_sample=""):
    """Return one of:
    recruiter_csv, ats_json, linkedin, github_url, resume, recruiter_notes,
    or 'unknown' if we can't confidently tell (caller should skip it).
    """
    fname = (filename or "").lower()

    if fname.endswith(".csv"):
        return "recruiter_csv"

    if fname.endswith(".json"):
        # Disambiguate ATS JSON vs LinkedIn JSON export by peeking at keys.
        try:
            data = json.loads(content_sample) if content_sample else None
        except Exception:
            data = None
        sample = data[0] if isinstance(data, list) and data else data
        if isinstance(sample, dict):
            keys = {k.lower() for k in sample.keys()}
            if {"experience", "education"} & keys and "headline" in keys:
                return "linkedin"
        return "ats_json"

    if fname.endswith(".txt"):
        if "note" in fname:
            return "recruiter_notes"
        if "resume" in fname or "cv" in fname:
            return "resume"
        # Fallback heuristic on content shape
        if content_sample and len(content_sample.splitlines()) <= 4:
            return "recruiter_notes"
        return "resume"

    return "unknown"
