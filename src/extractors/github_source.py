"""
Extractor: GitHub profile URL (unstructured source via public REST API).

Given a GitHub profile URL (e.g. https://github.com/octocat) we call the
public REST API to pull name, bio, repos and languages. No auth token is
required for low-volume public reads; if GitHub is unreachable or the
user doesn't exist, we degrade to an empty record rather than crashing.
"""

import re
import requests

SOURCE_NAME = "github"
_API = "https://api.github.com"


def _username_from_url(url):
    m = re.search(r"github\.com/([A-Za-z0-9-]+)", url)
    return m.group(1) if m else None


def extract(profile_url, timeout=8):
    username = _username_from_url(profile_url) if profile_url else None
    if not username:
        return []

    headers = {"Accept": "application/vnd.github+json"}
    try:
        user_resp = requests.get(f"{_API}/users/{username}", headers=headers, timeout=timeout)
        if user_resp.status_code != 200:
            return []
        user = user_resp.json()

        repos_resp = requests.get(
            f"{_API}/users/{username}/repos",
            headers=headers,
            params={"per_page": 100, "sort": "updated"},
            timeout=timeout,
        )
        repos = repos_resp.json() if repos_resp.status_code == 200 else []
        if not isinstance(repos, list):
            repos = []

        languages = sorted({
            r.get("language") for r in repos if isinstance(r, dict) and r.get("language")
        })

        record = {
            "_source": SOURCE_NAME,
            "full_name": user.get("name"),
            "headline": user.get("bio"),
            "current_company": user.get("company"),
            "location_raw": user.get("location"),
            "github_url": user.get("html_url"),
            "repos": [r.get("name") for r in repos if isinstance(r, dict)][:25],
            "skills": languages,
        }
        # Without a name, GitHub gives us nothing to match a candidate on.
        if not record["full_name"]:
            return []
        return [record]
    except requests.RequestException:
        return []
