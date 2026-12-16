# Literature frame: single-day natural experiments in US traffic deaths

The album study is one of a family: papers that compare US traffic deaths on a few event
days (an election, a broadcast, a full moon, a release) with nearby control days in FARS.
This folder builds that family by a written rule, so the set of studies is not chosen for
being fragile, and codes each study's design as published, so it can be re-run.

Screening uses publications only. The album study's later years have already been
analyzed and cannot enter the confirmatory test (`search_protocol.md`).

The searches returned 919 distinct records. Backward citation tracing added Smith
(2016), bringing the total screened to 920. Fourteen included reports cover ten
studies. Two additional studies meet the boundary rule. Eleven records await review.
The frame remains provisional while full texts and second screening are pending.
The original unchecked templates for Wood and Saenz remain in `screened_out/`.

## Files

- `search_protocol.md`: eligibility rule, sources and screening plan, written before
  screening, with every later change dated and explained at the end.
- `search_literature.py`: runs the searches; each query's raw response goes to
  `search_log/<query>.json`.
- `records.csv`: every distinct record the searches returned, with the queries that found
  it (`found_by`). Rebuilt by `python lit/search_literature.py records`.
- `screening.csv`: one row per record with the decision (`included`, `boundary`,
  `positive_control`, `critique`, `reply`, `commentary`, `method`, `pending`, `excluded`),
  the criterion an excluded record fails, the stage that settled it (`title`, `abstract`,
  `full_text`) and the study it belongs to. This is hand-edited and is the source of truth
  for which studies are in the frame.
- `check_studies.py`: checks `../studies/` against `screening.csv` and every quote against
  its paper (below).
- `papers/`: the papers, git-ignored (third-party copyright). Each file name is the one a
  study's `versions` list names.

## One folder per study

Each included or boundary study has `studies/<event>_<first_author>_<year>/study.yaml`:

```yaml
key: halloween_staples_2018
event: Halloween evening
citation: >-
  Staples JA, Yip C, Redelmeier DA. ...
doi: 10.1001/jamapediatrics.2018.4052
versions:              # every version we hold or need, oldest first
  - id: jama_pediatrics_2018
    file: staples_yip_redelmeier_2018_jama_pediatrics.html
    citation: JAMA Pediatrics research letter; PMC6583441 author copy
critiques: [...]       # reanalyses and replies, from screening.csv

design:                # outcome, population, years, n_events, event_window,
  outcome:             # control_windows, estimator, inference
    value: pedestrian deaths
    status: confirmed  # unchecked | confirmed | mismatch | unverifiable | not_reported
    version: jama_pediatrics_2018
    source: Methods    # section, page or table
    quote: "The primary analysis compared the number of pedestrian fatalities ..."
    note: optional, why the value holds or what is unclear
result:                # estimate, claim
  ...
```

A field is coded only from the paper: `value` restates what `quote` says, and the quote is
copied verbatim. A field the paper does not report is `status: not_reported` with
`value: null` and a `note`. A field nobody has coded yet is `status: unchecked` with
`value: null`; six studies are in that state because their papers are not yet in
`papers/`.

Event dates (`events.csv`, one row per occurrence the paper used) come next, once every
study's text has been read.

## Checks

```bash
make check-studies   # structure, and every quote against its paper
```

A quote passes only if it occurs in the text of the version it cites, after removing line
breaks, hyphenation, ligatures and typographic quotes and dashes. A quote that crosses a
page break fails, since the running header sits between its halves. A quote whose paper is
absent is listed as unverifiable, not passed; `python lit/check_studies.py --strict` fails
on those too. `tests/test_check_studies.py` runs the structural part in CI, where the
papers are absent.
