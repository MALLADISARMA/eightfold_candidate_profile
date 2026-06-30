"""
Pipeline orchestrator.

Stages: detect -> extract -> normalize -> merge -> confidence -> project -> validate

Public entry point: run_pipeline(inputs, config=None)

`inputs` is a list of dicts: {"filename": str, "kind": str|None, "content": bytes|str}
where `kind` can force a source type (recruiter_csv, ats_json, linkedin,
github_url, resume, recruiter_notes) or be left None for auto-detect.
For github_url, `content` is just the profile URL string.
"""

import io

from src.detect import detect_source_type
from src.extractors import (
    recruiter_csv, ats_json, github_source, linkedin_source,
    resume_text, recruiter_notes,
)
from src.normalize_record import normalize_record
from src.merge import merge_all
from src.projector import project, project_default, MissingRequiredFieldError
from src.validator import validate_default_schema, validate_against_config

_EXTRACTOR_DISPATCH = {
    "recruiter_csv": lambda c: recruiter_csv.extract(io.StringIO(c) if isinstance(c, str) else io.BytesIO(c)),
    "ats_json": lambda c: ats_json.extract(io.StringIO(c) if isinstance(c, str) else io.BytesIO(c)),
    "linkedin": lambda c: linkedin_source.extract(io.StringIO(c) if isinstance(c, str) else io.BytesIO(c)),
    "github_url": lambda c: github_source.extract(c if isinstance(c, str) else c.decode("utf-8")),
    "resume": lambda c: resume_text.extract(io.StringIO(c) if isinstance(c, str) else io.BytesIO(c)),
    "recruiter_notes": lambda c: recruiter_notes.extract(io.StringIO(c) if isinstance(c, str) else io.BytesIO(c)),
}


def run_extraction(inputs):
    """Returns (raw_records: list[dict], run_log: list[str])"""
    raw_records = []
    run_log = []

    for item in inputs:
        filename = item.get("filename", "unknown")
        content = item.get("content", "")
        kind = item.get("kind")

        if not kind:
            sample = content if isinstance(content, str) else content.decode("utf-8", errors="ignore")
            kind = detect_source_type(filename, sample[:2000])

        if kind == "unknown":
            run_log.append(f"SKIP '{filename}': could not detect source type")
            continue

        extractor = _EXTRACTOR_DISPATCH.get(kind)
        if extractor is None:
            run_log.append(f"SKIP '{filename}': unsupported kind '{kind}'")
            continue

        try:
            records = extractor(content)
        except Exception as e:  # noqa: BLE001 - pipeline must never crash on one bad source
            run_log.append(f"ERROR '{filename}' ({kind}): {e!r} -- skipped, treated as empty source")
            records = []

        if not records:
            run_log.append(f"WARN '{filename}' ({kind}): produced 0 usable records")
        else:
            run_log.append(f"OK '{filename}' ({kind}): extracted {len(records)} record(s)")

        raw_records.extend(records)

    return raw_records, run_log


def run_normalization(raw_records):
    normalized = []
    for raw in raw_records:
        norm, prov = normalize_record(raw)
        normalized.append((norm, prov, raw.get("_source", "unknown")))
    return normalized


def run_pipeline(inputs, config=None):
    """Full pipeline. Returns dict:
    {
      "profiles": [ <projected candidate dict>, ... ],
      "run_log": [...],
      "validation": {"valid": bool, "errors": [...]},
    }
    """
    raw_records, run_log = run_extraction(inputs)
    normalized = run_normalization(raw_records)
    merged_profiles = merge_all(normalized)

    output_profiles = []
    all_errors = []

    for profile in merged_profiles:
        ok, errors = validate_default_schema(
            {k: v for k, v in profile.items() if not k.startswith("_")}
        )
        if not ok:
            run_log.append(f"VALIDATION WARN for {profile.get('candidate_id')}: {errors}")

        if config:
            try:
                projected = project(profile, config)
            except MissingRequiredFieldError as e:
                all_errors.append(str(e))
                run_log.append(f"VALIDATION ERROR for {profile.get('candidate_id')}: {e}")
                continue
            cfg_ok, cfg_errors = validate_against_config(projected, config)
            if not cfg_ok:
                all_errors.extend(cfg_errors)
                run_log.append(f"VALIDATION ERROR for {profile.get('candidate_id')}: {cfg_errors}")
                continue
            output_profiles.append(projected)
        else:
            output_profiles.append(project_default(profile))

    return {
        "profiles": output_profiles,
        "run_log": run_log,
        "validation": {"valid": len(all_errors) == 0, "errors": all_errors},
    }
