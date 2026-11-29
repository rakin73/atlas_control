"""Validate the QA -> Prod promotion route from GitHub's PR event metadata."""
import json
import os
from pathlib import Path


def validate(event):
    pr = event["pull_request"]
    target = pr["base"]["ref"]
    if target not in ("QA", "Prod"):
        raise ValueError("PRs must target QA; master is retired. Promote QA to Prod.")
    head = pr["head"]
    if target == "Prod":
        if head["ref"] != "QA" or (head.get("repo") or {}).get("full_name") != pr["base"]["repo"]["full_name"]:
            raise ValueError("Prod accepts only the QA branch from this repository.")
    return target


if __name__ == "__main__":
    try:
        validate(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
    except (KeyError, ValueError) as error:
        raise SystemExit(f"PR route rejected: {error}")
    print("PR route accepted.")
