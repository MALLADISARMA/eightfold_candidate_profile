# Eightfold Candidate Profile Builder

Merges messy candidate data from multiple recruiting sources into one
clean, canonical, deduplicated profile per candidate — with full
provenance (where every value came from) and per-field confidence.

## Pipeline

```
detect → extract → normalize → merge → confidence → project → validate
```

- **detect** (`src/detect.py`) — figures out which extractor a file needs from its extension + a content sniff (e.g. disambiguating ATS JSON vs a LinkedIn JSON export by key shape).
- **extract** (`src/extractors/*.py`) — one extractor per source, each tolerant of missing/malformed input (returns `[]` instead of crashing).
- **normalize** (`src/normalize.py`, `src/normalize_record.py`) — phones → E.164, dates → `YYYY-MM`, skills → a canonical skill name, countries → ISO-3166 alpha-2.
- **merge** (`src/merge.py`) — clusters records into candidates (match key: lowercased email, falling back to lowercased full name), unions list fields, picks a winner for single-value fields by source-reliability weight, concatenates+dedupes experience/education.
- **confidence** (`src/confidence.py`) — per-field confidence from source reliability, multi-source agreement (bonus), and conflicting values (penalty). `overall_confidence` is the mean of populated field confidences.
- **project** (`src/projector.py`) — applies the optional runtime config (field selection, renaming via `from`, per-field normalization, `on_missing` policy) without touching the internal canonical record.
- **validate** (`src/validator.py`) — checks the default schema shape, and checks required fields against the config when `on_missing: "error"`.

Orchestrated end-to-end in `src/pipeline.py` (`run_pipeline`).

## Source types covered

| Group | Source | Extractor |
|---|---|---|
| Structured | Recruiter CSV export | `extractors/recruiter_csv.py` |
| Structured | ATS JSON blob (mismatched field names) | `extractors/ats_json.py` |
| Unstructured | GitHub profile URL (public REST API) | `extractors/github_source.py` |
| Unstructured | LinkedIn profile (JSON export — see note below) | `extractors/linkedin_source.py` |
| Unstructured | Resume (.txt) | `extractors/resume_text.py` |
| Unstructured | Recruiter notes (.txt) | `extractors/recruiter_notes.py` |

> **Scope note — LinkedIn & resumes:** LinkedIn has no public,
> unauthenticated scraping API (scraping it violates their ToS), so the
> LinkedIn extractor accepts an already-exported JSON snapshot of a
> profile rather than a live URL. Resumes are accepted as `.txt` —
> binary PDF/DOCX text extraction was explicitly descoped to keep focus
> on the merge/normalize/confidence engine (per project instructions,
> PDF/PPTX handling isn't required here). Swapping in a PDF-to-text step
> ahead of `resume_text.extract()` would be a small, isolated change.

## Setup

```bash
cd eightfold-profile-builder
python3 -m venv .venv && source .venv/bin/activate     # optional but recommended
pip install -r requirements.txt
```

## Run — CLI

```bash
# Default canonical schema, all sample inputs
python cli.py --inputs sample_inputs --out output/profiles_default.json

# With a custom runtime config (selection/rename/normalize/on_missing)
python cli.py --inputs sample_inputs --config config/example_config.json --out output/profiles_custom.json

# Include a live GitHub profile too
python cli.py --inputs sample_inputs --github https://github.com/octocat --out output/profiles.json
```

The CLI auto-detects every `.csv` / `.json` / `.txt` file in `--inputs`.
GitHub profile URLs aren't files, so pass them with `--github` (repeatable).

## Run — Streamlit UI

```bash
streamlit run app.py
```

Upload source files in the sidebar, optionally paste GitHub URLs and/or
a custom output config, click **Run pipeline**. Tabs show merged
profiles (expandable, with per-field confidence + provenance tables),
the run log (color-coded OK/WARN/ERROR/SKIP), and the raw JSON with a
download button.

## Run tests

```bash
pytest tests/ -v
```

8 tests covering: phone/date/skill normalization, end-to-end merge
across 3 sources for one candidate, custom-config projection, graceful
degradation on malformed JSON, a candidate with only one (unstructured)
source, and a conflict-recording check (provenance shows >1 contributing
source even when values diverge slightly).

## Runtime config format

See `config/example_config.json`. Each entry in `fields` is:

```json
{ "path": "primary_email", "from": "emails[0]", "type": "string", "required": true, "normalize": "E164" }
```

- `path` — the key name in the projected output.
- `from` — dotted/bracket path into the internal canonical profile (defaults to `path` if omitted).
- `normalize` — `"E164"` (phones) or `"canonical"` (skills) re-applied at projection time.
- `include_confidence` (top-level) — attach `provenance`, `overall_confidence`, `field_confidence` to every record.
- `on_missing` (top-level) — `"null"` (default — required-but-missing fields are set to `null`), `"omit"` (drop the key), or `"error"` (raise/skip that candidate and surface a validation error).

## Match / merge policy

Candidates are clustered by **exact lowercased email**, falling back to
**exact lowercased full name** when no source supplied an email for that
person. This is a deliberate, simple, fully-explainable policy rather
than fuzzy/ML matching — documented here as a scope decision, not an
oversight. Single-value fields (name, headline, location) pick a winner
by source-reliability weight (`schema.SOURCE_WEIGHTS`); when sources
disagree, the conflict is still recorded in `provenance` and lowers that
field's confidence rather than being silently dropped.

## Edge cases handled

1. **Garbage/invalid JSON file** (`sample_inputs/garbage_source.json`) — caught and logged as `WARN`, contributes 0 records, doesn't crash the run.
2. **A candidate present in only one (unstructured) source** — e.g. `resume_jane.txt` alone still produces a valid, lower-confidence profile.
3. **Missing structured fields in a CSV row** (e.g. Maria's row has no email) — that field is simply absent from that row's contribution; other sources (ATS JSON, LinkedIn) supply it during merge.
4. **Conflicting field values across sources** (slightly different job titles between CSV and ATS) — winner is chosen by source weight, conflict is recorded in `provenance`, and confidence is reduced rather than hiding the disagreement.
5. **Required field missing under `on_missing: "error"`** — that single candidate is skipped and surfaced in `validation.errors`/run log; it does not crash the rest of the batch.

## Known limitations / deliberately left out (time-boxed scope)

- No PDF/DOCX resume parsing (text-only `.txt`, per current requirements).
- No fuzzy/ML-based identity resolution — exact email/name match only, which can under-merge a candidate with a typo'd email across sources (documented above, not silently "fixed" with a guess).
- LinkedIn requires a pre-exported JSON snapshot rather than a live URL fetch (ToS constraint, not a technical gap).
- No persistence layer / database — output is a JSON file per run; wiring `output_profiles` into a datastore would be a thin addition to `cli.py`/`app.py`.

## File structure

```
eightfold-profile-builder/
├── app.py                      # Streamlit UI
├── cli.py                      # CLI entry point
├── requirements.txt
├── README.md
├── config/
│   └── example_config.json     # sample runtime output config
├── sample_inputs/              # sample files for all source types + 2 edge cases
├── src/
│   ├── schema.py                # canonical schema + source weights
│   ├── detect.py                # source-type detection
│   ├── normalize.py             # phone/date/skill/country/email normalizers
│   ├── normalize_record.py      # raw extractor dict -> normalized fields + provenance
│   ├── merge.py                  # clustering + field-level merge + provenance
│   ├── confidence.py             # confidence scoring policy
│   ├── projector.py              # runtime-config-driven output projection
│   ├── validator.py              # output validation
│   ├── pipeline.py               # orchestrates the whole pipeline
│   └── extractors/
│       ├── recruiter_csv.py
│       ├── ats_json.py
│       ├── github_source.py
│       ├── linkedin_source.py
│       ├── resume_text.py
│       └── recruiter_notes.py
├── tests/
│   └── test_pipeline.py
└── output/                      # generated JSON lands here
```
