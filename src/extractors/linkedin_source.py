"""
Extractor: LinkedIn profile (unstructured source).

LinkedIn has no public, unauthenticated scraping API (scraping LinkedIn
violates their ToS), so this extractor deliberately accepts a JSON file
that represents an already-exported/authorized profile snapshot, with
fields: name, headline, experience, education. This is a documented,
deliberate scope decision -- see README "What we left out".

Input can be a dict (already loaded), a path to a .json file, or a
file-like object containing JSON.
"""

import json

SOURCE_NAME = "linkedin"


def extract(file_bytes_or_path_or_dict):
    if isinstance(file_bytes_or_path_or_dict, dict):
        data = file_bytes_or_path_or_dict
    else:
        if hasattr(file_bytes_or_path_or_dict, "read"):
            content = file_bytes_or_path_or_dict.read()
            if isinstance(content, bytes):
                content = content.decode("utf-8", errors="ignore")
        else:
            with open(file_bytes_or_path_or_dict, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        try:
            data = json.loads(content)
        except Exception:
            return []

    if not isinstance(data, dict):
        return []

    name = data.get("name") or data.get("full_name")
    if not name:
        return []

    record = {
        "_source": SOURCE_NAME,
        "full_name": name,
        "headline": data.get("headline"),
        "experience": data.get("experience", []),
        "education": data.get("education", []),
        "linkedin_url": data.get("profile_url") or data.get("url"),
    }
    return [record]
