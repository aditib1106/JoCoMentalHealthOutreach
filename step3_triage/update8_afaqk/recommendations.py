"""Pareto-frontier analysis for Update 8 recommendations slide.

Reads disparities.csv, computes which models are Pareto-optimal on the
precision vs TPR-parity tradeoff, produces 4 highlighted scatter plots,
and writes a plain-text recommendations summary.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

CSV_PATH = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports/disparities.csv'
OUT_DIR  = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports'
EVAL_DATE = '2018-06-01'

TYPE_STYLE = {
    'RandomForestClassifier':    ('#d62728', '^', 'Random forest'),
    'ScaledLogisticRegression':  ('#1f77b4', 'o', 'Logistic regression'),
    'DecisionTreeClassifier':    ('#2ca02c', 'D', 'Decision tree'),
    'BaselineRankMultiFeature':  ('#888888', 's', 'Baseline'),
}


def pareto_mask(prec, fair_dist):
    """True where no other model beats on both precision and fairness distance."""
    n = len(prec)
    dominated = np.zeros(n, dtype=bool)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if (prec[j] >= prec[i] and fair_dist[j] <= fair_dist[i] and
                    (prec[j] > prec[i] or fair_dist[j] < fair_dist[i])):
                dominated[i] = True
                break
    return ~dominated


def scatter_pareto(df, ycol, title, ylabel, path):
    """Scatter with all models faded, Pareto-optimal ones highlighted + labeled."""
    plot_df = df[~df.mtype.str.contains('Dummy')].copy()
    # Drop undefined disparities (group had 0 flagged in top-100 → ratio undefined)
    plot_df = plot_df[plot_df[ycol].notna()]
    plot_df['fair_dist'] = (plot_df[ycol] - 1.0).abs()
    mask = pareto_mask(plot_df.precision_at_100.values, plot_df.fair_dist.values)
    pareto = plot_df[mask]
    rest   = plot_df[~mask]

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.scatter(rest.precision_at_100, rest[ycol], c='#cccccc', s=35, alpha=0.4,
               zorder=1, label='Other models')

    for mtype, (color, marker, label) in TYPE_STYLE.items():
        sub = pareto[pareto.mtype == mtype]
        if len(sub):
            ax.scatter(sub.precision_at_100, sub[ycol], c=color, marker=marker,
                       s=90, zorder=3, label=f'{label} (Pareto)')
            for _, r in sub.iterrows():
                ax.annotate(f"mg{int(r.model_group_id)}",
                            (r.precision_at_100, r[ycol]),
                            textcoords='offset points', xytext=(5, 4), fontsize=8,
                            color=color, fontweight='bold')

    ax.axhline(1.0, ls='--', c='k', lw=1)
    ax.set_xlabel(f'precision@100 (validation list {EVAL_DATE})')
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(loc='best', fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f'wrote {path}')
    return pareto


def model_label(row):
    short = {
        'RandomForestClassifier':   'RF',
        'ScaledLogisticRegression': 'LR',
        'DecisionTreeClassifier':   'DT',
        'BaselineRankMultiFeature': 'Baseline',
    }
    return f"mg{int(row.model_group_id)} ({short.get(row.mtype, row.mtype)})"


def write_recommendations(all_pareto, out_path):
    lines = []
    lines.append('Update 8 — Model Fairness Recommendations')
    lines.append('=' * 50)
    lines.append(f'Validation date: {EVAL_DATE}  |  Threshold: top-100')
    lines.append('')
    lines.append('Pareto-optimal models (maximize precision@100 AND minimize')
    lines.append('distance from TPR/FDR disparity = 1.0, i.e. closest to parity)')
    lines.append('')

    panels = [
        ('TPR disparity, Black vs White',  'race', 'tpr_disparity'),
        ('TPR disparity, Female vs Male',  'sex',  'tpr_disparity'),
        ('FDR disparity, Black vs White',  'race', 'fdr_disparity'),
        ('FDR disparity, Female vs Male',  'sex',  'fdr_disparity'),
    ]
    for panel_title, attr, ycol in panels:
        df = all_pareto[(attr, ycol)].copy()
        df = df.sort_values('precision_at_100', ascending=False)
        lines.append(f'--- {panel_title} ---')
        for _, r in df.iterrows():
            disp = r[ycol]
            lines.append(
                f"  {model_label(r):<30}  prec@100={r.precision_at_100:.3f}  "
                f"disparity={disp:.3f}  (dist from parity: {abs(disp-1):.3f})"
            )
        lines.append('')

    # Primary recommendation: TPR race (most policy-relevant metric)
    race_tpr = all_pareto[('race', 'tpr_disparity')].copy()
    race_tpr['fair_dist'] = (race_tpr['tpr_disparity'] - 1.0).abs()

    best_prec  = race_tpr.loc[race_tpr.precision_at_100.idxmax()]
    best_fair  = race_tpr.loc[race_tpr.fair_dist.idxmin()]
    # Combined score: normalize both axes then take harmonic mean
    race_tpr['norm_prec'] = (race_tpr.precision_at_100 - race_tpr.precision_at_100.min()) / \
                             (race_tpr.precision_at_100.max() - race_tpr.precision_at_100.min() + 1e-9)
    race_tpr['norm_fair'] = 1 - (race_tpr.fair_dist - race_tpr.fair_dist.min()) / \
                                 (race_tpr.fair_dist.max() - race_tpr.fair_dist.min() + 1e-9)
    race_tpr['score'] = 2 * race_tpr.norm_prec * race_tpr.norm_fair / \
                         (race_tpr.norm_prec + race_tpr.norm_fair + 1e-9)
    best_balance = race_tpr.loc[race_tpr.score.idxmax()]

    lines.append('PRIMARY RECOMMENDATION (TPR parity, Black vs White)')
    lines.append('-' * 50)
    lines.append(f"  Best precision:         {model_label(best_prec)}")
    lines.append(f"    prec@100={best_prec.precision_at_100:.3f}, TPR disparity={best_prec.tpr_disparity:.3f}")
    lines.append('')
    lines.append(f"  Best TPR parity:        {model_label(best_fair)}")
    lines.append(f"    prec@100={best_fair.precision_at_100:.3f}, TPR disparity={best_fair.tpr_disparity:.3f}")
    lines.append('')
    lines.append(f"  Best balance (recommended): {model_label(best_balance)}")
    lines.append(f"    prec@100={best_balance.precision_at_100:.3f}, TPR disparity={best_balance.tpr_disparity:.3f}")
    lines.append('')
    lines.append('Note: TPR (recall) parity is the primary fairness metric for this')
    lines.append('project because the intervention is assistive (outreach services)')
    lines.append('and the flagged population is small (<10% of cohort). Under the')
    lines.append("course fairness tree this points to Recall Parity as the goal.")

    text = '\n'.join(lines)
    with open(out_path, 'w') as f:
        f.write(text)
    print(f'wrote {out_path}')
    print()
    print(text)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    df = pd.read_csv(CSV_PATH)
    df['mtype'] = df.model_type.str.split('.').str[-1]
    df = df[~df.mtype.str.contains('Dummy')]

    panels = [
        ('race', 'B', 'W', 'tpr_disparity', 'TPR (recall) disparity, Black vs White',
         'TPR disparity (B / W)', 'tpr_disparity_race_pareto.png'),
        ('sex',  'FEMALE', 'MALE', 'tpr_disparity', 'TPR (recall) disparity, Female vs Male',
         'TPR disparity (FEMALE / MALE)', 'tpr_disparity_sex_pareto.png'),
        ('race', 'B', 'W', 'fdr_disparity', 'FDR disparity, Black vs White',
         'FDR disparity (B / W)', 'fdr_disparity_race_pareto.png'),
        ('sex',  'FEMALE', 'MALE', 'fdr_disparity', 'FDR disparity, Female vs Male',
         'FDR disparity (FEMALE / MALE)', 'fdr_disparity_sex_pareto.png'),
    ]

    all_pareto = {}
    for attr, prot, ref, ycol, title, ylabel, fname in panels:
        sub = df[(df.attribute == attr) & (df.protected_value == prot)].copy()
        pareto = scatter_pareto(sub, ycol, title, ylabel, os.path.join(OUT_DIR, fname))
        all_pareto[(attr, ycol)] = pareto

    write_recommendations(all_pareto, os.path.join(OUT_DIR, 'recommendations.txt'))


if __name__ == '__main__':
    main()
