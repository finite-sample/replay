# Search protocol: single-day natural experiments in US traffic deaths

Written 2026-12-04, before any screening. Changes after that date are listed at the end
with the reason, so a reader can tell what was fixed in advance and what was not.

## What the frame is for

The project asks whether studies that infer an effect from a handful of event days in
national fatality counts hold up: under inference that treats the event day, not the death,
as the unit; against every comparable day of the year; and on years published after the
study. The frame is the set of studies that question applies to. It has to be built by a
rule, so that the set cannot be read as chosen for being fragile.

## Eligibility

A study is **included** when all five hold.

1. **Exposure.** A dated event, one-off or recurring, whose hypothesized effect is confined
   to a window of at most 3 consecutive days in each occurrence. Examples: a holiday, a
   deadline, a broadcast, a release, a celestial event, a news shock.
2. **Outcome.** Deaths in motor-vehicle crashes in the United States, or fatal crashes, or
   people involved in fatal crashes, taken from FARS (the Fatality Analysis Reporting
   System, NHTSA's census of fatal crashes on public roads).
3. **Contrast.** The estimate compares the event window with control windows in the same
   national or subnational series: nearby days, the same weekday in adjacent weeks, the same
   date in other years, or a model of the series fitted without the event days.
4. **Claim.** The paper attributes the difference to the event: it names a mechanism
   (stress, distraction, alcohol, travel, darkness) or uses causal language ("led to",
   "increase in risk associated with the event", "excess deaths"). Surveillance reports
   that only describe which days are deadly do not qualify.
5. **Publication.** A peer-reviewed article or research letter, or a working paper in a
   numbered series (NBER, IZA, SSRN-indexed departmental series). Any year.

Other decisions, recorded in `screening.csv`:

- **boundary**: meets 2 to 5 but the window is 4 to 7 days (the spring clock change is the
  expected case). Kept in a separate list so the analysis can report it with and without.
- **positive_control**: a FARS study of a holiday whose excess is not in dispute and that
  makes no mechanism claim beyond more travel or drinking (July 4, New Year's, Thanksgiving,
  Memorial Day). Used to check that the methods can detect a real effect.
- **critique**: a reanalysis of an included study. Attached to that study, not a study.
- **excluded**: anything else, with the criterion it fails.

Persistent policy changes (laws, legalization, speed limits), non-US data, injuries without
deaths, and studies whose unit is a person over a long exposure (for example, a driver's
months after a diagnosis) are excluded by criteria 1 to 3.

## Sources

Run in this order; every query and its raw response are saved under `search_log/` by
`search_literature.py`.

1. **Seeds.** The studies known before the search: election day (Redelmeier and
   Tibshirani 2008), tax day (Redelmeier and Yarnell 2012), Super Bowl (Redelmeier and
   Stewart 2003), 4/20 (Staples and Redelmeier 2018), Halloween (Staples, Yip and
   Redelmeier 2018), full moon (Redelmeier and Shafir 2017), 2017 eclipse (Redelmeier and
   Staples 2024), album releases (Patel, Worsham, Liu and Jena 2026), mass shootings
   (JAMA Psychiatry 2026), spring clock change (Fritz et al. 2020). Seeds are screened
   like any other record; being a seed does not include a study.
2. **Forward citations** (OpenAlex) of every seed and of the two known critiques, Zhang
   and Aronow (2016) and Harper and Palayew (2019).
3. **Keyword search**, PubMed and OpenAlex, title and abstract:
   `"Fatality Analysis Reporting System" AND (holiday OR "control days" OR "control
   intervals" OR "case-crossover" OR "same day of the week" OR "comparison days" OR
   "day of" OR anniversary OR release OR broadcast OR deadline OR eclipse)`.
4. **Author search**: every OpenAlex work by Donald A. Redelmeier that mentions traffic,
   crash or driving, since one group wrote most of the seeds.
5. **Backward citations**: the reference lists of every included study, read by hand.

## Screening

One screener (Claude), title and abstract first, full text whenever the window, data source
or claim is unclear from the abstract. Every record that reaches screening gets a row in
`screening.csv` with the decision and the criterion that settled it. A second screener
(a coauthor) checks every `excluded` row whose reason is criterion 1 or 4, since those
are the judgment calls.

## Coding

Each included study gets a folder `studies/<event>_<first_author>_<year>/` with
`study.yaml`, the design as published, and `events.csv`, one row per event occurrence the
paper used. Every coded value carries the page it comes from and a verbatim quote, and
the quote must occur in the PDF text (`check_studies.py` tests this). Values the paper
does not report are `null` with a note; nothing is inferred.

## What the search must not touch

No FARS data from after a study's last analyzed year is opened, plotted or summarized
during screening and coding. The post-publication years are the confirmatory test, and
the analysis plan is written before anyone looks at them. The album study is the exception:
`replay` has already analyzed its later years, and it is reported as such.

## Changes after 2026-12-04

- 2026-12-04, before screening: the PubMed keyword query returned 7 records, fewer than
  the seeds it should have found. Every PubMed record mentioning "Fatality Analysis
  Reporting System" in any field is screened as well (`search_log/pubmed_fars.json`).
- 2026-12-04, during title screening: Smith (2016, AEJ: Applied), a FARS study of the
  spring clock change, was in none of the logs because its abstract does not name FARS.
  Added an OpenAlex query on the design words economists use ("natural experiment",
  "regression discontinuity", "event study", "quasi-experimental") with traffic-death
  terms (`search_log/openalex_econ.json`). Smith (2016) is also recorded as found by
  backward citation from Fritz et al. (2020).
- 2026-12-04, during screening: four decisions added to the list above. `reply` is a
  response by a study's own authors, `commentary` an invited comment with no new
  estimate, `method` a paper on how these designs should be analyzed, and `pending` a
  record whose decision needs a full text we do not yet have.
- 2026-12-04: a second screener cannot check all 870 title-stage exclusions. The coauthor
  checks every exclusion made at the abstract or full-text stage, and the title-stage
  exclusions whose titles contain an event word (holiday, day, game, moon, eclipse,
  election, release, broadcast, shooting, clock and similar), which is where a missed
  study would be.

- 2026-12-15, screening audit. The original 870 exclusions comprised 861 at title,
  eight at abstract and one at full text. [Wood et al., pp. 613–615](https://marketing-business.media.uconn.edu/wp-content/uploads/sites/724/2014/08/the-bad-thing-about-good-games.pdf#page=3)
  compare game days by closeness, which fails criterion 3. Saenz (2025) remains
  pending until the full text confirms the data source and exposure window.
  The eligibility criteria are unchanged.
