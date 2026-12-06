"""Paired statistical significance tests for LR vs RF in two regimes.

Regime A (status quo, no race/sex as features):
    LR mg41  (model_comment = jail_mh2_update8_team)
    RF mg712 (model_comment = jail_mh2_update8_rf3500)

Regime B (race + sex included as features):
    LR + RF trained in run_hypothesis_demog.py
    (model_comment = jail_mh2_update8_hypothesis_demog)

Across 30 monthly validation splits, we compute paired-t and Wilcoxon
signed-rank tests on precision@100 differences, plus mean/SD/CI.

Also compares blind-vs-demog within each family (LR_blind vs LR_demog,
RF_blind vs RF_demog) to measure what adding demographics did.

Outputs:
    exports/significance_paired_scores.csv
    exports/significance_results.md
    exports/significance_diffs.png
"""
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sqlalchemy as sa
import yaml
from scipy import stats

DATABASE = "johnson_county_ddj_jail_mh2"
OUT_DIR = "/class/groups/jail_mh2/step3_triage/update8_afaqk/exports"

BLIND_COMMENTS = ("jail_mh2_update8_team", "jail_mh2_update8_rf3500")
DEMOG_COMMENT = "jail_mh2_update8_hypothesis_demog"

BLIND_LR_MG = 41
BLIND_RF_MG = 712


def engine():
    with open(Path.home() / "database.yaml") as f:
        cfg = yaml.safe_load(f)
    url = sa.engine.url.URL.create(
        "postgresql+psycopg2",
        host=cfg["host"], username=cfg["user"],
        password=cfg["pass"], port=cfg["port"], database=DATABASE,
    )
    return sa.create_engine(url, connect_args={
        "options": "-c enable_nestloop=off -c role=jail_mh2"})


def resolve_demog_mgs(eng):
    """Find the mg ids for the LR and RF trained in the demog run."""
    q = sa.text("""
        SELECT DISTINCT m.model_group_id,
               split_part(m.model_type, '.', -1) AS mtype
        FROM triage_metadata.models m
        WHERE m.model_comment = :c
    """)
    with eng.connect() as c:
        df = pd.read_sql(q, c, params={"c": DEMOG_COMMENT})
    lr = int(df[df.mtype == "ScaledLogisticRegression"].model_group_id.iloc[0])
    rf = int(df[df.mtype == "RandomForestClassifier"].model_group_id.iloc[0])
    return lr, rf


def fetch_scores(eng, mg_ids, comments):
    q = sa.text("""
        SELECT DISTINCT ON (m.model_group_id, e.evaluation_start_time::date)
               m.model_group_id,
               split_part(m.model_type, '.', -1) AS mtype,
               e.evaluation_start_time::date AS d,
               e.stochastic_value            AS prec100
        FROM test_results.evaluations e
        JOIN triage_metadata.models m USING (model_id)
        WHERE m.model_comment  = ANY(:c)
          AND m.model_group_id = ANY(:mg)
          AND e.metric = 'precision@' AND e.parameter = '100_abs'
          AND e.subset_hash = ''
        ORDER BY m.model_group_id, e.evaluation_start_time::date, m.model_id DESC
    """)
    with eng.connect() as c:
        df = pd.read_sql(q, c, params={"c": list(comments), "mg": list(mg_ids)})
    df["d"] = pd.to_datetime(df["d"])
    return df


def paired_test(a, b, name_a, name_b):
    """Return a dict of paired-sample stats for a (treatment) - b (reference)."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    d = a - b
    n = len(d)
    mean_d = d.mean()
    sd_d = d.std(ddof=1)
    se_d = sd_d / np.sqrt(n)
    tcrit = stats.t.ppf(0.975, df=n - 1)
    ci = (mean_d - tcrit * se_d, mean_d + tcrit * se_d)

    t_stat, t_p = stats.ttest_rel(a, b)
    try:
        w_stat, w_p = stats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided")
    except ValueError:
        w_stat, w_p = float("nan"), float("nan")

    return {
        "comparison":  f"{name_a} vs {name_b}",
        "n":           n,
        "mean_a":      a.mean(),
        "sd_a":        a.std(ddof=1),
        "mean_b":      b.mean(),
        "sd_b":        b.std(ddof=1),
        "mean_diff":   mean_d,
        "sd_diff":     sd_d,
        "ci95_low":    ci[0],
        "ci95_high":   ci[1],
        "t_stat":      t_stat,
        "t_pvalue":    t_p,
        "w_stat":      w_stat,
        "w_pvalue":    w_p,
    }


def fmt_row(r):
    return (
        f"- **{r['comparison']}**  (n={r['n']})\n"
        f"    - mean(a)={r['mean_a']:.4f}  SD(a)={r['sd_a']:.4f}\n"
        f"    - mean(b)={r['mean_b']:.4f}  SD(b)={r['sd_b']:.4f}\n"
        f"    - mean diff (a - b) = **{r['mean_diff']:+.4f}**  "
        f"[95% CI: {r['ci95_low']:+.4f}, {r['ci95_high']:+.4f}]\n"
        f"    - paired t: t={r['t_stat']:.3f}, p={r['t_pvalue']:.4f}\n"
        f"    - Wilcoxon: W={r['w_stat']:.2f}, p={r['w_pvalue']:.4f}\n"
    )


def verdict(p, alpha=0.05):
    return "statistically distinguishable" if p < alpha else "**not** statistically distinguishable"


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    eng = engine()

    demog_lr_mg, demog_rf_mg = resolve_demog_mgs(eng)
    print(f"Resolved demog mgs: LR={demog_lr_mg}, RF={demog_rf_mg}")

    blind = fetch_scores(eng, [BLIND_LR_MG, BLIND_RF_MG], BLIND_COMMENTS)
    demog = fetch_scores(eng, [demog_lr_mg, demog_rf_mg], [DEMOG_COMMENT])

    lr_blind = blind[blind.model_group_id == BLIND_LR_MG].set_index("d")["prec100"]
    rf_blind = blind[blind.model_group_id == BLIND_RF_MG].set_index("d")["prec100"]
    lr_demog = demog[demog.model_group_id == demog_lr_mg].set_index("d")["prec100"]
    rf_demog = demog[demog.model_group_id == demog_rf_mg].set_index("d")["prec100"]

    wide = pd.concat({
        "lr_blind": lr_blind,
        "rf_blind": rf_blind,
        "lr_demog": lr_demog,
        "rf_demog": rf_demog,
    }, axis=1).sort_index()

    print(f"Dates covered: {wide.index.min().date()} to {wide.index.max().date()}  (n={len(wide)})")
    assert wide.notna().all().all(), f"Missing entries:\n{wide[wide.isna().any(axis=1)]}"
    assert len(wide) == 30, f"Expected 30 splits, got {len(wide)}"

    wide.to_csv(os.path.join(OUT_DIR, "significance_paired_scores.csv"), index_label="date")

    results = [
        paired_test(wide.lr_blind, wide.rf_blind, "LR_blind (mg41)",  f"RF_blind (mg712)"),
        paired_test(wide.lr_demog, wide.rf_demog, f"LR_demog (mg{demog_lr_mg})", f"RF_demog (mg{demog_rf_mg})"),
        paired_test(wide.lr_demog, wide.lr_blind, f"LR_demog (mg{demog_lr_mg})", "LR_blind (mg41)"),
        paired_test(wide.rf_demog, wide.rf_blind, f"RF_demog (mg{demog_rf_mg})", "RF_blind (mg712)"),
    ]

    # Per-model summary table
    summary = pd.DataFrame({
        name: {
            "n":    int(wide[name].count()),
            "mean": wide[name].mean(),
            "sd":   wide[name].std(ddof=1),
            "min":  wide[name].min(),
            "max":  wide[name].max(),
        } for name in wide.columns
    }).T

    # Rank table (reflects actual selection logic: mean desc only, SD alongside)
    rank_tbl = summary.sort_values("mean", ascending=False)

    # ---- Markdown report ----
    lines = []
    lines.append("# Significance test results — Update 8")
    lines.append("")
    lines.append("## Per-model summary across 30 monthly splits")
    lines.append("")
    lines.append("| model | n | mean | SD | min | max |")
    lines.append("|---|---|---|---|---|---|")
    for name, r in summary.iterrows():
        lines.append(f"| {name} | {int(r['n'])} | {r['mean']:.4f} | {r['sd']:.4f} | {r['min']:.4f} | {r['max']:.4f} |")
    lines.append("")

    lines.append("## Rank table — mean precision@100 desc (what the code actually used)")
    lines.append("")
    lines.append("| rank | model | mean | SD |")
    lines.append("|---|---|---|---|")
    for i, (name, r) in enumerate(rank_tbl.iterrows(), 1):
        lines.append(f"| {i} | {name} | {r['mean']:.4f} | {r['sd']:.4f} |")
    lines.append("")
    lines.append("*Note: our selection code (`step3_triage/interpret_model.py`) orders by mean only. "
                 "SD is reported here for transparency and does not break ties in the actual code path.*")
    lines.append("")

    lines.append("## Regime A — status quo (no race/sex features)")
    lines.append("")
    lines.append(fmt_row(results[0]))
    lines.append(f"Verdict: at alpha=0.05, LR vs RF are {verdict(results[0]['t_pvalue'])} "
                 f"(paired t p={results[0]['t_pvalue']:.4f}).")
    lines.append("")

    lines.append("## Regime B — race and sex included as features")
    lines.append("")
    lines.append(fmt_row(results[1]))
    lines.append(f"Verdict: at alpha=0.05, LR vs RF are {verdict(results[1]['t_pvalue'])} "
                 f"(paired t p={results[1]['t_pvalue']:.4f}).")
    lines.append("")

    lines.append("## Blind vs demog within each family")
    lines.append("")
    lines.append("### LR")
    lines.append("")
    lines.append(fmt_row(results[2]))
    lines.append(f"Verdict: adding demographics to LR {verdict(results[2]['t_pvalue'])} "
                 f"from the blind LR (p={results[2]['t_pvalue']:.4f}).")
    lines.append("")
    lines.append("### RF")
    lines.append("")
    lines.append(fmt_row(results[3]))
    lines.append(f"Verdict: adding demographics to RF {verdict(results[3]['t_pvalue'])} "
                 f"from the blind RF (p={results[3]['t_pvalue']:.4f}).")
    lines.append("")

    report_path = os.path.join(OUT_DIR, "significance_results.md")
    with open(report_path, "w") as f:
        f.write("\n".join(lines))
    print(f"wrote {report_path}")

    # ---- Diffs plot ----
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(wide.index, wide.lr_blind - wide.rf_blind, marker="o", label="LR_blind - RF_blind", color="#1f77b4")
    ax.plot(wide.index, wide.lr_demog - wide.rf_demog, marker="s", label="LR_demog - RF_demog", color="#d62728")
    ax.axhline(0, color="k", lw=0.8, ls="--")
    ax.set_xlabel("Validation as-of date")
    ax.set_ylabel("Per-month precision@100 difference (LR - RF)")
    ax.set_title("Paired per-month differences, both regimes")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "significance_diffs.png"), dpi=200)
    plt.close(fig)
    print(f"wrote {os.path.join(OUT_DIR, 'significance_diffs.png')}")

    # Echo to terminal
    print()
    print("\n".join(lines))


if __name__ == "__main__":
    main()
