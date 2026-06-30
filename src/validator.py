"""
Validation.

Runs AFTER projection, right before output is returned/written.
Returns (is_valid: bool, errors: list[str]).
"""

from src.schema import DEFAULT_SCHEMA_FIELDS

_EXPECTED_TYPES = {
    "candidate_id": str,
    "full_name": (str, type(None)),
    "emails": list,
    "phones": list,
    "location": dict,
    "links": dict,
    "headline": (str, type(None)),
    "years_experience": (int, float, type(None)),
    "skills": list,
    "experience": list,
    "education": list,
    "provenance": list,
    "overall_confidence": (int, float),
}


def validate_default_schema(profile):
    errors = []
    for field in DEFAULT_SCHEMA_FIELDS:
        if field not in profile:
            errors.append(f"Missing field in output: '{field}'")
            continue
        expected = _EXPECTED_TYPES.get(field)
        if expected and not isinstance(profile[field], expected):
            errors.append(
                f"Field '{field}' has wrong type: {type(profile[field]).__name__}, "
                f"expected {expected}"
            )
    return (len(errors) == 0, errors)


def validate_against_config(projected, config):
    errors = []
    on_missing = config.get("on_missing", "null")
    for field_spec in config.get("fields", []):
        path = field_spec["path"]
        required = field_spec.get("required", False)
        if required and on_missing == "error":
            if path not in projected or projected[path] is None:
                errors.append(f"Required field '{path}' is null/missing in projected output")
    return (len(errors) == 0, errors)
