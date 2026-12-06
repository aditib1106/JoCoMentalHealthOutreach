# Jail MH 2 — Proactive mental health outreach

**Question.** Each month, which 100 people — flagged for mental health need in the Johnson County jail but not currently in JCMHC care — should the Johnson County Mental Health Center contact for proactive outreach?

This repository contains the full pipeline: data cleaning → baselines → triage ML experiments → fairness audit → significance testing → final deliverables. The focus of Update 8 is the triage ML run plus bias-and-fairness analysis.

## Environment

All Python code expects the `mlpolicyclass` conda/pyenv environment at `/class/afaqk/.pyenv/versions/mlpolicyclass`. Pinned versions are in [requirements.txt](requirements.txt).

```bash
pyenv shell mlpolicyclass    # or: source the equivalent venv
python -c "import triage; print(triage.__version__)"   # should print 6.0.0
```

Database credentials live in `~/database.yaml` (host, user, password, port). All DB access uses `SET ROLE jail_mh2;` so team tables are owned by the team role.

## Repository layout (in order of execution)

| Order | Folder / file | What it does |
|---|---|---|
| 1 | [step1_build_data/](step1_build_data/) `00_schema.sql`–`13_outreach.sql` | Builds clean, person-linked `semantic.*` tables from the county's raw tables. |
| 1 | [step1_build_data/](step1_build_data/) `14_check_bookings.sql`, `15_check_other_tables.sql` | Validation checks (aggregates only). |
| 2 | [step2_update1_baselines/](step2_update1_baselines/) `1_baselines_three_dates.sql`, `2_baselines_18_month_avg.sql` | Update 1 cohort + baselines (B1, B2) for 3 dates and 18-month average. |
| 2 | [step2_update1_baselines/](step2_update1_baselines/) `3_sensitivity_checks.sh` | Sensitivity checks: outcome window 3/6/9/12 months, release look-back 12 months / 2 / 3 years. |
| 3 | [step3_triage/update8_afaqk/](step3_triage/update8_afaqk/) | Update 8: triage ML experiments, bias audit, significance tests. Full detail below. |

## Update 8 pipeline (one-stop)

The three triage runs below are what the final report is built on. Each is reproducible and shares one Postgres database and one project_path per run.

### 1. Team grid run (LR, DT, baselines, some RF)

```bash
python step3_triage/update8_afaqk/run_team.py
```

- Config: [mcrt_triage_config_team.yaml](step3_triage/update8_afaqk/mcrt_triage_config_team.yaml) (model_comment `jail_mh2_update8_team`)
- Project path: `/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk`
- Trains LR, DT, baselines across the full 30 monthly splits.

### 2. Random-forest grid at 500 estimators

```bash
python step3_triage/update8_afaqk/run_rf3500.py
```

- Config: [mcrt_triage_config_rf500.yaml](step3_triage/update8_afaqk/mcrt_triage_config_rf500.yaml) (model_comment `jail_mh2_update8_rf3500`)
- Project path: same as run 1 (`20261116_205916_afaqk`) — reuses matrices.
- `n_estimators=500` for the finalized grid. Earlier runs under the same model_comment used 3500 estimators; the final selection and all PR-k / fairness analysis use the 500-est subset only (filtered in [fairness_plots.py](step3_triage/update8_afaqk/fairness_plots.py) by `MAX_RF_ESTIMATORS`).

### 3. Hypothesis test: race + sex as features

```bash
python step3_triage/update8_afaqk/run_hypothesis_demog.py
```

- Config: [mcrt_triage_config_hypothesis_demog.yaml](step3_triage/update8_afaqk/mcrt_triage_config_hypothesis_demog.yaml) (model_comment `jail_mh2_update8_hypothesis_demog`)
- Project path: `/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog`
- Trains exactly the two top recipes (LR mg41 → mg752, RF mg712 → mg754) with race and sex added as one-hot encoded features.
- Includes `bias_audit_config` so aequitas disparities are populated for mg752/mg754 at run time.

### 4. Analysis scripts

| Script | Produces |
|---|---|
| [plot_over_time_u8.py](step3_triage/update8_afaqk/plot_over_time_u8.py) | [results_over_time_u8.png](step3_triage/update8_afaqk/exports/results_over_time_u8.png) — precision@100 vs validation date, all models, line colour by model type. |
| [fairness_plots.py](step3_triage/update8_afaqk/fairness_plots.py) | [disparities.csv](step3_triage/update8_afaqk/exports/disparities.csv) + the four TPR/FDR disparity scatter plots. Filters to Update 8 model_comments and excludes RFs with `n_estimators > 500`. |
| [recommendations.py](step3_triage/update8_afaqk/recommendations.py) | [recommendations.txt](step3_triage/update8_afaqk/exports/recommendations.txt) + Pareto-highlighted versions of the four scatter plots. |
| [significance_test.py](step3_triage/update8_afaqk/significance_test.py) | [significance_results.md](step3_triage/update8_afaqk/exports/significance_results.md), [significance_paired_scores.csv](step3_triage/update8_afaqk/exports/significance_paired_scores.csv), [significance_diffs.png](step3_triage/update8_afaqk/exports/significance_diffs.png) — paired t and Wilcoxon between the four top models. |
| [plot_prk_u8.py](step3_triage/update8_afaqk/plot_prk_u8.py) | Per-model PR-k curves (`prk_mg41.png`, `prk_mg752.png`, `prk_mg712.png`, `prk_mg754.png`, baseline) plus [prk_overlay_top5.png](step3_triage/update8_afaqk/exports/prk_overlay_top5.png) and [prk_curves_top5.csv](step3_triage/update8_afaqk/exports/prk_curves_top5.csv). Loads pickles + matrices offline; no refit. |
| [export_features.py](step3_triage/update8_afaqk/export_features.py) | [features_blind.csv](step3_triage/update8_afaqk/exports/features_blind.csv) (107 rows) + [features_demog.csv](step3_triage/update8_afaqk/exports/features_demog.csv) (116 rows). |
| [export_date_table.py](step3_triage/update8_afaqk/export_date_table.py) | [train_validation_dates.csv](step3_triage/update8_afaqk/exports/train_validation_dates.csv) — the 30 train/validation splits. |
| [export_feature_importance.py](step3_triage/update8_afaqk/export_feature_importance.py) | Full signed-coefficient / Gini CSVs for mg41, mg752, mg712, mg754. |
| [export_crosstabs.py](step3_triage/update8_afaqk/export_crosstabs.py) | Crosstab of every feature's mean in top-100 vs the rest for mg41 and mg752, sorted by standardized mean difference. |

## Formulation (unchanged from Update 1)

> Every month, for people released from the Johnson County jail in the past 12 months who are not in jail on the 1st, were flagged for mental health need by a jail assessment (booking screen, pretrial assessment or LSI-R), and have had no JCMHC service in the past 90 days, identify the 100 people most likely to be booked into jail for a new arrest within the next 12 months, so JCMHC can offer them proactive outreach before a crisis.

- **Ranking date:** 1st of each month. **List size:** 100 (JCMHC's monthly capacity).
- **Outcome:** jail booking for a new arrest (types VIEW, WARR, BW) within 12 months.
- **Primary metric:** precision@100 on each monthly validation list.
- **Primary fairness metric:** TPR (recall) parity across race (B vs W) and sex (FEMALE vs MALE) — assistive intervention, small flagged fraction.

## Final model selection

Two paired-t comparisons across 30 splits ([significance_results.md](step3_triage/update8_afaqk/exports/significance_results.md)) show LR and RF are statistically indistinguishable (p=0.68), and that adding race+sex as features does not change precision (LR blind vs demog p=0.73; RF blind vs demog p=0.47). Selected models:

| Role | Model group | Config | Hyperparameters |
|---|---|---|---|
| Production LR | **mg752** (demog) | `jail_mh2_update8_hypothesis_demog` | C=0.1, L2, saga, 116 features (incl. race, sex one-hots) |
| Comparison LR | mg41 (blind) | `jail_mh2_update8_team` | same hyperparameters, 107 features |
| Production RF | **mg754** (demog) | `jail_mh2_update8_hypothesis_demog` | 500 trees, depth 5, max_features=sqrt, 116 features |
| Comparison RF | mg712 (blind) | `jail_mh2_update8_rf3500` | same hyperparameters, 107 features |
| Commonsense baseline | BaselineRankMultiFeature | `jail_mh2_update8_team` | Ranks on prior new-arrest count. Precision@100 ≈ 45%. |

## Data decisions (all verified against the database)

- Jail bookings are stored twice in the source; `semantic.bookings` has one row per booking.
- Jail ids are zero-padded to 9 characters to match the county crosswalk.
- Ids the county matched to more than one person are linked to nobody (about 12% of mental health service rows). We do not guess.
- Mental health services come from the cleaned table; health department data from raw (the cleaned table is exactly doubled).
- Jail booking data are complete through June 2019; 2018-06-01 is the latest validation date with a full 12-month outcome window.
- Baseline prior-arrest-count feature (`mhs_total` as a signal): the single valid baseline only from 2016-12 onward (see team memory on BJMHS gap).
- Remote county tables have no planner statistics; use `SET enable_nestloop = off` for ad-hoc queries.

## Caveats

Our label is **observed jail rebooking following a new arrest**, not a direct measure of criminal behavior or mental-health need. Because the label is mediated by policing, observed TPR disparity may reflect upstream differences in the label-generating process as well as model behavior. Disparity is diagnostic; it does not prove the model is biased.
