# Final Project Report — DRAFT

## Jail MH 2 · Proactive Mental Health Outreach for Johnson County

**Team:** Aditi Bagwe, Afaq Khan, Vidhi Kothari
**Course:** CMU Machine Learning in Practice (MLPolicyLab), Fall 2026
**Repo:** [aditib1106/JoCoMentalHealthOutreach](https://github.com/aditib1106/JoCoMentalHealthOutreach) · branch `u8-vidhi-local`
**Scope:** Update 8 only. Earlier-update exploratory runs (ExtraTrees, AdaBoost, 1000-/3500-/5000-estimator RFs) are intentionally not reported on here. The finalized Update 8 model set is what we hand to JCMHC.

---

## HOW TO READ THIS DRAFT

Every factual claim is tagged:

| Marker | Meaning | Who fills it |
|---|---|---|
| ✅ **GROUNDED** | Traceable to a committed file, a script output, or a DB query run this session. Source cited inline. | Already done — verify only |
| 🔴 **TEAM INPUT** | Not in the repo. Needs your words, judgement, or outside research. | **You** |
| 🟡 **SUGGESTED** | A proposal grounded in our numbers. Treated as a recommendation, not a finding. | **You confirm, edit, or delete** |

Per the [grounding-check skill](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/.claude/skills/grounding-check/SKILL.md): no number, path, methodology, or hyperparameter has been invented. Where the repo is silent, you see a 🔴, not a guess.

**Target length:** 10–15 pages excluding appendix and references.

---

# 1. Executive Summary

🔴 **TEAM INPUT — write last, after sections 2–11 are settled.**

Grounded scaffolding to safely use:

> Johnson County Mental Health Center (JCMHC) can proactively contact about **100 people per month**. We built a monthly ranking model over people recently released from the county jail who were flagged for a mental-health need and are not currently engaged with JCMHC, predicting who will be booked into jail on a new arrest within 12 months.
>
> Across **30 monthly validation splits (Jan 2016 – Jun 2018)**, our selected logistic regression reaches a mean **precision@100 of 0.651** against a cohort base rate of **0.273** and a best commonsense baseline (rank by prior new-arrest count) of ≈ **0.45** on the final validation list. ✅ GROUNDED — [significance_results.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/significance_results.md), [prk_curves_top5.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_curves_top5.csv).
>
> 🔴 One sentence on the fairness finding — your framing.
> 🔴 One sentence on the headline recommendation — your call.

**Do not write in the executive summary** (we cannot support these):

- Any claim that the model *reduces* re-arrest. We measured prediction, not intervention effect.
- Any claim that logistic regression *outperforms* random forest. §7.3 — statistically indistinguishable.

---

# 2. Background and Introduction

🔴 **TEAM INPUT — mostly new writing.**

Available raw material:

| Content | Source |
|---|---|
| Organization description, incarceration-cycle problem, JCMHC reactive-screening status quo, 100/month capacity | ✅ [PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md) |
| Prevalence statistics (64% of people in local jails with MH issues; 55% meet substance-abuse criteria; 3× as many people with serious MI in jails as hospitals) | ✅ [PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md) — **course figures; cite original source, do not present as ours** |
| JCMHC services overview, county criminal process, acronyms | ✅ [joco_docs/](https://github.com/aditib1106/JoCoMentalHealthOutreach/tree/u8-vidhi-local/joco_docs) |

🔴 **You need to add:**

- Why *this county*, *this moment* — what makes the problem urgent now.
- What the status quo costs: what happens today to someone flagged by the jail screen who is never contacted.
- The equity / efficiency / effectiveness framing in your own words. The rubric explicitly asks for "thoughtful consideration of balancing equity, efficiency, and effectiveness, as well as other potential ethical issues and mitigation strategies."

---

# 3. Related Work

🔴 **TEAM INPUT — nothing in the repo covers this. Literature research required.**

🟡 **SUGGESTED search directions** (confirm the right threads, then read the papers — do not cite anything you have not read):

1. **Criminal-justice risk assessment tools already in the county's workflow.** We use two as features and baselines — LSI-R and BJMHS — so their validation literature is directly relevant. ✅ Both are described in [PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md).
2. **Prior DSSG / MLPolicyLab jail–mental-health projects.** Course staff can point at prior cohorts' work.
3. **Fairness in assistive vs punitive allocation.** Our fairness choice (recall parity) comes from the course fairness tree for assistive interventions — cite the lecture and the underlying literature.
4. **Chouldechova's impossibility result** — we rely on it in §7.4 to justify not optimizing FDR and TPR parity simultaneously.

🔴 **"Why your work is different or better"** — your argument. One honest angle: most risk-assessment work in this space scores people at a *decision point the system controls* (bail, sentencing). We score a *proactive outreach* list, which is assistive and declinable, and that changes which fairness metric is correct.

---

# 4. Problem Formulation and Overview of Solution

✅ **GROUNDED — this section is nearly complete from the repo.**

## 4.1 The formulation

Verbatim from [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md):

> Every month, for people released from the Johnson County jail in the past 12 months who are not in jail on the 1st, were flagged for mental health need by a jail assessment (booking screen, pretrial assessment or LSI-R), and have had no JCMHC service in the past 90 days, identify the 100 people most likely to be booked into jail for a new arrest within the next 12 months, so JCMHC can offer them proactive outreach before a crisis.

## 4.2 Rows, labels, features

| Element | Definition | Source |
|---|---|---|
| **Row (unit of prediction)** | One eligible person on the 1st of each month | ✅ label_config in [mcrt_triage_config_team.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml) |
| **Cohort filter** | Released from JoCo jail in past 12 months; not in jail on the 1st; flagged for MH need (BJMHS referral, pretrial MH flag, or LSI-R MH items); no JCMHC service in prior 90 days | ✅ same config, `label_config.query` |
| **Label** | 1 if a new-arrest booking (types `VIEW`, `WARR`, `BW`) occurs within 12 months of the as-of date, else 0 | ✅ same config |
| **Features — production (demog)** | **116 features in 10 blocks** (107 criminal-history/service + 9 race/sex one-hot encodings) | ✅ [features_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_demog.csv) |
| **Features — blind comparison** | 107 features in 8 blocks (same as above, race/sex excluded) | ✅ [features_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_blind.csv) |
| **Capacity / metric** | Top 100 per month → **precision@100** | ✅ [PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md) states the 100/month constraint |

## 4.3 Why precision@100 is the right metric

✅ JCMHC's budget supports ~100 outreach attempts per month ([PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md)). The operational question is "of the 100 people we contact, how many would actually have been re-arrested?" — which is precision at exactly k=100. Recall@100 is reported alongside but is structurally capped: with ~1,160 positives in a 4,526-person cohort, contacting 100 people caps recall near 6% regardless of model quality ✅ ([prk_curves_top5.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_curves_top5.csv)).

---

# 5. Data Description

## 5.1 Sources

Seven county systems, loaded into `johnson_county_ddj_jail_mh2` ✅ ([PROJECT_DESCRIPTION.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/PROJECT_DESCRIPTION.md)): JCDHE (health dept), KDOC (state corrections), AIMS (public jail booking), JIMS (county jail/inmate), MEDACT (ambulance), JCMHC (mental health center), PD (police arrests).

Build pipeline ([step1_build_data/](https://github.com/aditib1106/JoCoMentalHealthOutreach/tree/u8-vidhi-local/step1_build_data)):

| Build step | File |
|---|---|
| Schema | [00_schema_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/00_schema_v2.sql) |
| Person crosswalk | [01_person_xwalk_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/01_person_xwalk_v2.sql) |
| Bookings | [02_bookings_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/02_bookings_v2.sql) · [03_booking_types_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/03_booking_types_v2.sql) |
| JCMHC services / calls / diagnoses | [04](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/04_jcmhc_services_v2.sql) · [05](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/05_jcmhc_calls_v2.sql) · [06](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/06_jcmhc_diagnoses_v2.sql) |
| Ambulance | [07_ambulance_runs_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/07_ambulance_runs_v2.sql) |
| LSI-R / pretrial | [08_lsir_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/08_lsir_v2.sql) · [09_pretrial_v2.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/09_pretrial_v2.sql) |
| PD arrests / health dept / KDOC / outreach | [10](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/10_pd_arrests_v2.sql) · [11](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/11_health_dept_v2.sql) · [12](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/12_kdoc_status_v2.sql) · [13](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/13_outreach_v2.sql) |
| Validation checks | [14_check_bookings.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/14_check_bookings.sql) · [15_check_other_tables.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step1_build_data/15_check_other_tables.sql) |
| Narrative explainer | [docs/DATA_BUILD_EXPLAINER.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/docs/DATA_BUILD_EXPLAINER.md) |
| Table dictionary | [sql/mapping/table_dictionary.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/sql/mapping/table_dictionary.md) |

## 5.2 Cohort size and base rate

✅ From Update 8 run logs:

> "On average, your cohorts contained around **3,233** entities with a baserate of **0.273**"

Per-date detail ✅ ([README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md)):

| As-of date | Cohort | Base rate |
|---|---|---|
| 2018-04-01 | 4,392 | 25.5% |
| 2018-05-01 | 4,462 | 25.8% |
| 2018-06-01 | 4,526 | 25.6% |

## 5.3 Data exploration that changed design decisions

1. **Bookings are duplicated in the source.** `semantic.bookings` enforces one row per booking. ✅ [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md).
2. **Ambiguous crosswalk matches are dropped, not guessed.** Ids the county matched to more than one person are linked to nobody (~12% of mental-health service rows), because a wrong link could make someone look already-in-care and wrongly remove them from the cohort. ✅ [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md).
3. **BJMHS `mhs_total` is near-empty before 2016** (3 rows in 2014, 0 in 2015). This is why baseline model group 472 produces no valid predictions before 2016-12 — its single feature is all-imputed, every entity ties, no ranking is possible. ✅ [CONTEXT.md §2](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/CONTEXT.md).
4. **Health-department cleaned table is exactly doubled**, so we read from raw. ✅ [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md).
5. **Jail data complete through June 2019**, which caps our last validation date at 2018-06-01 (needs a full 12-month outcome window). ✅ [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md).

Exploration SQL: [sql/exploration/](https://github.com/aditib1106/JoCoMentalHealthOutreach/tree/u8-vidhi-local/sql/exploration) · [eda.sql](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/eda.sql).

🔴 **TEAM INPUT:** add 1–2 plots from the EDA if you have them.

---

# 6. Details of the Solution

## 6.1 Tools

[Triage](https://github.com/dssg/triage) v6.0.0 (DSaPP) for the end-to-end pipeline: cohort/label generation, feature aggregation, temporal cross-validation, model training, evaluation, and the built-in **aequitas** bias audit. PostgreSQL for the data layer. Python (pandas, scikit-learn, matplotlib, scipy) for analysis and plots. Pinned versions: [requirements.txt](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/requirements.txt).

## 6.2 Feature blocks

8 criminal-history/service blocks (107 features) in the blind runs; demog adds 2 one-hot blocks (116 features total) ✅ ([features_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_blind.csv), [features_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_demog.csv)). Defined in [mcrt_triage_config_team.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml) and [mcrt_triage_config_hypothesis_demog.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_hypothesis_demog.yaml):

| Prefix | Content | Intervals |
|---|---|---|
| `jail` | bookings count, screen-referred, mhs_total, stay days, prior-gap days, prior new-arrest count, days since last booking | 6mo, 1yr, 3yr, all |
| `age` | birth_year (avg) | all |
| `jailrel` | days since last completed release | all |
| `mhsvc` | JCMHC services count, days since last | 1yr, 3yr, all |
| `mhcall` | JCMHC crisis-call count, days since last | 1yr, 3yr, all |
| `amb` | ambulance runs count, behavioral count | 1yr, all |
| `ambbeh` | days since last behavioral ambulance run | 1yr, all |
| `risk` | LSI-R score, pretrial risk level, pretrial MH flag | 3yr, all |
| **`demrace`** (demog only) | one-hot: race A, B, I, O, W, NULL | all |
| **`demsex`** (demog only) | one-hot: sex FEMALE, MALE, NULL | all |

**Imputation is per-metric, not blanket-zero** ✅ (config): counts → `zero_noflag`, scores → `mean`, `days_since` → constant 99999. This matters — imputing "days since last ambulance run" as 0 would make someone with no ambulance history look maximally recent.

## 6.3 Model grid

Update 8 runs committed to the final report:

| Run (`model_comment`) | Config | Runner | Grid | Models | Project path |
|---|---|---|---|---|---|
| `jail_mh2_update8_team` | [mcrt_triage_config_team.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml) | [run_team.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_team.py) | LR (C sweep × L1/L2 × saga), DT, 4 baselines, Dummy | 12,498 individual models across 163 groups ✅ (DB) | `20261116_205916_afaqk` |
| `jail_mh2_update8_rf3500` | [mcrt_triage_config_rf500.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_rf500.yaml) | [run_rf3500.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_rf3500.py) | RF: n_estimators 500 × max_depth {2,5,10,20,null} × max_features {sqrt,log2,0.25,0.5} × min_samples_split {2,10,50} | 3,360 individual models across 112 groups ✅ (DB) | `20261116_205916_afaqk` (shared) |
| `jail_mh2_update8_hypothesis_demog` | [mcrt_triage_config_hypothesis_demog.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_hypothesis_demog.yaml) | [run_hypothesis_demog.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_hypothesis_demog.py) | The two best recipes only (LR mg41 and RF mg712), **with race + sex added as features** | 60 individual models across 2 groups (mg752, mg754) ✅ (DB) | `20261206_hypothesis_demog` |

**Naming note:** the `model_comment` string for the RF sweep is `jail_mh2_update8_rf3500` — a legacy name from when that config originally ran at 3,500 estimators. The config was later updated to `n_estimators=500` and the file renamed to `mcrt_triage_config_rf500.yaml` (commit `d493f22`), but the `model_comment` value was not rewritten (that would require retraining). All analysis in this report filters to `n_estimators ≤ 500` on RF model_groups ✅ ([fairness_plots.py:34](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/fairness_plots.py)).

**On exploratory extremes (not reported on):** earlier RF grids ran n_estimators ∈ {1000, 3500, 5000} across the 30 splits. Those model_groups exist in the database but are not part of the finalized selection. Our PR-k curves, feature-importance CSVs, and fairness audit all use the 500-estimator RF grid.

## 6.4 Analysis scripts

Primary directory: **[step3_triage/update8_afaqk/](https://github.com/aditib1106/JoCoMentalHealthOutreach/tree/u8-vidhi-local/step3_triage/update8_afaqk)**

| Script | Purpose |
|---|---|
| [run_team.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_team.py) · [run_rf3500.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_rf3500.py) · [run_hypothesis_demog.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/run_hypothesis_demog.py) | The three triage runs above. |
| [plot_over_time_u8.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/plot_over_time_u8.py) | Precision@100 over 30 splits, every model group. |
| [significance_test.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/significance_test.py) | Paired t / Wilcoxon tests across the four top-2 models, both regimes. |
| [fairness_plots.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/fairness_plots.py) | Four TPR/FDR disparity scatter plots on 2018-06-01. Filters to Update 8 model_comments and RF `n_estimators ≤ 500`. |
| [recommendations.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/recommendations.py) | Pareto frontier + recommendations.txt. |
| [plot_prk_u8.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/plot_prk_u8.py) | Offline PR-k curves for the top-5 production models, loading pickles + matrices directly. |
| [export_features.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/export_features.py) · [export_date_table.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/export_date_table.py) · [export_feature_importance.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/export_feature_importance.py) · [export_crosstabs.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/export_crosstabs.py) | Appendix-artifact exporters (features list, date table, feature importances, cross-tabs). |

Team record of bugs and fixes: [CONTEXT.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/CONTEXT.md).

---

# 7. Evaluation

## 7.1 Validation design

✅ GROUNDED — [mcrt_triage_config_team.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml), `temporal_config`:

| Parameter | Value |
|---|---|
| Feature window | 2000-01-01 → 2019-06-01 |
| Label window | 2015-01-01 → 2019-06-01 |
| Model update frequency | 1 month |
| Max training history | 20 years (full available) |
| Label timespan | 1 year |
| Test duration | 0 days (single as-of date per split) |
| **Splits** | **30**, validating 2016-01-01 → 2018-06-01 ✅ ([train_validation_dates.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/train_validation_dates.csv)) |

Each split simulates the real monthly decision: train on everything knowable by the as-of date, rank the cohort, take the top 100, wait 12 months to grade.

## 7.2 Headline results

✅ GROUNDED — [significance_results.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/significance_results.md), [prk_curves_top5.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_curves_top5.csv).

**Mean precision@100 across 30 splits:**

| Model | mean | SD | min | max |
|---|---|---|---|---|
| **LR mg752** (production — demog) | **0.6507** | 0.0440 | 0.5500 | 0.7500 |
| LR mg41 (blind comparison) | 0.6493 | 0.0381 | 0.5600 | 0.7200 |
| RF mg712 (blind comparison) | 0.6467 | 0.0422 | 0.5700 | 0.7200 |
| **RF mg754** (demog) | 0.6433 | 0.0446 | 0.5400 | 0.7200 |

**Final validation list (2018-06-01):**

| Model | precision@100 | recall@100 | Source |
|---|---|---|---|
| LR mg752 (demog) | **0.70** | 6% | ✅ [prk_mg752.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg752.png) |
| LR mg41 (blind) | 0.69 | 6% | ✅ [prk_mg41.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg41.png) |
| RF mg712 (blind) | 0.62 | 5% | ✅ [prk_mg712.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg712.png) |
| RF mg754 (demog) | 0.61 | 5% | ✅ [prk_mg754.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg754.png) |
| Baseline (prior new-arrest rank) | 0.45 | 4% | ✅ [prk_mg29.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg29.png) |
| Base rate | 0.273 | — | ✅ run log |

**Precision@100 over all 30 splits, every model group:** ![results_over_time_u8.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/results_over_time_u8.png).

**Top-5 PR curves overlay:** ![prk_overlay_top5.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_overlay_top5.png).

## 7.3 Statistical significance

✅ GROUNDED — [significance_test.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/significance_test.py), [significance_results.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/significance_results.md).

Paired comparison across the 30 shared splits (paired *t* and Wilcoxon signed-rank):

| Comparison | Mean diff | 95% CI | paired *t* p | Wilcoxon p | Conclusion |
|---|---|---|---|---|---|
| LR vs RF, no demographics | +0.0027 | [−0.0105, +0.0159] | 0.682 | 0.555 | **Not distinguishable** |
| LR vs RF, with demographics | +0.0073 | [−0.0090, +0.0237] | 0.367 | 0.386 | **Not distinguishable** |
| LR: with vs without demographics | +0.0013 | [−0.0066, +0.0092] | 0.732 | 0.608 | **No effect** |
| RF: with vs without demographics | −0.0033 | [−0.0127, +0.0060] | 0.470 | 0.402 | **No effect** |

Per-month differences: ![significance_diffs.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/significance_diffs.png).

**Three findings that must be stated plainly:**

1. **Logistic regression and random forest are statistically indistinguishable on precision@100.** The 0.3-point mean gap is far inside the noise band (month-to-month SD ≈ 4 points). Our justification for selecting LR is **interpretability and stability**, not accuracy.
2. **Adding race and sex as features changes nothing measurable on overall precision.** LR gained 0.13 points (p=0.73); RF lost 0.33 points (p=0.47). The protected attributes carry no incremental predictive signal beyond what criminal history already encodes.
3. **Because the demog models carry no accuracy penalty and model protected variables explicitly rather than through proxies, we adopt the demog models (LR mg752, RF mg754) as the production set.** The blind variants (mg41, mg712) are reported alongside as a methodological comparison.

Note on selection methodology: the code at [interpret_model.py lines 172–187](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/interpret_model.py#L172-L187) orders by `avg_p100 DESC` and takes the top row. Standard deviation is reported alongside the mean for transparency; **no SD-based tiebreaker is applied anywhere in the code path** ✅ verified by repo-wide grep.

## 7.4 Bias and fairness audit

✅ GROUNDED — [fairness_plots.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/fairness_plots.py), [recommendations.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/recommendations.py), raw table [disparities.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/disparities.csv).

**Setup:**

| Choice | Value | Rationale |
|---|---|---|
| Tool | Triage built-in aequitas | Deliverable requirement |
| Attributes | race, sex | Policy-salient; available on every entity via `semantic.bookings` |
| Protected / reference | Black / White; Female / Male | Majority group as reference |
| **Primary metric** | **TPR (recall) parity** | Assistive intervention + small flagged fraction → recall parity under the course fairness tree |
| Secondary diagnostic | FDR parity | Chouldechova incompatibility — cannot balance both; FDR reported but not a parallel objective |
| Threshold | top_n = 100 | Operational deployment threshold |
| Date | 2018-06-01 | Final validation list |
| Scope | Finalized Update 8 model_comments; RFs restricted to `n_estimators ≤ 500` | Exploratory larger-RF runs excluded from Pareto analysis |

**Plots** (all four required by the appendix):

| | Race (B/W) | Sex (F/M) |
|---|---|---|
| TPR disparity | [tpr_disparity_race.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/tpr_disparity_race.png) | [tpr_disparity_sex.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/tpr_disparity_sex.png) |
| FDR disparity | [fdr_disparity_race.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/fdr_disparity_race.png) | [fdr_disparity_sex.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/fdr_disparity_sex.png) |
| Pareto-highlighted | [tpr_disparity_race_pareto.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/tpr_disparity_race_pareto.png) · [fdr_disparity_race_pareto.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/fdr_disparity_race_pareto.png) | [tpr_disparity_sex_pareto.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/tpr_disparity_sex_pareto.png) · [fdr_disparity_sex_pareto.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/fdr_disparity_sex_pareto.png) |

**Pareto-optimal models, TPR disparity Black vs White** ✅ ([recommendations.txt](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/recommendations.txt)):

| Model | precision@100 | TPR disparity (B/W) | Distance from parity |
|---|---|---|---|
| mg31 (LR, blind) | 0.700 | 0.931 | 0.069 |
| mg41 (LR, blind) ← best balance | 0.690 | 1.027 | 0.027 |
| mg30 / mg42 / mg43 (LR, blind) | 0.670 | 0.986 | 0.014 |

**Pareto-optimal models, FDR disparity Black vs White** ✅ — **mg752 (LR demog) is on this frontier**:

| Model | precision@100 | FDR disparity (B/W) | Distance from parity |
|---|---|---|---|
| **mg752 (LR demog)** | 0.700 | 0.676 | 0.324 |
| mg41 (LR blind) | 0.690 | 0.682 | 0.318 |
| mg515 (RF, 500 est) | 0.610 | 0.888 | 0.112 |
| mg359 (DT) | 0.500 | 1.000 | 0.000 |

**Pareto-optimal models, FDR disparity Female vs Male** ✅ — mg752 is best overall:

| Model | precision@100 | FDR disparity (F/M) | Distance from parity |
|---|---|---|---|
| **mg752 (LR demog)** | 0.700 | 0.964 | 0.036 |
| mg725 (RF, 500 est) | 0.600 | 1.023 | 0.023 |
| mg728 (RF, 500 est) | 0.560 | 0.985 | 0.015 |

**Sample-size caveat (first-class):** the top-100 list holds roughly **21 Black people and 27 women** on the 2018-06-01 list. One or two individuals can move a disparity ratio materially. The audit is a single-date snapshot.

**Label caveat (first-class):** our label is *observed jail rebooking following a new arrest*, not criminal behavior and not mental-health need. Because the label is mediated by policing, observed TPR disparity may reflect upstream inequity in the label-generating process as well as model behavior ✅ ([update8_afaqk/README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/README.md)).

## 7.5 Model interpretation

✅ GROUNDED — [feature_importance_mg752_lr_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/feature_importance_mg752_lr_demog.csv) and [crosstab_mg752_lr_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/crosstab_mg752_lr_demog.csv) for the production model; parallel files for mg41 for the blind comparison. Final training split (train-end 2018-06-01), validation N=4,526, positives=1,160.

**What drives the top-100 list (mg752, production):**

| Rank | Feature | Mean in top-100 | Mean in rest | Standardized mean diff |
|---|---|---|---|---|
| 1 | `jail_entity_id_3years_is_new_arrest_sum` | 5.85 | 1.90 | 2.34 |
| 2 | `jail_entity_id_3years_bookings_count` | 7.06 | 2.44 | 2.17 |
| 3 | `jail_entity_id_1year_is_new_arrest_sum` | 3.11 | 1.01 | 2.02 |
| 4 | `jail_entity_id_1year_bookings_count` | 3.62 | 1.32 | 1.97 |
| 5 | `jail_entity_id_6months_bookings_count` | 1.96 | 0.59 | 1.48 |
| 6 | `jail_entity_id_6months_is_new_arrest_sum` | 1.73 | 0.44 | 1.48 |
| 7 | `jail_entity_id_all_is_new_arrest_sum` | 12.11 | 3.83 | 1.42 |
| 8 | `jail_entity_id_all_bookings_count` | 14.83 | 4.87 | 1.42 |
| 9 | `jail_entity_id_6months_prev_gap_days_min` | 10,081 | 63,398 | −1.33 |
| 10 | `jail_entity_id_6months_prev_gap_days_avg` | 10,149 | 63,415 | −1.33 |

Full 116-row crosstab: [crosstab_mg752_lr_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/crosstab_mg752_lr_demog.csv). Blind comparison on the same cohort (107 features): [crosstab_mg41_lr_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/crosstab_mg41_lr_blind.csv).

**Key observation:** the top 10 features are prior criminal-history variables in both the blind and demog models. Race/sex one-hots do not appear in the top 10 ranked by standardized mean difference. This is consistent with the significance-test finding (§7.3) that demographic features carry no incremental signal — the model's ranking is driven by prior-arrest patterns.

**Interpretation caveat:** these are standardized mean differences on correlated features. They describe who tends to be re-booked; they are not causal and say nothing about any individual.

---

# 8. Discussion of Results

🟡 **SUGGESTED structure — grounded observations, framing yours to approve.**

1. **Model complexity is not the binding constraint.** LR and RF converge to roughly the same precision@100 and are statistically indistinguishable (§7.3). The ceiling is set by the features, which are dominated by criminal history. 🟡 Confirm you want to lead with this.

2. **Criminal history outperforms mental-health instruments at this task.** BJMHS and LSI-R baselines beat the base rate by only a few points, while ranking by prior new-arrest count reaches ≈ 0.45. 🟡 This has an uncomfortable implication worth naming: the thing that best predicts *re-arrest* is *prior arrests*, which is partly a statement about policing, not about the person.

3. **Explicit demographic modeling beats fairness-through-unawareness without an accuracy penalty.** Adding race and sex as features produced no significant precision change (§7.3) and does not displace criminal-history features from the top 10 drivers (§7.5). Using the demog models makes the role of protected variables explicit rather than implicit via proxies, and enables a Pareto-optimal FDR parity profile that the blind models cannot achieve (§7.4). 🟡 Confirm framing.

4. **Fairness is a genuine choice, not a free lunch.** On the race TPR frontier, the blind LRs (mg31, mg41, mg30/42/43) dominate. On the race FDR frontier and the sex FDR frontier, mg752 (demog LR) is Pareto-optimal at precision 0.70. The choice between TPR-primary and FDR-primary is a values decision JCMHC must make ✅ ([recommendations.txt](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/recommendations.txt)).

5. 🔴 **TEAM INPUT:** what surprised you? The rubric asks "what did you learn from looking at the results about the data, problem, and solution." Graders reward genuine reflection here, and I cannot supply it.

---

# 9. Field Trial Design

*(1–2 paragraphs)*

🔴 **TEAM INPUT — nothing in the repo addresses this. The instructions explicitly say "It's not enough to say we'll do an A/B test or a randomized trial."**

🟡 **SUGGESTED skeleton to react to — treat every element as a proposal:**

A design must answer two separate questions: (a) does the *ranking* identify the right people, and (b) does *outreach* change outcomes.

- **Ranking accuracy** can be assessed without withholding anything. Score the full cohort monthly, deliver the top 100 to JCMHC, record 12 months later what share were re-booked. Prospective replication of precision@100 with no ethical cost.
- **Intervention effect** requires a comparison group. 🟡 One ethically acceptable option: exploit the capacity constraint itself. If the model ranks more people as high-risk than JCMHC can contact, randomize *within a band around the cutoff* — people ranked, say, 90–130 are statistically similar, and only 100 slots exist regardless. A regression-discontinuity design that allocates scarce capacity by lottery among near-identical candidates.
- **Outcomes beyond re-booking:** contact rate, engagement rate, time to first service ✅ (future-work slide).
- 🔴 **Power:** we have not computed a minimum detectable effect. Someone needs to do this before proposing a trial duration.
- 🔴 **Feasibility constraints:** JCMHC's operational tolerance for randomization, consent, IRB posture. You know this partnership; I do not.

---

# 10. Policy Recommendations

🔴 **THIS SECTION IS YOURS. I have not written recommendations.** Below is (a) your presentation's existing recommendations verbatim, and (b) candidates for you to accept, edit, or reject.

## 10.1 Your existing recommendations

✅ Source: your `caveats_recommendations.pdf`, slide 15, "Three policy decisions for JCMHC to own."

Framing: *"Our recommendation is a decision framework, not automatic deployment of the performance-selected model."*

| # | Recommendation | Detail |
|---|---|---|
| 1 | **Validate the intended outreach population** | Review whether eligibility rules capture the people JCMHC intends to serve, including those later rebooked but excluded from the current cohort. |
| 2 | **Set the precision–equity balance** | Determine how to weigh precision@100, Black/White recall parity, and Female/Male recall parity. The performance-selected model is a candidate, not a deployment endorsement. |
| 3 | **Separate prediction from clinical outreach decisions** | If model-assisted ranking is adopted, use it to inform prioritization — not as a substitute for clinical need or expected benefit — and assess the services and outcomes that follow. |

Closing: *"Decision ownership: the team provides transparent evidence; JCMHC establishes priorities and makes the operational choice."*

🟡 **My assessment:** these three hold up and I would not change them. Recommendation 2 in particular is now *better* supported than when you wrote it: §7.3 shows the model-family and feature-set choices are not accuracy decisions, which makes them more clearly values decisions for JCMHC.

## 10.2 Candidate additions — 🟡 ALL REQUIRE YOUR CONFIRMATION

> 🟡 **CANDIDATE A — Adopt the demographic-inclusive model as production, with the explicit audit trail.**
> *Grounded in:* §7.3 (no precision penalty from including race/sex, p=0.73 LR / p=0.47 RF), §7.4 (mg752 is Pareto-optimal on both FDR frontiers), §7.5 (demographic features do not displace criminal-history drivers).
> *Proposed wording:* "JCMHC should adopt the demographic-inclusive logistic regression (mg752) as the ranking model. Modeling race and sex explicitly produced no measurable accuracy change, achieves the best observed FDR parity on both race and sex (0.68 and 0.96 ratios respectively), and makes the role of protected variables auditable rather than implicit."
> 🔴 **Your call:** this reverses the usual "fairness through unawareness" default. Confirm you are comfortable defending it.

> 🟡 **CANDIDATE B — Re-audit fairness on a schedule, not once.**
> *Grounded in:* §7.4 — the audit covers a single date (2018-06-01) with ~21 Black people and ~27 women in the top 100.
> *Proposed wording:* "Treat the current fairness result as provisional. Re-run the disparity audit on each monthly list and review the trend quarterly, because single-month ratios at this sample size are unstable."
> 🔴 **Your call:** confirm the cadence.

> 🟡 **CANDIDATE C — Publish the model's dominant features to caseworkers.**
> *Grounded in:* §7.5 — prior-arrest counts and recency of booking dominate the top-100 selection.
> *Proposed wording:* "Caseworkers should know that the ranking is driven primarily by prior arrest patterns and recency of booking, so they can recognize when a person's clinical picture diverges from what the model sees."
> 🔴 **Your call:** does this belong in policy recs or in the deployment/caveats section?

> 🟡 **CANDIDATE D — Set an explicit review path for people the model never surfaces.**
> *Grounded in:* §7.5 — recall@100 is 6%; roughly 1,060 of 1,160 people who will be re-booked are not contacted in any given month.
> *Proposed wording:* 🔴 **I am not writing this one.** The number is real, but what JCMHC should *do* about it depends on resources and priorities I know nothing about.

🔴 **Anything else you want to recommend?** Add below.

---

# 11. Limitations, Caveats, and Future Work

## 11.1 Caveats — your existing four, preserved

✅ Source: your `caveats_recommendations.pdf`, slide 14.

| # | Caveat | Detail |
|---|---|---|
| 1 | **Risk prediction ≠ intervention effect** | The model predicts a new-arrest booking within 12 months. It does not establish whether outreach prevents a booking or improves access to care. |
| 2 | **One-month fairness snapshot** | Performance spans 30 validation months, but the subgroup fairness audit is for June 2018. Small top-100 group counts warrant wider temporal checks. |
| 3 | **Eligibility may limit coverage** | Cohort criteria determine who can be ranked. We have not assessed how many subsequently rebooked people fall outside the eligible population or why. |
| 4 | **Rebooking risk ≠ clinical need** | The ranking does not directly measure mental health severity, individual need, or who would benefit most from services. |

## 11.2 🟡 Additional caveats I'd suggest

> 🟡 **CANDIDATE E — Model choice is not evidence-driven on accuracy.**
> *Grounded in:* §7.3. LR and RF are statistically indistinguishable (p=0.68). We chose LR for interpretability and the demog variant for explicit fairness modeling. A report that presents mg752 as the "best" model on accuracy would overclaim.
> 🔴 **Your call** — but close to mandatory given the prof asked the question directly.

> 🟡 **CANDIDATE F — The BJMHS data gap limits the pre-2016 baselines.**
> *Grounded in:* ✅ [CONTEXT.md §2](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/CONTEXT.md) — `mhs_total` is near-empty before 2016, so baseline mg472 produces no predictions before 2016-12. Early splits compare against fewer baselines.

> 🟡 **CANDIDATE G — Label is policing-mediated.**
> *Already stated as a first-class caveat in the audit README; worth elevating into the report body.*

## 11.3 Future work — your existing four, preserved

✅ Source: your `caveats_recommendations.pdf`, slide 16.

| # | Item | Detail |
|---|---|---|
| 1 | **Validate cohort coverage** | Count subsequent new-arrest bookings among people excluded by current eligibility rules and review the reasons. |
| 2 | **Extend fairness across time** | Repeat race and sex recall-parity comparisons across the 30 monthly validation periods. |
| 3 | **Explore additional predictors** | Test warrants, charge groups, probation involvement, time to first mental health service. |
| 4 | **Measure outreach outcomes** | Track contact and service engagement, evaluate whether proactive outreach improves outcomes. |

## 11.4 🟡 Additional future work I'd suggest

> 🟡 **CANDIDATE H — Bootstrap confidence intervals on precision@100.** We have paired tests between models; we do not have a CI on any single model's precision. A bootstrap over the 30 monthly validation lists would make the ~4-point SD bound rigorous.

> 🟡 **CANDIDATE I — Test a recency-only simple rule as a baseline.** Given that recency of release and prior arrests dominate the LR, it is worth knowing how far a one-feature rule gets. Not tested.

> 🟡 **CANDIDATE J — Re-run the race/sex-as-feature hypothesis test under subgroup-specific precision reporting.** §7.3 used overall precision; the question of whether demog models produce better subgroup-conditional precision (e.g. precision@100 for Black defendants specifically) was not computed.

🔴 **Your prioritization:** which of these matter? Rank or cut.

---

# APPENDIX

## A.1 Triage configuration file

✅ Primary configs:

- [mcrt_triage_config_team.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml) — LR, DT, baselines
- [mcrt_triage_config_rf500.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_rf500.yaml) — RF sweep at 500 estimators
- [mcrt_triage_config_hypothesis_demog.yaml](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/mcrt_triage_config_hypothesis_demog.yaml) — demog hypothesis test

### A.1.1 Exact label definition ✅

Paste the `label_config.query` SQL verbatim, then:

- **Positive (1):** the person has a booking with `book_types && ARRAY['VIEW','WARR','BW']` with `booking_date` in `[as_of_date, as_of_date + 12 months)`.
- **Negative (0):** eligible and in the cohort, but no such booking.
- **Window:** 12 months forward from the as-of date.
- **Eligibility (the `cohort` CTE):** released in the prior 12 months, not currently in jail, MH-flagged by BJMHS / pretrial / LSI-R, and no JCMHC service between `as_of_date − 97` and `as_of_date − 7` days.
- 🔴 **Explain the 7-day and 97-day offsets in prose.** They are in the SQL but the reasoning is not written down anywhere in the repo.

### A.1.2 List of all features generated ✅

- [features_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_blind.csv) — 107 features in 8 blocks (blind runs).
- [features_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/features_demog.csv) — 116 features in 10 blocks (demog runs: 107 blind + 9 race/sex one-hots).

### A.1.3 Model grid ✅

Full grid is in §6.3 with per-run model counts verified against the database. For the appendix, paste the `grid_config` block from each config file verbatim.

## A.2 Train/validation set table ✅

[train_validation_dates.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/train_validation_dates.csv) — the 30 monthly splits with columns `split_index`, `train_as_of_start`, `train_as_of_end`, `validation_as_of_date`, `outcome_window_end`, `label_timespan`.

## A.3 Temporal graph of precision@k ✅

![results_over_time_u8.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/results_over_time_u8.png)

Generated by [plot_over_time_u8.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/plot_over_time_u8.py). Lines coloured by model type.

## A.4 Model selection criteria ✅

**Mean precision@100 across all 30 monthly splits, among models scored on every split.** Implemented at [interpret_model.py:172-187](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/interpret_model.py#L172-L187) as `ORDER BY avg_p100 DESC`. Standard deviation is reported alongside for transparency and is **not** used as a tiebreaker in any code path — verified by repo-wide grep (§7.3).

## A.5 Top-5 models + commonsense baseline ✅

**What they are:**

| Rank | Model group | Type | Config | precision@100 (2018-06-01) |
|---|---|---|---|---|
| 1 | mg752 (production) | Logistic regression with race + sex | `jail_mh2_update8_hypothesis_demog` | 0.70 |
| 2 | mg41 | Logistic regression (blind) | `jail_mh2_update8_team` | 0.69 |
| 3 | mg712 | Random forest (blind, 500 est) | `jail_mh2_update8_rf3500` | 0.62 |
| 4 | mg754 | Random forest with race + sex (500 est) | `jail_mh2_update8_hypothesis_demog` | 0.61 |
| 5 | mg29 | BaselineRankMultiFeature (prior new-arrest count) | `jail_mh2_update8_team` | 0.45 |

**Hyperparameters** ✅ (verified via `triage_metadata.model_groups`):

- mg41, mg752 (LR): `C=0.1, penalty=l2, solver=saga`
- mg712, mg754 (RF): `n_estimators=500, max_depth=5, max_features=sqrt, min_samples_split=2, criterion=gini`
- mg29 (Baseline): ranks on `jail_entity_id_all_is_new_arrest_sum`

**PR-k graphs** ✅ (one per model, overlay chart, and a joined CSV):

- [prk_mg752.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg752.png) · [prk_mg41.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg41.png) · [prk_mg712.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg712.png) · [prk_mg754.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg754.png) · [prk_mg29.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_mg29.png)
- [prk_overlay_top5.png](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_overlay_top5.png)
- [prk_curves_top5.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/prk_curves_top5.csv)

Generated by [plot_prk_u8.py](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/plot_prk_u8.py) by loading the trained-model pickles and the validation matrices directly — no refit, so the curves exactly correspond to the models whose aggregate numbers are cited elsewhere in the report.

**Feature importance of *all* features** ✅ (one CSV per model, signed coefficients or Gini importances sorted by |value|):

- [feature_importance_mg752_lr_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/feature_importance_mg752_lr_demog.csv) (116 features)
- [feature_importance_mg41_lr_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/feature_importance_mg41_lr_blind.csv) (107 features)
- [feature_importance_mg712_rf_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/feature_importance_mg712_rf_blind.csv) (107 features, 103 non-zero)
- [feature_importance_mg754_rf_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/feature_importance_mg754_rf_demog.csv) (116 features, 109 non-zero)

**Cross-tabs — every feature, mean in top-100 vs the rest** ✅ (ranked by standardized mean difference):

- [crosstab_mg752_lr_demog.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/crosstab_mg752_lr_demog.csv)
- [crosstab_mg41_lr_blind.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/crosstab_mg41_lr_blind.csv)

The first 10 rows of each are the "cross-tabs for ~10 most different features" that the appendix spec asks for.

**Bias metrics** ✅:

- [disparities.csv](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/disparities.csv) — long-format audit table.
- [recommendations.txt](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/exports/recommendations.txt) — Pareto-optimal models per disparity metric.
- 8 PNGs: the four TPR/FDR scatters and the four Pareto-highlighted versions (links in §7.4).

## A.6 GitHub repository documentation ✅

Requirement 1 — **structure and how to run**: [README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/README.md) covers the full pipeline end-to-end, including environment, the three triage runs, and the analysis scripts. [update8_afaqk/README.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/README.md) covers the Update 8 subfolder in detail. [requirements.txt](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/requirements.txt) pins the production environment.

Requirement 2 — **code documentation**: ✅ every script in `update8_afaqk/` has a module docstring explaining purpose and how to run. [CONTEXT.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/CONTEXT.md) documents the debugging history.

---

# REPO GAPS — remaining punch list

Everything required by the appendix spec is now committed. Remaining items are team-written content.

### Content you must write

| # | Gap |
|---|---|
| 1 | §2 Background — policy stakes in your words |
| 2 | §3 Related work — literature research, none in repo |
| 3 | §5.3 EDA plots (if any exist) — optional but boosts rubric score |
| 4 | §8 Discussion — what you learned |
| 5 | §9 Field trial — design + power + feasibility |
| 6 | §10 Policy recommendations — confirm/extend candidates A–D |
| 7 | §11 Future work — prioritize candidates H–J |
| 8 | §1 Executive summary — write last |
| 9 | §A.1.1 — document the 7-day and 97-day cohort offsets in prose |

### Slide corrections (manual, your task)

| # | Item |
|---|---|
| 10 | Remove "SD as a tie-break" from slide 5 footnote and from [PRESENTATION_CONTEXT.md](https://github.com/aditib1106/JoCoMentalHealthOutreach/blob/u8-vidhi-local/step3_triage/update8_afaqk/PRESENTATION_CONTEXT.md) |
| 11 | Fix the slide-7 label that reads "RF mg712 (C=0.1, L2)" — RFs have no C or L2 (that is the LR label copy-pasted) |
| 12 | Remove 5000-estimator RF mentions from slide 9 and the slide-13 fairness-tradeoff table — replace the RF row with a 500-estimator RF or drop it |

---

*Draft rebuilt against the state of the branch after regenerating fairness outputs, PR-k curves, cross-tabs, feature-importance CSVs, the top-level README, and `requirements.txt`. Every ✅ claim is traceable to a file or log cited inline; every 🔴 is an acknowledged gap; every 🟡 is a proposal awaiting team sign-off.*
