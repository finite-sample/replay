"""The study frame: structure of the coded studies, and the quote check itself."""

import csv

import pytest
import yaml

from lit import check_studies as cs


def _study(quote):
    return {
        "key": "toy_2020",
        "versions": [{"id": "v1", "file": "toy.html"}],
        "design": {
            "outcome": {
                "value": "deaths",
                "status": "confirmed",
                "version": "v1",
                "source": "Methods",
                "quote": quote,
            }
        },
    }


@pytest.fixture
def papers(tmp_path, monkeypatch):
    (tmp_path / "toy.html").write_text(
        "<p>We counted pedestrian\n fatalities between 5&nbsp;pm and "
        "11:59 pm on October 31 — the &ldquo;event&rdquo;.</p>"
    )
    monkeypatch.setattr(cs, "PAPERS", tmp_path)
    cs.paper_text.cache_clear()
    yield tmp_path
    cs.paper_text.cache_clear()


def test_quote_found_across_line_breaks_and_entities(papers):
    failures, absent = cs.check_quotes(
        _study("pedestrian fatalities between 5 pm and 11:59 pm on October 31")
    )
    assert failures == [] and absent == []


def test_altered_quote_fails(papers):
    failures, _ = cs.check_quotes(
        _study("pedestrian fatalities between 6 pm and 11:59 pm on October 31")
    )
    assert failures == ["design.outcome quote not found in toy.html"]


def test_absent_paper_is_reported_not_passed(papers):
    study = _study("anything")
    study["versions"][0]["file"] = "missing.pdf"
    failures, absent = cs.check_quotes(study)
    assert failures == [] and absent == ["design.outcome (missing.pdf absent)"]


def test_confirmed_field_without_quote_is_a_problem(tmp_path):
    folder = tmp_path / "toy_2020"
    folder.mkdir()
    study = _study(None)
    problems = cs.check_structure(folder, study, {"toy_2020"})
    assert "design.outcome needs a quote and a source" in problems


def test_every_screened_study_has_a_valid_folder():
    keys = cs.screened_keys()
    folders = {p.name for p in cs.STUDIES.iterdir() if p.is_dir()}
    assert keys == folders
    for key in sorted(keys):
        study = yaml.safe_load((cs.STUDIES / key / "study.yaml").read_text())
        assert cs.check_structure(cs.STUDIES / key, study, keys) == [], key


def test_all_search_records_have_one_decision():
    with (cs.LIT / "records.csv").open(encoding="utf-8") as source:
        records = list(csv.DictReader(source))
    with (cs.LIT / "screening.csv").open(encoding="utf-8") as source:
        screened = list(csv.DictReader(source))

    def identity(row):
        return row["doi"] or row["openalex_id"] or row["pmid"].removesuffix(".0")

    keys = [identity(row) for row in screened]
    assert all(keys) and len(set(keys)) == len(keys)
    assert all(row["decision"] for row in screened)
    assert {identity(row) for row in records} == {
        identity(row) for row in screened if not row["found_by"].startswith("backward:")
    }
    kept = [row for row in screened if row["decision"] in {"included", "boundary"}]
    assert all(row["study_key"] for row in kept)
