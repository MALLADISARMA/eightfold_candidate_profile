"""
Projection engine.

Takes a fully-merged canonical profile (internal representation) and a
runtime config, and produces the requested output shape -- without
touching the internal canonical record. This keeps a clean separation:
merge.py builds the trustworthy internal record once; projector.py is a
read-only view/reshape layer applied per request.

Config shape (see config/example_config.json):
{
  "fields": [
    {"path": "full_name", "type": "string", "required": true},
    {"path": "primary_email", "from": "emails[0]", "type": "string", "required": true},
    {"path": "phone", "from": "phones[0]", "type": "string", "normalize": "E164"},
    {"path": "skills", "from": "skills", "type": "string[]", "normalize": "canonical"}
  ],
  "include_confidence": true,
  "on_missing": "null"   # "null" | "omit" | "error"
}
"""

import re
from src.normalize import normalize_phone, normalize_skill


class MissingRequiredFieldError(Exception):
    pass


def _get_path(profile, path):
    """Resolve a dotted/bracket path like 'emails[0]' or 'location.city'
    against the internal profile dict. Returns None if not resolvable."""
    if path is None:
        return None
    tokens = re.findall(r"[^.\[\]]+|\[\d+\]", path)
    current = profile
    for tok in tokens:
        if tok.startswith("["):
            idx = int(tok[1:-1])
            if isinstance(current, list) and 0 <= idx < len(current):
                current = current[idx]
            else:
                return None
        else:
            if isinstance(current, dict) and tok in current:
                current = current[tok]
            else:
                return None
    return current


def _apply_normalize(value, normalize):
    if value is None or not normalize:
        return value
    if normalize == "E164":
        if isinstance(value, list):
            return [normalize_phone(v) or v for v in value]
        return normalize_phone(value) or value
    if normalize == "canonical":
        if isinstance(value, list):
            return [normalize_skill(v) or v for v in value]
        return normalize_skill(value) or value
    return value


def project(profile, config):
    """profile: a merged internal candidate dict (from merge.merge_cluster).
    config: dict as documented above.
    Returns the projected output dict, validated against 'required'.
    """
    fields = config.get("fields") or []
    include_confidence = config.get("include_confidence", True)
    on_missing = config.get("on_missing", "null")  # null | omit | error

    out = {}
    field_confidences = profile.get("_field_confidences", {})

    for field_spec in fields:
        out_path = field_spec["path"]
        source_path = field_spec.get("from", out_path)
        required = field_spec.get("required", False)
        normalize = field_spec.get("normalize")

        value = _get_path(profile, source_path)
        value = _apply_normalize(value, normalize)

        if value is None or value == [] or value == "":
            if required and on_missing == "error":
                raise MissingRequiredFieldError(
                    f"Required field '{out_path}' (from '{source_path}') is missing"
                )
            if on_missing == "omit":
                continue
            out[out_path] = None
            continue

        out[out_path] = value

    if include_confidence:
        out["provenance"] = profile.get("provenance", [])
        out["overall_confidence"] = profile.get("overall_confidence", 0.0)
        out["field_confidence"] = field_confidences

    out["candidate_id"] = profile.get("candidate_id")
    return out


def project_default(profile):
    """No custom config -> emit the full canonical schema as-is."""
    out = {k: v for k, v in profile.items() if not k.startswith("_")}
    out["field_confidence"] = profile.get("_field_confidences", {})
    return out
