"""
Canonical candidate profile schema (the default, fixed output shape).

This is the single source of truth for what a "clean" merged candidate
record looks like before any runtime projection/config is applied.
"""

DEFAULT_SCHEMA_FIELDS = [
    "candidate_id",
    "full_name",
    "emails",
    "phones",
    "location",
    "links",
    "headline",
    "years_experience",
    "skills",
    "experience",
    "education",
    "provenance",
    "overall_confidence",
]

# Per-field default value used when a value is missing and on_missing="null"
DEFAULT_EMPTY = {
    "candidate_id": None,
    "full_name": None,
    "emails": [],
    "phones": [],
    "location": {"city": None, "region": None, "country": None},
    "links": {"linkedin": None, "github": None, "portfolio": None, "other": []},
    "headline": None,
    "years_experience": None,
    "skills": [],
    "experience": [],
    "education": [],
    "provenance": [],
    "overall_confidence": 0.0,
}


def empty_profile():
    """Return a fresh, empty canonical profile dict."""
    import copy
    return copy.deepcopy(DEFAULT_EMPTY)


# Source reliability weights used by the confidence engine.
# Structured sources are generally more reliable than free text.
SOURCE_WEIGHTS = {
    "recruiter_csv": 0.85,
    "ats_json": 0.80,
    "github": 0.75,
    "linkedin": 0.70,
    "resume": 0.55,
    "recruiter_notes": 0.35,
}
