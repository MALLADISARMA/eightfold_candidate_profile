import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.pipeline import run_pipeline
from src.normalize import normalize_phone, normalize_date_to_yyyymm, normalize_skill


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_inputs")


def test_normalize_phone():
    assert normalize_phone("(415) 555-2671") == "+14155552671"
    assert normalize_phone("not a phone") is None


def test_normalize_date():
    assert normalize_date_to_yyyymm("2021-03") == "2021-03"
    assert normalize_date_to_yyyymm("Present") == "PRESENT"
    assert normalize_date_to_yyyymm("garbage") is None


def test_normalize_skill():
    assert normalize_skill("js") == "JavaScript"
    assert normalize_skill("Rust") == "Rust"


def test_pipeline_default_schema_merges_jane_across_sources():
    inputs = [
        {"filename": "recruiter_export.csv", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "recruiter_export.csv"))},
        {"filename": "ats_blob.json", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "ats_blob.json"))},
        {"filename": "resume_jane.txt", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "resume_jane.txt"))},
    ]
    result = run_pipeline(inputs, config=None)
    assert result["validation"]["valid"] is True

    jane = next(p for p in result["profiles"] if p.get("full_name") == "Jane Doe")
    assert "jane.doe@example.com" in jane["emails"]
    assert "+14155552671" in jane["phones"]
    assert "Python" in jane["skills"]
    assert jane["overall_confidence"] > 0
    assert len(jane["provenance"]) > 0


def test_pipeline_custom_config_projection():
    inputs = [
        {"filename": "recruiter_export.csv", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "recruiter_export.csv"))},
        {"filename": "ats_blob.json", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "ats_blob.json"))},
    ]
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "example_config.json")
    with open(config_path) as f:
        config = json.load(f)

    result = run_pipeline(inputs, config=config)
    assert result["validation"]["valid"] is True
    jane = next(p for p in result["profiles"] if p.get("full_name") == "Jane Doe")
    assert jane["primary_email"] == "jane.doe@example.com"
    assert jane["phone"].startswith("+1")
    assert "skills" not in jane or isinstance(jane["skills"], list)


def test_pipeline_degrades_gracefully_on_garbage_json():
    inputs = [
        {"filename": "garbage_source.json", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "garbage_source.json"))},
    ]
    result = run_pipeline(inputs, config=None)
    # Must not raise; must just produce zero profiles from the bad file.
    assert result["profiles"] == []
    assert any("ERROR" in line or "WARN" in line for line in result["run_log"])


def test_pipeline_handles_missing_source_type_entirely():
    # No structured source at all -- only an unstructured one.
    inputs = [
        {"filename": "resume_jane.txt", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "resume_jane.txt"))},
    ]
    result = run_pipeline(inputs, config=None)
    assert len(result["profiles"]) == 1
    assert result["profiles"][0]["full_name"] == "Jane Doe"


def test_conflicting_values_recorded_not_silently_dropped():
    inputs = [
        {"filename": "recruiter_export.csv", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "recruiter_export.csv"))},
        {"filename": "ats_blob.json", "kind": None, "content": _read(os.path.join(SAMPLE_DIR, "ats_blob.json"))},
    ]
    result = run_pipeline(inputs, config=None)
    jane = next(p for p in result["profiles"] if p.get("full_name") == "Jane Doe")
    # title differs slightly between CSV ("Senior Backend Engineer") and
    # ATS ("Sr. Backend Engineer") via headline/experience -- provenance
    # must show more than one source contributed.
    sources_seen = {p["source"] for p in jane["provenance"]}
    assert len(sources_seen) >= 2
