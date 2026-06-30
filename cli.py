#!/usr/bin/env python3
"""
CLI for the Eightfold candidate profile pipeline.

Usage:
    python cli.py --inputs sample_inputs/ --out output/profiles.json
    python cli.py --inputs sample_inputs/ --config config/example_config.json --out output/profiles_custom.json
    python cli.py --inputs sample_inputs/ --github https://github.com/octocat --out output/profiles.json

Any file in --inputs whose extension is .csv/.json/.txt is auto-detected
(recruiter CSV, ATS JSON / LinkedIn JSON, resume / recruiter notes text).
GitHub profile URLs aren't files, so pass them with --github (repeatable).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.pipeline import run_pipeline


def load_inputs(input_dir, github_urls):
    inputs = []
    if input_dir and os.path.isdir(input_dir):
        for fname in sorted(os.listdir(input_dir)):
            fpath = os.path.join(input_dir, fname)
            if not os.path.isfile(fpath):
                continue
            if not fname.lower().endswith((".csv", ".json", ".txt")):
                continue
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            inputs.append({"filename": fname, "kind": None, "content": content})

    for url in github_urls or []:
        inputs.append({"filename": url, "kind": "github_url", "content": url})

    return inputs


def main():
    parser = argparse.ArgumentParser(description="Eightfold candidate profile builder")
    parser.add_argument("--inputs", required=True, help="Directory of source files (csv/json/txt)")
    parser.add_argument("--github", action="append", default=[], help="GitHub profile URL (repeatable)")
    parser.add_argument("--config", default=None, help="Path to runtime output config JSON")
    parser.add_argument("--out", default="output/profiles.json", help="Output JSON path")
    args = parser.parse_args()

    inputs = load_inputs(args.inputs, args.github)
    if not inputs:
        print(f"No usable input files found in '{args.inputs}' (and no --github URLs given).")
        sys.exit(1)

    config = None
    if args.config:
        with open(args.config, "r", encoding="utf-8") as f:
            config = json.load(f)

    result = run_pipeline(inputs, config=config)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result["profiles"], f, indent=2, default=str)

    print("\n".join(result["run_log"]))
    print(f"\nWrote {len(result['profiles'])} profile(s) to {args.out}")
    if not result["validation"]["valid"]:
        print("VALIDATION ERRORS:")
        for e in result["validation"]["errors"]:
            print(f"  - {e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
