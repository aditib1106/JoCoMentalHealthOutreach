# Jail MH 2 — Final Presentation Context Pack

> **Purpose of this document:** full project context for an LLM that will help build the
> final presentation slide deck. It captures everything already produced and committed
> (the "80%"), then lists the slides/decisions that still need the team's own input (the "20%").
> Team: Aditi Bagwe, Afaq Khan, Vidhi Kothari. Course: CMU MLPolicyLab (Fall 2026).

---

## 0. One-paragraph summary

Every month, Johnson County Mental Health Center (JCMHC) can proactively contact ~100 people.
We build a model that, each month, ranks people recently released from the Johnson County jail
(flagged for a mental-health need, not currently engaged with JCMHC) by their risk of being
re-booked into jail on a new arrest within 12 months, so JCMHC can offer outreach to the 100
highest-risk. The model is evaluated at **precision@100** (matching the 100-person capacity),
validated over **30 monthly time splits** (2016-01 → 2018-06), and audited for fairness on
**race and sex**. The selected model is a **logistic regression** (it ties shallow/large random
forests, which do not help — features, mostly criminal history, are the bottleneck). A fairness
audit shows a real precision-vs-recall-parity tradeoff that we surface to JCMHC rather than
decide unilaterally.

---

## 1. Problem & policy framing

- **Decision maker:** JCMHC outreach staff.
- **Decision:** who to contact proactively each month with an offer of mental-health services.
- **Capacity:** ~100 people per month (hard operational constraint → drives precision@100).
- **Intervention type:** *assistive* (an offer a person can decline), small fraction of cohort.
  This is the key fact that routes the fairness choice (see §9).
- **Why it matters:** people cycling through jail with mental-health needs are under-served;
  proactive outreach can interrupt the cycle. Getting the ranking right means scarce outreach
  slots reach people who would otherwise be re-arrested.
- **Equity/efficiency/effectiveness:** efficiency = precision@100 (don't waste slots);
  equity = recall parity across race/sex (don't systematically under-serve a group);
  effectiveness = whether outreach actually reduces re-booking (not directly measurable here;
  a caveat).

## 2. Data

- Source: Johnson County DDJ integrated data (`semantic.*` schema), database
  `johnson_county_ddj_jail_mh2` on the course server.
- Tables used: `semantic.bookings`, `booking_types`, `jcmhc_services`, `jcmhc_calls`,
  `ambulance_runs`, `lsir`, `pretrial`.
- Cohort/label counts (verified in DBeaver and against the Triage run — they match):
  | as_of_date | total rows | label=1 | label=0 | base rate |
  |---|---|---|---|---|
  | 2017-05-01 | 3,284 | 921 | 2,363 | ~28% |
  | 2018-05-01 | 4,462 | 1,150 | 3,312 | ~26% |
  | 2018-06-01 | 4,526 | 1,160 | — | 25.6% |
- Average cohort ~3,233 people per split; overall base rate **0.273**.

## 3. ML formulation

- **Rows (unit of prediction):** one eligible person on the 1st of each month.
- **Cohort filter:** released from JoCo jail in past 12 months; not in jail on the 1st;
  flagged for a mental-health need by a jail assessment (BJMHS referral, pretrial MH flag,
  or LSI-R MH items); no JCMHC service in the prior 90 days.
- **Label:** 1 if the person has a new-arrest booking (booking types `VIEW`, `WARR`, `BW`)
  within the next 12 months, else 0.
- **Features:** 107 features in 8 blocks (triage count), from the config
  `mcrt_triage_config_rf500.yaml` / `mcrt_triage_config_team.yaml`:
  - `jail` — bookings count, screen-referred, mhs_total, stay days, prior-gap days,
    prior new-arrest count, days since last booking (intervals 6mo/1yr/3yr/all)
  - `age` — birth_year (averaged, interval 'all'; Update-6 feedback: own block, avg not max)
  - `jailrel` — days since last completed release
  - `mhsvc` — JCMHC services count + days since last
  - `mhcall` — JCMHC crisis-call count + days since last
  - `amb` — ambulance runs count + behavioral count
  - `ambbeh` — days since last behavioral ambulance run
  - `risk` — LSI-R score, pretrial risk level, pretrial MH flag
  - Imputation is **per-metric** (not blanket zero): counts→zero, scores→mean, days_since→99999.
  - Demographics (race, sex) are **held out of features** — used only for the fairness audit.

## 4. Validation methodology

- **Temporal cross-validation:** 30 monthly walk-forward splits, monthly retraining,
  1-year label horizon, no label buffer, max 20-year training history.
- Validation dates run 2016-01-01 … 2018-06-01 (end dates exclusive).
- 3 most recent train/validation pairs (illustrative — all 30 implemented in config):
  | Pair | Train rows (latest as-of) | Validation as-of |
  |---|---|---|
  | 1 | 2017-04-01 | 2018-04-01 |
  | 2 | 2017-05-01 | 2018-05-01 |
  | 3 (most recent) | 2017-06-01 | 2018-06-01 |
- **Selection metric:** average **precision@100** across all 30 splits, among models scored
  on *every* split; SD as a tie-break (JCMHC runs this monthly, so consistency > single peak).
- Also logged: recall@100 and full precision/recall@k 1–100 for PR-k curves.

## 5. Baselines (what JCMHC could do today without ML)

- **Base rate / prior:** random 100 from the cohort ≈ 25.6–28%.
- Four `BaselineRankMultiFeature` rules:
  1. Highest BJMHS jail mental-health screen score
  2. Highest LSI-R score (pretrial risk as tie-break)
  3. Longest cumulative time in jail
  4. Most prior new-arrest bookings  ← **best baseline, ~0.43–0.47 precision@100**
- Finding: mental-health instruments beat base rate by only 2–5 points (SE ≈ 4.4 at top-100);
  criminal-history baselines (prior new-arrest count) do better. Ordering as expected —
  reoffending instruments beat mental-illness instruments; raw prior-arrest counts beat both.
- **Data caveat:** BJMHS `mhs_total` is near-empty before 2016 (3 rows in 2014, 0 in 2015),
  so baseline model-group 472 only produces valid predictions from 2016-12 onward.

## 6. Models trained (full inventory, current state in DB)

All results are in `test_results.evaluations` (performance) and `test_results.aequitas`
(fairness). Models are grouped by `model_comment`:

| model_comment | Types | Groups | Splits scored | Notes |
|---|---|---|---|---|
| (Aditi's medium run, `built_in_triage_run`=24) | LR, DT, RF, ExtraTrees, AdaBoost, baselines, Dummy | 290 planned (~8,700 models) | LR/DT/baselines all 30; **RF only 21/30** (largest didn't finish); ExtraTrees/AdaBoost 20/30 | Original U7 grid |
| `jail_mh2_update7_rf_afaqk` | RF extremes + baselines + Dummy | 11 (6 RF) | all 30 | n_estimators [10, 5000] × max_depth [2, 10, null] |
| `jail_mh2_update8_team` | LR, DT, baselines, Dummy | 131 | all 30 | re-audited to get LR/DT fairness rows on all dates |
| `jail_mh2_update8_rf3500` | RF | 60 | all 30 | **this session's new run** — see below |

**New RF run this session** (config `mcrt_triage_config_rf500.yaml`, script `run_rf3500.py`):
- Per prof's feedback ("don't tune n_estimators, pick large; tune depth + max_features"),
  then narrowed to fit compute budget:
  - `n_estimators: [500]` (originally planned 3500; reduced to 500 for runtime — the config
    filename/comment says rf3500 for history but the grid value is 500)
  - `max_depth: [2, 5, 10, 20, null]`
  - `max_features: ['sqrt', 'log2', 0.25, 0.5]`
  - `min_samples_split: [2, 10, 50]`
  - `criterion: gini`, `random_state: 2193`
  - = 1×5×4×3 = **60 model groups × 30 splits = 1,800 models**, all completed, 0 failures.
- `random_seed: 4852775` at config top level so the existing feature matrices were reused
  (no matrix recompute). Run on the server detached; finished cleanly.

## 7. Results — performance

- **Best by precision@100 on 2018-06-01 (final validation list):**
  | Rank | Model group | Type | precision@100 |
  |---|---|---|---|
  | 1 | mg31 | Logistic regression | **0.700** |
  | 2 | mg41 | Logistic regression | 0.690 |
  | 3 | mg30 / mg42 / mg43 | Logistic regression | 0.670 |
  | 4 | mg515 | Random forest (500 est) | 0.610 |
  | 5 | mg485 | Random forest (U7, 5000 est) | 0.580 |
- **Best by average precision@100 over all 30 splits** (the actual selection metric):
  - **mg41** — LR, C=0.1, L2, saga — **0.65 (SD 0.04)**; 0.69 on 2018-06-01 ← **SELECTED**
  - mg30 — LR, C=1, L1, saga — 0.65 (SD 0.05); 0.68 on 2018-06-01
  - Best RF reaches ~0.65 average too but historically scored on fewer splits.
- **Headline comparison:** base rate ~0.27, best baseline (prior new-arrest count) ~0.47,
  best ML ~0.65 average / ~0.70 on last list.
- **Key narrative:** LR and shallow/large RFs converge on the same answer; deeper/larger
  forests (up to 5000 trees) do not help → **features (mostly criminal history) are the
  bottleneck, not model complexity.** We take the simpler, more stable LR.
- **Over-time plot:** `exports/results_over_time_u8.png` — precision@100 for every model group
  across all 30 dates, base rate (Dummy), rule baselines, and a best-case envelope. Regenerated
  this session so **RF now covers all 30 dates** (the medium-run RF lines previously stopped at
  Sep 2017 because those groups scored on only 21/30 splits). Script: `plot_over_time_u8.py`
  (queries by `model_comment`, 150 RF + 112 DT + 14 LR + 8 baseline groups).

## 8. Model interpretation (selected model mg41, LR C=0.1 L2)

- Refit on last training set, validation 2018-06-01 (N=4,526, positives=1,160):
  precision@100 = 0.69, recall@100 = 6%.
- **Signed importances (log-odds per 1 SD):**
  - Strongest **risk-lowering**: `jail_..._days_since_min` (days since last jail release,
    odds ratio ~0.12/SD) — more recently released → higher risk.
  - Strongest **risk-raising**: prior new-arrest counts (1yr, all, 3yr, 6mo), then ambulance
    runs (1yr), birth year (younger → higher), longest jail stay, LSI-R score, bookings count.
  - 45 of 107 coefficients negative but mostly small (e.g. more prior JCMHC services → lower
    score, likely because those people are already in care).
- **Crosstab (top-100 vs other 4,426, mean ratio):** new-arrest bookings past 6mo 3.9×,
  ambulance runs 3.8×, JCMHC services 3.5×, bookings all-history 3.1×, …, days since last
  release 0.40× (top-100 avg 78 days vs 195). 5 of top-10 crosstab features also in top-10
  importances (all arrest/booking counts).
- Interpretation caveat: importances are odds ratios per SD, shift with correlated features,
  say nothing about individuals/causes; crosstabs are descriptive, depend on k, can reflect
  imputation artifacts.

## 9. Bias & fairness analysis

- **Tool:** triage's built-in **aequitas** bias audit (`bias_audit_config` in the model config,
  so audit rows are written automatically during evaluation — no separate retrain step).
- **Attributes:** race and sex, pulled from `semantic.bookings` as of the booking date.
- **Protected groups:** Black (race), Female (sex). (Asian n<40, Native American n=2 — too
  small to audit reliably. Cohort has 998 Black people, 1,435 women on the last list.)
- **Reference groups:** White, Male (majority groups).
- **Threshold:** top_n = 100 (the deployment threshold).
- **Primary metric — Recall / TPR parity.** The course fairness tree routes *assistive +
  small-fraction* interventions to Recall Parity: among people who will be re-booked, each
  group should have a similar chance of being contacted.
- **Secondary diagnostic — FDR parity.** Reported but not a second objective — Chouldechova's
  incompatibility result: can't balance both when base rates differ.
- **Outputs (all in `exports/`):**
  - `disparities.csv` — 452 rows (226 model groups × 2 attributes), 2018-06-01, top-100.
  - 4 scatter plots: `tpr_disparity_{race,sex}.png`, `fdr_disparity_{race,sex}.png` —
    every model group, x = precision@100, y = disparity (group/reference), dashed line at 1.0.
    224 non-Dummy points each: 90 RF + 112 DT + 14 LR + 8 baseline.
  - 4 Pareto plots: `*_pareto.png` — same axes, Pareto-optimal models highlighted/labeled,
    the rest faded. (Script `recommendations.py`.)
  - `recommendations.txt` — Pareto rankings + a primary recommendation.
- **Pareto-optimal models, TPR disparity Black vs White (precision, disparity, dist-from-parity):**
  - mg31 (LR): 0.700, 0.931, 0.069
  - mg41 (LR): 0.690, 1.027, 0.027
  - mg30 / mg42 / mg43 (LR): 0.670, 0.986, 0.014
  - mg483 (RF): 0.540, 0.997, 0.003  ← fairness-first
- **Recommendation logic (from `recommendations.txt`):**
  - Highest precision: **mg31 (LR)** — 0.700, TPR disparity 0.931
  - Best TPR parity: **mg483 (RF)** — 0.540, TPR disparity 0.997
  - Best balance (recommended): **mg30 (LR)** — 0.670, TPR disparity 0.986
  - (mg41, the performance-selected model, is also on the frontier at 0.690 / 1.027.)
- **Data artifact to mention:** several Decision Tree groups have *undefined* FDR disparity
  (flagged zero people from one group in the top-100 → 0/0). Dropped from the Pareto analysis.
- **Sample-size caveat:** top-100 holds only ~21 Black people and ~27 women on this list;
  one or two people can swing a ratio. A sensitivity check across all 30 lists is future work.

## 10. Repository & file map

- **Upstream repo:** `github.com/dssg/mlpolicylab_fall26_jail_mh2`
  - branch `update7-models` — Aditi's U7 modeling (config `mcrt_triage_config_medium.yaml`,
    `run.py`, `run_audition.py`, `interpret_model.py`, `plot_over_time.py`, PR-k scripts).
  - branch `update8-fairness` — this session's work (also mirrored to
    `origin` = `aditib1106/JoCoMentalHealthOutreach`, branch `u8-vidhi-local`).
- **Our files** under `step3_triage/update8_afaqk/`:
  - `mcrt_triage_config_rf500.yaml` — the RF grid (n_estimators=500 + depth/features/split grid).
  - `run_rf3500.py` — runs that config, reuses existing matrices.
  - `mcrt_triage_config_team.yaml` + `run_team.py` — the LR/DT/baseline re-audit run.
  - `fairness_plots.py` — 4 scatter plots from `test_results.aequitas` (3 model_comments).
  - `recommendations.py` — Pareto analysis, 4 highlighted plots, `recommendations.txt`.
  - `plot_over_time_u8.py` — complete-coverage precision-over-time plot.
  - `CONTEXT.md` — chronological team record of bugs/fixes from U7→U8.
  - `exports/` — `disparities.csv`, 4 scatter PNGs, 4 pareto PNGs, `recommendations.txt`,
    `results_over_time_u8.png`.
- **Note:** `save_predictions=False` on the runs, so per-person prediction rows are not stored;
  evaluations and aequitas rows are. PR-k / interpretability refits reload the model pickle.

## 11. Numbers cheat-sheet (for slides)

- Base rate ≈ 0.27 (25.6% on 2018-06-01). Best baseline ≈ 0.47. Best ML avg ≈ 0.65, peak ≈ 0.70.
- Selected model: **mg41, logistic regression, C=0.1, L2, saga**, 107 features, avg prec@100
  0.65 (SD 0.04).
- Standard error at top-100 ≈ 4.4 points — top models are within ~0.3 pts, treated as tied.
- 30 monthly splits, 2016-01 → 2018-06. Cohort ≈ 3,233/month.
- Fairness: Recall/TPR parity primary; Black/Female protected; White/Male reference; top-100.

---

## 12. THE 20% — still needs the team's input (not yet in the repo)

These are decisions or narrative the deck needs that are **not** derivable from the committed
artifacts. An LLM building the deck should ask the team about each:

1. **Problem/motivation slide (2 min, decision-maker framing).** The repo has the technical
   analytical-formulation slide, but not a plain-language opener: *why* JCMHC should care,
   what the status quo costs, and the equity/efficiency/effectiveness tradeoff in their words.
   → Need: the team's framing of the policy stakes for a non-ML audience.

2. **Which model to actually recommend.** Two defensible choices, and the team must pick:
   - **mg41 (LR)** — selected on average precision@100 (0.65), simple, stable, interpretable,
     and on the fairness frontier (TPR disparity 1.027). *Our default recommendation.*
   - **mg483 (RF)** — fairness-first: ~16 points less precision (0.54) for near-perfect
     race-recall parity (0.997).
   → Need: does the team recommend the performance pick (mg41) or put the explicit
   precision-vs-parity tradeoff to JCMHC as a choice? (The fairness slides frame it as a
   tradeoff "to put to JCMHC rather than decide unilaterally" — confirm that's still the stance.)

3. **Updated bias discussion slide.** The existing Update-7 discussion slide only reasons about
   the 6 RF extremes (mg 483/484/485/487). With 224 model groups now audited, the narrative
   should be rewritten (e.g. LR cluster sits high-precision near race parity; RF spreads wider;
   DT lower precision). → Need: the team's chosen takeaway from the new, denser scatter plots.

4. **Policy recommendations slide (1 min).** `recommendations.txt` gives the model ranking, but
   not the *policy* actions. → Need: concrete recommendations in JCMHC's terms — e.g. "deploy
   mg41 monthly, review the top-100 list for the recall-parity gap, re-audit quarterly."

5. **Caveats slide (2 min).** Material exists scattered (pre-2016 BJMHS gap; small N in top-100
   swinging fairness ratios; label = *re-arrest*, a policing-shaped proxy, not a mental-health
   crisis; features dominated by criminal history; effectiveness of outreach itself unmeasured;
   possible label leakage checked but worth stating). → Need: which caveats the team wants to
   foreground for a policy audience, and any they'd add.

6. **Future work slide (1 min).** Candidates from prior updates: finish scoring the largest
   forests; add unused features (warrants, charge groups, probation, days-to-first-service);
   sensitivity analysis of fairness across all 30 lists; measure outreach effectiveness.
   → Need: the team's prioritization.

7. **PR-k curve refresh (optional).** The current PR-k slide shows an old RF (Group 19, 50 trees
   depth 5, 0.58) and an LR refit (0.66) vs best baseline (0.43). If the team wants the new RF
   500 grid represented, a fresh PR-k refit would be needed (predictions aren't stored, so this
   means a focused refit). → Need: decide whether to refresh or keep the existing curves.

8. **Timing/trimming for the 15-minute limit + the "last 30 seconds" plan.** Purely the team's
   call. → Need: what the single most important takeaway is if they run out of time.
