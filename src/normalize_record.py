"""
Turn one raw extractor record into normalized canonical-field values,
plus a provenance entry for every field we managed to populate.

This stage knows about *all* possible raw keys we might see across
extractors and maps/normalizes them into our fixed internal shape. It
deliberately never raises -- a malformed value just doesn't get
normalized and is dropped (None), so a single bad field can't crash
the whole record.
"""

from src.normalize import (
    normalize_phone, normalize_date_to_yyyymm, normalize_skill,
    normalize_country, normalize_email,
)


def normalize_record(raw):
    """raw: dict from an extractor (has '_source').
    Returns (normalized: dict, provenance: list[dict])
    """
    source = raw.get("_source", "unknown")
    provenance = []
    norm = {}

    def add(field, value, method):
        if value is None or value == [] or value == "":
            return
        norm[field] = value
        provenance.append({"field": field, "source": source, "method": method})

    # --- identity ---
    if raw.get("full_name"):
        add("full_name", str(raw["full_name"]).strip(), "direct")

    email = normalize_email(raw.get("email"))
    if email:
        add("emails", [email], "regex+normalize")

    phone = normalize_phone(raw.get("phone"))
    if phone:
        add("phones", [phone], "phonenumbers:E164")

    # --- location ---
    city = raw.get("city")
    country_raw = raw.get("country") or raw.get("location_raw")
    if city or country_raw:
        loc = {"city": city, "region": None, "country": normalize_country(country_raw)}
        add("location", loc, "direct+iso3166")

    # --- links ---
    links = {}
    if raw.get("github_url"):
        links["github"] = raw["github_url"]
    if raw.get("linkedin_url"):
        links["linkedin"] = raw["linkedin_url"]
    if links:
        add("links", links, "direct")

    # --- headline ---
    if raw.get("headline"):
        add("headline", str(raw["headline"]).strip(), "direct")
    elif raw.get("title"):
        add("headline", str(raw["title"]).strip(), "direct")

    # --- skills ---
    raw_skills = raw.get("skills")
    if isinstance(raw_skills, list) and raw_skills:
        canon_skills = sorted({normalize_skill(s) for s in raw_skills if normalize_skill(s)})
        if canon_skills:
            add("skills", canon_skills, "canonical_map")

    # --- experience ---
    raw_exp = raw.get("experience")
    if isinstance(raw_exp, list) and raw_exp:
        exp_out = []
        for item in raw_exp:
            if not isinstance(item, dict):
                continue
            exp_out.append({
                "company": item.get("company") or item.get("employer"),
                "title": item.get("title") or item.get("role"),
                "start": normalize_date_to_yyyymm(item.get("start")),
                "end": normalize_date_to_yyyymm(item.get("end")),
                "summary": item.get("summary"),
            })
        if exp_out:
            add("experience", exp_out, "structured_map+date_normalize")
    elif raw.get("current_company") or raw.get("title"):
        exp_out = [{
            "company": raw.get("current_company"),
            "title": raw.get("title"),
            "start": None,
            "end": "PRESENT",
            "summary": None,
        }]
        add("experience", exp_out, "inferred_current_role")

    # --- education ---
    raw_edu = raw.get("education")
    if isinstance(raw_edu, list) and raw_edu:
        edu_out = []
        for item in raw_edu:
            if not isinstance(item, dict):
                continue
            edu_out.append({
                "institution": item.get("institution") or item.get("school"),
                "degree": item.get("degree"),
                "field": item.get("field"),
                "end_year": item.get("end_year") or item.get("year"),
            })
        if edu_out:
            add("education", edu_out, "structured_map")

    return norm, provenance
