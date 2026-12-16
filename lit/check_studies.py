"""Check studies/*/study.yaml against lit/screening.csv and against the papers.

Two kinds of check:

* structure, which needs only the repository: every included or boundary study in
  screening.csv has a folder, every folder is in screening.csv, every coded field has
  the keys it needs, and every version names a paper file;
* quotes, which needs the papers in lit/papers/ (git-ignored, third-party copyright):
  every quote must occur in the text of the version it cites. A quote that cannot be
  checked because its paper is absent is reported, not passed.

    python lit/check_studies.py           # both; exits 1 on any failure
    python lit/check_studies.py --strict  # also fails when a paper is absent
"""

import re
import subprocess
import sys
from functools import cache
from html import unescape
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
LIT = ROOT / "lit"
PAPERS = LIT / "papers"
STUDIES = ROOT / "studies"

STATUS = {"unchecked", "confirmed", "mismatch", "unverifiable", "not_reported"}
CODED = {"value", "status"}
REQUIRED_DESIGN = [
    "outcome",
    "population",
    "years",
    "n_events",
    "event_window",
    "control_windows",
    "estimator",
    "inference",
]
REQUIRED_RESULT = ["estimate", "claim"]


def screened_keys():
    screening = pd.read_csv(LIT / "screening.csv")
    kept = screening[screening["decision"].isin(["included", "boundary"])]
    return set(kept["study_key"].dropna())


def coded_fields(study):
    """Yield (path, field) for every coded value in a study."""
    for section in ("design", "result"):
        for name, field in (study.get(section) or {}).items():
            yield f"{section}.{name}", field


def check_structure(folder, study, keys):
    problems = []
    if study.get("key") != folder.name:
        problems.append(f"key {study.get('key')!r} does not match folder")
    if folder.name not in keys:
        problems.append("not an included or boundary study in screening.csv")
    versions = {v["id"]: v for v in study.get("versions") or []}
    if not versions:
        problems.append("no versions")
    for version in versions.values():
        if not version.get("file"):
            problems.append(f"version {version['id']} names no paper file")
    for name in REQUIRED_DESIGN:
        if name not in (study.get("design") or {}):
            problems.append(f"design.{name} missing")
    for name in REQUIRED_RESULT:
        if name not in (study.get("result") or {}):
            problems.append(f"result.{name} missing")
    for path, field in coded_fields(study):
        if not isinstance(field, dict) or not CODED <= field.keys():
            problems.append(f"{path} lacks value or status")
            continue
        if field["status"] not in STATUS:
            problems.append(f"{path} status {field['status']!r} unknown")
        if field["status"] == "not_reported":
            if field["value"] is not None or not field.get("note"):
                problems.append(f"{path} not_reported needs value null and a note")
            continue
        if field["status"] == "unchecked" and field["value"] is None:
            # Not yet coded: the paper has not been read for this field.
            continue
        if not field.get("quote") or not field.get("source"):
            problems.append(f"{path} needs a quote and a source")
        if field.get("version") not in versions:
            problems.append(f"{path} cites unknown version {field.get('version')!r}")
    return problems


@cache
def paper_text(file_name):
    path = PAPERS / file_name
    if not path.exists():
        return None
    if path.suffix == ".pdf":
        text = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    else:
        text = unescape(re.sub(r"<[^>]+>", " ", path.read_text(errors="replace")))
    return normalize(text)


def normalize(text):
    """Make a quote and a page comparable despite layout, ligatures and dashes."""
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    text = re.sub(r"[‐-―−]", "-", text)
    text = re.sub(r"[‘’‚′]", "'", text)
    text = re.sub(r"[“”„″]", '"', text)
    text = re.sub(r"-\s*\n\s*", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def check_quotes(study):
    failures, absent = [], []
    versions = {v["id"]: v for v in study.get("versions") or []}
    for path, field in coded_fields(study):
        if not isinstance(field, dict) or not field.get("quote"):
            continue
        version = versions.get(field.get("version"))
        if version is None:
            continue
        text = paper_text(version["file"])
        if text is None:
            absent.append(f"{path} ({version['file']} absent)")
        elif normalize(field["quote"]) not in text:
            failures.append(f"{path} quote not found in {version['file']}")
    return failures, absent


def main(strict=False):
    keys = screened_keys()
    folders = sorted(p for p in STUDIES.iterdir() if p.is_dir())
    failed = False
    for key in sorted(keys - {f.name for f in folders}):
        print(f"{key}: in screening.csv but has no folder")
        failed = True
    for folder in folders:
        study = yaml.safe_load((folder / "study.yaml").read_text())
        problems = check_structure(folder, study, keys)
        failures, absent = check_quotes(study)
        for line in problems + failures:
            print(f"{folder.name}: {line}")
        for line in absent:
            print(f"{folder.name}: unverifiable, {line}")
        failed |= bool(problems or failures or (strict and absent))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(strict="--strict" in sys.argv))
