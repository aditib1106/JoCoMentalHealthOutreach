# Significance test results — Update 8

## Per-model summary across 30 monthly splits

| model | n | mean | SD | min | max |
|---|---|---|---|---|---|
| lr_blind | 30 | 0.6493 | 0.0381 | 0.5600 | 0.7200 |
| rf_blind | 30 | 0.6467 | 0.0422 | 0.5700 | 0.7200 |
| lr_demog | 30 | 0.6507 | 0.0440 | 0.5500 | 0.7500 |
| rf_demog | 30 | 0.6433 | 0.0446 | 0.5400 | 0.7200 |

## Rank table — mean precision@100 desc (what the code actually used)

| rank | model | mean | SD |
|---|---|---|---|
| 1 | lr_demog | 0.6507 | 0.0440 |
| 2 | lr_blind | 0.6493 | 0.0381 |
| 3 | rf_blind | 0.6467 | 0.0422 |
| 4 | rf_demog | 0.6433 | 0.0446 |

*Note: our selection code (`step3_triage/interpret_model.py`) orders by mean only. SD is reported here for transparency and does not break ties in the actual code path.*

## Regime A — status quo (no race/sex features)

- **LR_blind (mg41) vs RF_blind (mg712)**  (n=30)
    - mean(a)=0.6493  SD(a)=0.0381
    - mean(b)=0.6467  SD(b)=0.0422
    - mean diff (a - b) = **+0.0027**  [95% CI: -0.0105, +0.0159]
    - paired t: t=0.413, p=0.6823
    - Wilcoxon: W=164.50, p=0.5547

Verdict: at alpha=0.05, LR vs RF are **not** statistically distinguishable (paired t p=0.6823).

## Regime B — race and sex included as features

- **LR_demog (mg752) vs RF_demog (mg754)**  (n=30)
    - mean(a)=0.6507  SD(a)=0.0440
    - mean(b)=0.6433  SD(b)=0.0446
    - mean diff (a - b) = **+0.0073**  [95% CI: -0.0090, +0.0237]
    - paired t: t=0.916, p=0.3673
    - Wilcoxon: W=177.50, p=0.3863

Verdict: at alpha=0.05, LR vs RF are **not** statistically distinguishable (paired t p=0.3673).

## Blind vs demog within each family

### LR

- **LR_demog (mg752) vs LR_blind (mg41)**  (n=30)
    - mean(a)=0.6507  SD(a)=0.0440
    - mean(b)=0.6493  SD(b)=0.0381
    - mean diff (a - b) = **+0.0013**  [95% CI: -0.0066, +0.0092]
    - paired t: t=0.346, p=0.7321
    - Wilcoxon: W=155.50, p=0.6078

Verdict: adding demographics to LR **not** statistically distinguishable from the blind LR (p=0.7321).

### RF

- **RF_demog (mg754) vs RF_blind (mg712)**  (n=30)
    - mean(a)=0.6433  SD(a)=0.0446
    - mean(b)=0.6467  SD(b)=0.0422
    - mean diff (a - b) = **-0.0033**  [95% CI: -0.0127, +0.0060]
    - paired t: t=-0.731, p=0.4704
    - Wilcoxon: W=110.50, p=0.4015

Verdict: adding demographics to RF **not** statistically distinguishable from the blind RF (p=0.4704).
