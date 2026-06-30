"""
Streamlit UI for the Eightfold candidate profile pipeline.

Run with:  streamlit run app.py
"""

import json
import os
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.pipeline import run_pipeline
from src.detect import detect_source_type

st.set_page_config(page_title="Eightfold Profile Builder", layout="wide")

st.title("Candidate Profile Builder")
st.caption(
    "Upload candidate sources from multiple places, merge them into one "
    "canonical profile per candidate, and optionally project a custom output shape."
)

with st.sidebar:
    st.header("1. Source files")
    st.caption("CSV (recruiter export), JSON (ATS blob / LinkedIn export), TXT (resume / recruiter notes)")
    uploaded_files = st.file_uploader(
        "Upload one or more files",
        type=["csv", "json", "txt"],
        accept_multiple_files=True,
    )

    st.header("2. GitHub profiles (optional)")
    github_text = st.text_area(
        "One GitHub profile URL per line",
        placeholder="https://github.com/octocat",
        height=80,
    )

    st.header("3. Output config (optional)")
    use_custom_config = st.checkbox("Use custom output config", value=False)
    config_json_text = ""
    if use_custom_config:
        default_cfg_path = os.path.join("config", "example_config.json")
        default_cfg = ""
        if os.path.exists(default_cfg_path):
            with open(default_cfg_path, "r", encoding="utf-8") as f:
                default_cfg = f.read()
        config_json_text = st.text_area("Config JSON", value=default_cfg, height=260)

    run_clicked = st.button("Run pipeline", type="primary", use_container_width=True)

if run_clicked:
    inputs = []

    for uf in uploaded_files or []:
        raw_bytes = uf.read()
        try:
            content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            content = raw_bytes.decode("utf-8", errors="ignore")
        detected = detect_source_type(uf.name, content[:2000])
        inputs.append({"filename": uf.name, "kind": None, "content": content})
        st.session_state.setdefault("detected_kinds", {})[uf.name] = detected

    for line in (github_text or "").splitlines():
        url = line.strip()
        if url:
            inputs.append({"filename": url, "kind": "github_url", "content": url})

    if not inputs:
        st.warning("Upload at least one source file or provide a GitHub URL.")
        st.stop()

    config = None
    if use_custom_config and config_json_text.strip():
        try:
            config = json.loads(config_json_text)
        except json.JSONDecodeError as e:
            st.error(f"Invalid config JSON: {e}")
            st.stop()

    with st.spinner("Running detect -> extract -> normalize -> merge -> confidence -> project -> validate..."):
        result = run_pipeline(inputs, config=config)

    st.session_state["last_result"] = result

result = st.session_state.get("last_result")

if result:
    profiles = result["profiles"]
    run_log = result["run_log"]
    validation = result["validation"]

    col1, col2, col3 = st.columns(3)
    col1.metric("Candidates produced", len(profiles))
    col2.metric("Sources processed", len(run_log))
    col3.metric("Validation", "PASS" if validation["valid"] else "FAILED")

    tab_profiles, tab_log, tab_json = st.tabs(["Profiles", "Run log", "Raw JSON"])

    with tab_profiles:
        if not profiles:
            st.info("No candidate profiles were produced. Check the run log tab for why.")
        for p in profiles:
            name = p.get("full_name") or p.get("candidate_id")
            conf = p.get("overall_confidence", 0.0)
            with st.expander(f"{name}  —  overall confidence {conf}"):
                left, right = st.columns([2, 1])
                with left:
                    st.json({k: v for k, v in p.items() if k not in ("provenance", "field_confidence")})
                with right:
                    st.markdown("**Field confidence**")
                    fc = p.get("field_confidence", {})
                    if fc:
                        st.dataframe(
                            pd.DataFrame(
                                [{"field": k, "confidence": v} for k, v in fc.items()]
                            ),
                            hide_index=True,
                            use_container_width=True,
                        )
                    st.markdown("**Provenance**")
                    prov = p.get("provenance", [])
                    if prov:
                        st.dataframe(pd.DataFrame(prov), hide_index=True, use_container_width=True)

    with tab_log:
        for line in run_log:
            if line.startswith("ERROR") or line.startswith("VALIDATION ERROR"):
                st.error(line)
            elif line.startswith("WARN") or line.startswith("VALIDATION WARN"):
                st.warning(line)
            elif line.startswith("SKIP"):
                st.info(line)
            else:
                st.success(line)

    with tab_json:
        st.json(profiles)
        st.download_button(
            "Download profiles.json",
            data=json.dumps(profiles, indent=2, default=str),
            file_name="profiles.json",
            mime="application/json",
        )
else:
    st.info("Upload sources in the sidebar and click **Run pipeline** to get started.")
