# Johnson County MH — Jail Rebooking Project

Predicting 12-month jail rebooking to help JCMHC prioritize ~100 proactive
mental-health outreach contacts per month.

## Run order

Run these in order in DBeaver against `johnson_county_ddj_jail_mh2`. The three
`CREATE VIEW` files (mapping + features) build the analytical spine; the rest are
read-only diagnostics.

```
sql/
  exploration/
    00_inventory.sql              # schemas, tables, columns, row counts (read-only)
    01_crosswalk_diagnostics.sql  # understand raw.jocojococlient before building (read-only)
  mapping/
    01_person_crosswalk.sql       # CREATE person_crosswalk_long  (the lookup table)
  features/
    00_cohort_and_label.sql       # CREATE release_events -> _labeled -> _final
    01_validation_and_stats.sql   # funnel check + descriptive stats (read-only)
docs/
  DATA_BUILD_EXPLAINER.md         # plain-language write-up of the whole build
```

## The views, at a glance

| View | Grain | Purpose |
|------|-------|---------|
| `person_crosswalk_long` | (joid, system, id) | Translate any system ID ↔ person. Many-to-many preserved. |
| `release_events` | one adult jail release | The cohort / prediction opportunities. |
| `release_events_labeled` | one adult jail release | + `rebooked_12mo` label. |
| `release_events_final` | one adult jail release | + `has_mh_history` eligibility flag. **The final merge.** |

## Verified numbers (corrected 2026-09-16 — see "Fix applied" below)

- People in both JCMHC and JIMS: **51,422** (46% of all JCMHC clients)
- Cohort: **428,425** release events across **173,083** adults (~2.5 each)
- 12-month rebooking base rate: **38.4%** (411,139 observable events)
- Data span: **1988 – Jun 2019** (usable labels through ~mid-2018)

### Fix applied (2026-09-16)

The 2026-09-14 numbers above (856,850 events / 822,278 observable) were **2x too
high**: `release_events` was built directly off `cleaned.jocojimsinmatedata`,
whose rows are each exactly duplicated once (859,702 raw rows vs. 429,851
distinct `booking_no` — the same row-doubling `DATA_BUILD_EXPLAINER.md` "Trap 2/3"
describes). That documented fix (`DISTINCT ON (mni_no, booking_date,
booking_time, release_date, release_time)`) was written up but never actually
applied in `00_cohort_and_label.sql` — the view just selected from the raw
table. Fixed in `00_cohort_and_label.sql` via a new `jocojimsinmatedata_dedup`
view that `release_events` now builds on. The rebooking **rate** (38.4%) was
already correct — as a ratio, uniform duplication cancels out — only the raw
**event counts** were inflated, including the MH-cohort monthly volume that
gets compared against the 100/month capacity constraint (was showing ~832/mo,
corrected figure is ~416/mo over 2013–2018 — check before using it in the
proposal's capacity-vs-cohort-size discussion).

Also fixed in `01_person_crosswalk.sql`: `person_crosswalk_long` had no
`DISTINCT`, and `raw.jocojococlient` has literal exact-duplicate rows for the
JCMHC source (170,683 rows / 112,037 distinct triples, ~34% duplicated) —
separate from the genuine many-to-many case the view was designed for. This
hasn't caused wrong numbers yet (`has_mh_history` uses `EXISTS`, which is
dedup-immune) but would silently double-count in any future direct join to
MHC data through this view, so it's fixed at the source.

**Action needed:** both `person_crosswalk_long` and `release_events` are
owned by `afaqk` in the shared DB, so `abagwe` can't `CREATE OR REPLACE` them
— Afaq needs to re-run the updated `01_person_crosswalk.sql` and
`00_cohort_and_label.sql` himself to apply these fixes to the live views.
`release_events_labeled`/`_final` were test-created and then dropped again
(by abagwe) rather than leaving them built on the still-buggy `release_events`.

## Guardrails

- Data never leaves the secure server. Commit code only — never rows, credentials,
  or query output with identifiers. See `.gitignore`.
- Features must use only data dated **before** each release_date (no leakage).
- Report fairness across age / race / sex.
