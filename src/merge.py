"""
Merge engine.

Match key policy (in order of precedence):
1. Exact lowercased email match.
2. Exact lowercased full_name match (fallback when no email is present
   anywhere for that candidate cluster).

This is a deliberate, explainable, simple policy -- documented as a
scope decision rather than a fuzzy-matching ML model (see README).

For "list-shaped" fields (emails, phones, skills, links.other) we union
across sources. For "single-value" fields (full_name, headline,
location, years_experience) we pick a winner using the highest source
weight, recording a conflict if other sources disagreed.
For "block" fields (experience, education) we concatenate and de-dupe
by (company,title,start) / (institution,degree) signature.
"""

import hashlib
from collections import defaultdict

from src.schema import empty_profile
from src.confidence import score_field, base_weight

LIST_FIELDS = {"emails", "phones", "skills"}
SINGLE_FIELDS = {"full_name", "headline", "location", "years_experience"}
BLOCK_FIELDS = {"experience", "education"}


def _match_key(normalized, raw_source):
    emails = normalized.get("emails")
    if emails:
        return ("email", emails[0].lower())
    name = normalized.get("full_name")
    if name:
        return ("name", name.strip().lower())
    return ("source_anon", raw_source + "::" + str(id(normalized)))


def cluster_records(normalized_records):
    """normalized_records: list of (normalized_dict, provenance_list, source).
    Returns dict[match_key] -> list of (normalized_dict, provenance_list, source)
    Two-pass: first pass groups by email; any name-only record with a name
    that matches an existing email-cluster's full_name gets folded in.
    """
    clusters = defaultdict(list)

    for normalized, prov, source in normalized_records:
        key = _match_key(normalized, source)
        clusters[key].append((normalized, prov, source))

    # Fold name-only clusters into an email cluster if names match.
    email_clusters = {k: v for k, v in clusters.items() if k[0] == "email"}
    name_to_email_key = {}
    for key, items in email_clusters.items():
        for normalized, _, _ in items:
            nm = normalized.get("full_name")
            if nm:
                name_to_email_key[nm.strip().lower()] = key

    merged_clusters = defaultdict(list)
    for key, items in clusters.items():
        if key[0] == "name" and key[1] in name_to_email_key:
            merged_clusters[name_to_email_key[key[1]]].extend(items)
        else:
            merged_clusters[key].extend(items)

    return merged_clusters


def _gen_candidate_id(key):
    h = hashlib.sha1(f"{key[0]}:{key[1]}".encode("utf-8")).hexdigest()[:12]
    return f"cand_{h}"


def _dedupe_block(items, sig_fields):
    seen = set()
    out = []
    for item in items:
        sig = tuple(item.get(f) for f in sig_fields)
        if sig in seen:
            continue
        seen.add(sig)
        out.append(item)
    return out


def merge_cluster(key, items):
    """items: list of (normalized_dict, provenance_list, source)"""
    profile = empty_profile()
    profile["candidate_id"] = _gen_candidate_id(key)
    profile["provenance"] = []

    field_confidences = {}

    # --- list fields: union ---
    for field in LIST_FIELDS:
        union = []
        contributing_sources = []
        for normalized, prov, source in items:
            vals = normalized.get(field)
            if vals:
                for v in vals:
                    if v not in union:
                        union.append(v)
                contributing_sources.append(source)
        if union:
            profile[field] = union
            winner_source = max(contributing_sources, key=base_weight) if contributing_sources else "unknown"
            field_confidences[field] = score_field(winner_source, len(set(contributing_sources)), False)
            for source in set(contributing_sources):
                profile["provenance"].append({"field": field, "source": source, "method": "union"})

    # --- links: merge dict ---
    links_merged = {"linkedin": None, "github": None, "portfolio": None, "other": []}
    link_sources = []
    for normalized, prov, source in items:
        links = normalized.get("links")
        if links:
            link_sources.append(source)
            for k in ("linkedin", "github", "portfolio"):
                if links.get(k) and not links_merged[k]:
                    links_merged[k] = links[k]
    if any(links_merged[k] for k in ("linkedin", "github", "portfolio")):
        profile["links"] = links_merged
        for source in set(link_sources):
            profile["provenance"].append({"field": "links", "source": source, "method": "union"})
        field_confidences["links"] = score_field(
            max(link_sources, key=base_weight) if link_sources else "unknown",
            len(set(link_sources)), False,
        )

    # --- single-value fields: pick winner by source weight, detect conflict ---
    for field in SINGLE_FIELDS:
        candidates_for_field = []  # (value, source)
        for normalized, prov, source in items:
            val = normalized.get(field)
            if val:
                candidates_for_field.append((val, source))
        if not candidates_for_field:
            continue
        candidates_for_field.sort(key=lambda x: base_weight(x[1]), reverse=True)
        winner_value, winner_source = candidates_for_field[0]
        distinct_values = {str(v) for v, _ in candidates_for_field}
        had_conflict = len(distinct_values) > 1
        profile[field] = winner_value
        agreeing = sum(1 for v, _ in candidates_for_field if str(v) == str(winner_value))
        field_confidences[field] = score_field(winner_source, agreeing, had_conflict)
        for v, source in candidates_for_field:
            profile["provenance"].append({
                "field": field, "source": source,
                "method": "winner" if v == winner_value else "conflicting_discarded",
            })

    # --- block fields: concat + dedupe ---
    block_sig = {"experience": ("company", "title", "start"), "education": ("institution", "degree", "end_year")}
    for field in BLOCK_FIELDS:
        all_items = []
        contributing_sources = []
        for normalized, prov, source in items:
            vals = normalized.get(field)
            if vals:
                all_items.extend(vals)
                contributing_sources.append(source)
        if all_items:
            deduped = _dedupe_block(all_items, block_sig[field])
            profile[field] = deduped
            winner_source = max(contributing_sources, key=base_weight) if contributing_sources else "unknown"
            field_confidences[field] = score_field(winner_source, len(set(contributing_sources)), False)
            for source in set(contributing_sources):
                profile["provenance"].append({"field": field, "source": source, "method": "concat+dedupe"})

    profile["provenance"].append({"field": "candidate_id", "source": "system", "method": "hash(match_key)"})

    if field_confidences:
        profile["overall_confidence"] = round(sum(field_confidences.values()) / len(field_confidences), 3)
    else:
        profile["overall_confidence"] = 0.0

    profile["_field_confidences"] = field_confidences  # internal, used by projector
    return profile


def merge_all(normalized_records):
    clusters = cluster_records(normalized_records)
    return [merge_cluster(key, items) for key, items in clusters.items()]
