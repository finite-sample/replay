"""Run the searches in search_protocol.md and save every raw response.

Each query writes one JSON file under lit/search_log/ holding the request and the
records it returned, so screening.csv can be traced back to where each record came
from. Re-running overwrites the log; git keeps the earlier runs.

    python lit/search_literature.py seeds      # resolve seed studies to OpenAlex ids
    python lit/search_literature.py citations  # forward citations of seeds + critiques
    python lit/search_literature.py keywords   # PubMed and OpenAlex keyword queries
    python lit/search_literature.py authors    # Redelmeier's traffic papers
    python lit/search_literature.py records    # merge every log into records.csv

OpenAlex without an API key shares a small daily budget per IP address, so each
step makes as few requests as it can and stops on the first HTTP error.
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

LIT = Path(__file__).resolve().parent
LOG = LIT / "search_log"
OPENALEX = "https://api.openalex.org"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HEADERS = {"User-Agent": "replay-lit-search"}
WORK_FIELDS = "id,doi,display_name,publication_year,primary_location,authorships,type"

# Seeds and critiques by the DOI printed on the article. The album paper is
# resolved by its journal DOI; OpenAlex files the NBER version under it.
SEEDS = {
    "election_day_redelmeier_2008": {"doi": "10.1001/jama.300.13.1518"},
    "tax_day_redelmeier_2012": {"doi": "10.1001/jama.2012.450"},
    "super_bowl_redelmeier_2003": {"doi": "10.1056/nejm200301233480423"},
    "cannabis_420_staples_2018": {"doi": "10.1001/jamainternmed.2017.8298"},
    "halloween_staples_2018": {"doi": "10.1001/jamapediatrics.2018.4052"},
    "full_moon_redelmeier_2017": {"doi": "10.1136/bmj.j5367"},
    "solar_eclipse_redelmeier_2024": {"doi": "10.1001/jamainternmed.2023.5234"},
    "album_release_patel_2026": {"doi": "10.1001/jamanetworkopen.2026.29282"},
    "mass_shooting_patel_2026": {"doi": "10.1001/jamapsychiatry.2026.1912"},
    "clock_change_fritz_2020": {"doi": "10.1016/j.cub.2019.12.045"},
}
CRITIQUES = {
    "zhang_aronow_2016": {"doi": "10.1186/s13104-016-2148-6"},
    "harper_palayew_2019": {"doi": "10.1136/injuryprev-2018-043068"},
}

KEYWORD_TERMS = (
    'holiday OR "control days" OR "control intervals" OR "case-crossover" OR '
    '"same day of the week" OR "comparison days" OR anniversary OR release OR '
    "broadcast OR deadline OR eclipse"
)
PUBMED_QUERY = f'"Fatality Analysis Reporting System"[tiab] AND ({KEYWORD_TERMS})'
OPENALEX_QUERY = f'"Fatality Analysis Reporting System" AND ({KEYWORD_TERMS})'
ECON_QUERY = (
    '("traffic fatalities" OR "fatal crashes" OR "traffic deaths" OR "vehicle crashes")'
    ' AND ("natural experiment" OR "regression discontinuity" OR "event study" OR'
    ' "quasi-experimental")'
)


def get(url, params, tries=4):
    for attempt in range(tries):
        response = requests.get(url, params=params, headers=HEADERS, timeout=60)
        # NCBI returns transient 502s under load; anything else is a real error.
        if response.status_code < 500 or attempt == tries - 1:
            break
        time.sleep(2**attempt)
    response.raise_for_status()
    time.sleep(0.4)
    return response.json()


def save(name, request, records):
    LOG.mkdir(exist_ok=True)
    body = {
        "run_date": date.today().isoformat(),
        "request": request,
        "records": records,
    }
    (LOG / f"{name}.json").write_text(json.dumps(body, indent=1, ensure_ascii=False))
    print(f"{name}: {len(records)} records")


def openalex_all(params, max_pages=5):
    params = {**params, "per_page": 200, "cursor": "*", "select": WORK_FIELDS}
    records = []
    for _ in range(max_pages):
        page = get(f"{OPENALEX}/works", params)
        records += page["results"]
        params["cursor"] = page["meta"].get("next_cursor")
        if not params["cursor"]:
            break
    return records


def resolve(spec):
    return get(f"{OPENALEX}/works/doi:{spec['doi']}", {"select": WORK_FIELDS})


def seeds():
    resolved = {}
    for key, spec in {**SEEDS, **CRITIQUES}.items():
        try:
            resolved[key] = resolve(spec)
        except requests.HTTPError as error:
            resolved[key] = None
            print(f"{key}: {error}")
    save(
        "seeds",
        {**SEEDS, **CRITIQUES},
        [{"key": k, "work": w} for k, w in resolved.items()],
    )


def citations():
    seeds_log = json.loads((LOG / "seeds.json").read_text())
    for entry in seeds_log["records"]:
        if entry["work"] is None:
            continue
        work_id = entry["work"]["id"].rsplit("/", 1)[-1]
        params = {"filter": f"cites:{work_id}"}
        save(f"cites_{entry['key']}", params, openalex_all(params))


def pubmed(query):
    found = get(
        f"{EUTILS}/esearch.fcgi",
        {"db": "pubmed", "term": query, "retmode": "json", "retmax": 1000},
    )["esearchresult"]
    ids = found["idlist"]
    records = []
    for start in range(0, len(ids), 200):
        batch = ids[start : start + 200]
        summary = get(
            f"{EUTILS}/esummary.fcgi",
            {"db": "pubmed", "id": ",".join(batch), "retmode": "json"},
        )["result"]
        records += [summary[i] for i in batch]
    return records


def keywords():
    save("pubmed_keywords", {"term": PUBMED_QUERY}, pubmed(PUBMED_QUERY))
    # The keyword query found 7 records, too few to trust, so every PubMed record
    # that mentions FARS is screened too (protocol change of 2026-12-04).
    broad = '"Fatality Analysis Reporting System"'
    save("pubmed_fars", {"term": broad}, pubmed(broad))
    params = {"filter": f"title_and_abstract.search:{OPENALEX_QUERY}"}
    save("openalex_keywords", params, openalex_all(params))
    # Economics abstracts rarely name FARS (Smith 2016 was missed), so search the
    # design words economists use instead (protocol change of 2026-12-04).
    params = {"filter": f"title_and_abstract.search:{ECON_QUERY}"}
    save("openalex_econ", params, openalex_all(params))


def authors():
    found = get(
        f"{OPENALEX}/authors", {"search": "Donald A. Redelmeier", "per_page": 3}
    )
    author = found["results"][0]
    params = {
        "filter": f"authorships.author.id:{author['id'].rsplit('/', 1)[-1]},"
        "title_and_abstract.search:traffic OR crash OR crashes OR driving OR driver"
    }
    save(
        "redelmeier_traffic",
        {"author": author["display_name"], **params},
        openalex_all(params),
    )


def openalex_row(work, source):
    location = work.get("primary_location") or {}
    venue = (location.get("source") or {}).get("display_name")
    names = [a["author"]["display_name"] for a in work.get("authorships") or []]
    return {
        "title": work.get("display_name"),
        "year": work.get("publication_year"),
        "authors": "; ".join(names),
        "venue": venue,
        "doi": (work.get("doi") or "").replace("https://doi.org/", "").lower() or None,
        "pmid": None,
        "openalex_id": work["id"].rsplit("/", 1)[-1],
        "found_by": source,
    }


def pubmed_row(record, source):
    doi = next(
        (i["value"] for i in record.get("articleids", []) if i["idtype"] == "doi"), None
    )
    return {
        "title": record.get("title"),
        "year": int(record["pubdate"][:4]) if record.get("pubdate") else None,
        "authors": "; ".join(a["name"] for a in record.get("authors", [])),
        "venue": record.get("fulljournalname"),
        "doi": doi.lower() if doi else None,
        "pmid": record.get("uid"),
        "openalex_id": None,
        "found_by": source,
    }


def records():
    """One row per distinct record, listing every query that found it."""
    rows = []
    for path in sorted(LOG.glob("*.json")):
        log = json.loads(path.read_text())
        for record in log["records"]:
            if path.stem == "seeds":
                if record["work"]:
                    rows.append(openalex_row(record["work"], f"seed:{record['key']}"))
            elif path.stem.startswith("pubmed"):
                rows.append(pubmed_row(record, path.stem))
            else:
                rows.append(openalex_row(record, path.stem))
    table = pd.DataFrame(rows)
    table["match_key"] = table["doi"].fillna(
        table["title"].str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    )
    merged = (
        table.groupby("match_key", sort=False)
        .agg(
            {
                "title": "first",
                "year": "first",
                "authors": "first",
                "venue": "first",
                "doi": "first",
                "pmid": "first",
                "openalex_id": "first",
                "found_by": lambda s: "; ".join(sorted(set(s))),
            }
        )
        .reset_index(drop=True)
        .sort_values(by=["year", "title"])
    )
    merged.to_csv(LIT / "records.csv", index=False)
    print(f"records.csv: {len(merged)} distinct records from {len(table)} hits")


if __name__ == "__main__":
    steps = {f.__name__: f for f in (seeds, citations, keywords, authors, records)}
    for step in sys.argv[1:] or steps:
        steps[step]()
