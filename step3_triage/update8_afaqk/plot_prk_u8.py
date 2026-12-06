"""Offline PR-k curves for the Update 8 top-5 production models at 2018-06-01.

Loads each model's pickle and its 2018-06-01 test matrix straight from disk
(no refit, no re-scoring against the DB). Computes precision and recall as a
function of top-k and produces:
  * one PNG per model with the PR-k and recall curves
  * one combined PNG overlaying all precision curves for side-by-side comparison
  * one CSV of per-model (k, precision, recall) rows

Targets:
  mg41  LR blind  (production LR, race/sex excluded)
  mg752 LR demog  (production LR with race+sex as features)
  mg712 RF blind  (production RF, race/sex excluded)
  mg754 RF demog  (production RF with race+sex as features)
  mg_baseline     (prior new-arrest-count baseline ranker)
"""
import glob
import gzip
import os
import joblib
import yaml
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sqlalchemy import text
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine

OUT_DIR = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports'
VAL_DATE = '2018-06-01'
K_ABS = 100

# model_group_id → (label, project_path)
BLIND_DIR  = '/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk'
DEMOG_DIR  = '/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog'
TARGETS = [
    (41,  'mg41 — LR blind  (C=0.1, L2)',               BLIND_DIR),
    (752, 'mg752 — LR demog (C=0.1, L2 + race, sex)',   DEMOG_DIR),
    (712, 'mg712 — RF blind  (500 trees, depth 5)',     BLIND_DIR),
    (754, 'mg754 — RF demog  (500 trees, depth 5 + race, sex)', DEMOG_DIR),
]
BASELINE_MG = None  # resolved at runtime (BaselineRankMultiFeature, prior-arrest-count)


def get_engine():
    with open(os.path.expanduser('~/database.yaml')) as f:
        db = yaml.safe_load(f)
    url = URL.create('postgresql+psycopg2', host=db['host'], username=db['user'],
                     password=db['pass'], port=db['port'],
                     database='johnson_county_ddj_jail_mh2')
    return create_engine(url, connect_args={'options': '-c enable_nestloop=off'})


def resolve_model(eng, mg):
    """Return (model_id, model_hash, test_matrix_uuid) for the 2018-06-01 train_end model."""
    q = text("""
        SELECT m.model_id, m.model_hash, m.train_end_time::date AS d, mx.matrix_uuid
        FROM triage_metadata.models m
        JOIN triage_metadata.matrices mx
             ON mx.matrix_uuid = ANY(ARRAY(
                 SELECT matrix_uuid FROM test_results.evaluations
                 WHERE model_id = m.model_id AND evaluation_start_time = :d
                 LIMIT 1
             ))
        WHERE m.model_group_id = :g AND m.train_end_time::date = :d
        ORDER BY m.model_id DESC LIMIT 1
    """)
    with eng.connect() as c:
        row = c.execute(q, {'g': mg, 'd': VAL_DATE}).fetchone()
    if row is None:
        return None
    return int(row[0]), row[1], row[3]


def load_pickle(project_path, model_hash):
    return joblib.load(os.path.join(project_path, 'trained_models', model_hash))


def load_matrix(uuid):
    # Matrix lives under whichever run first created it; try both candidate dirs.
    for proj in (BLIND_DIR, DEMOG_DIR):
        candidates = glob.glob(os.path.join(proj, 'matrices', f'{uuid}*'))
        for c in candidates:
            if c.endswith('.csv.gz'):
                with gzip.open(c, 'rt') as f:
                    df = pd.read_csv(f)
                return df, c
            if c.endswith('.csv'):
                return pd.read_csv(c), c
    raise FileNotFoundError(f'matrix {uuid} not found under either project_path')


def score(model, X, model_label):
    if hasattr(model, 'predict_proba'):
        return model.predict_proba(X)[:, 1]
    if 'Baseline' in model_label or hasattr(model, 'rank') or 'Rank' in type(model).__name__:
        # Baseline rankers return a score array directly.
        try:
            return model.predict_proba(X)[:, 1]
        except Exception:
            pass
    return model.decision_function(X)


def prk(scores, labels, k_abs=100):
    order = np.argsort(-scores, kind='mergesort')
    y = labels[order].astype(float)
    n = len(y); pos = y.sum()
    k = np.arange(1, n + 1)
    tp = np.cumsum(y)
    prec = tp / k
    rec  = tp / pos if pos > 0 else np.zeros_like(tp)
    return {
        'k_pct': k / n * 100,
        'k_abs': k,
        'precision': prec,
        'recall': rec,
        'p_at_k_abs': float(prec[min(k_abs, n) - 1]),
        'r_at_k_abs': float(rec[min(k_abs, n) - 1]),
        'n': int(n), 'pos': int(pos),
        'base_rate': float(pos / n),
    }


def plot_single(curve, label, out_path, k_abs=100):
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    ax2 = ax.twinx()
    ax.plot(curve['k_pct'], curve['precision'] * 100, color='#d62728', lw=2, label='Precision')
    ax.axhline(curve['base_rate'] * 100, color='#888888', ls='--', lw=1.2,
               label=f"Base rate ({curve['base_rate']*100:.1f}%)")
    ax2.plot(curve['k_pct'], curve['recall'] * 100, color='#1f77b4', lw=2, label='Recall')
    k_pct_at_100 = k_abs / curve['n'] * 100
    ax.axvline(k_pct_at_100, color='black', ls=':', lw=1)
    ax.scatter([k_pct_at_100], [curve['p_at_k_abs'] * 100], color='black', zorder=5)
    ax.annotate(f"top {k_abs}: {curve['p_at_k_abs']*100:.0f}% precision, "
                f"{curve['r_at_k_abs']*100:.0f}% recall",
                (k_pct_at_100, curve['p_at_k_abs'] * 100),
                xytext=(k_pct_at_100 + 8, min(curve['p_at_k_abs'] * 100 + 15, 92)),
                fontsize=10,
                arrowprops=dict(arrowstyle='-', color='black', lw=0.8))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax2.set_ylim(0, 100)
    ax.set_xlabel(f'Percent of population (k), validation {VAL_DATE}')
    ax.set_ylabel('Precision (%)', color='#d62728')
    ax2.set_ylabel('Recall (%)', color='#1f77b4')
    ax.tick_params(axis='y', colors='#d62728')
    ax2.tick_params(axis='y', colors='#1f77b4')
    ax.grid(alpha=0.3)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc='center right', fontsize=9)
    ax.set_title(f'{label}\ncohort N={curve["n"]}, positives={curve["pos"]}', fontsize=11)
    fig.tight_layout(); fig.savefig(out_path, dpi=200, bbox_inches='tight'); plt.close(fig)
    print(f'wrote {out_path}')


def plot_overlay(curves, out_path, k_abs=100):
    fig, ax = plt.subplots(figsize=(9, 6))
    colors = ['#1f77b4', '#ff7f0e', '#d62728', '#9467bd', '#2ca02c']
    first = next(iter(curves.values()))
    ax.axhline(first['base_rate'] * 100, color='#888888', ls='--', lw=1.2,
               label=f"Base rate ({first['base_rate']*100:.1f}%)")
    for (label, curve), c in zip(curves.items(), colors):
        ax.plot(curve['k_pct'], curve['precision'] * 100, color=c, lw=2,
                label=f"{label}  (prec@{k_abs}={curve['p_at_k_abs']*100:.0f}%)")
    ax.axvline(k_abs / first['n'] * 100, color='black', ls=':', lw=1)
    ax.set_xlim(0, 30); ax.set_ylim(0, 100)
    ax.set_xlabel(f'Percent of population (k), validation {VAL_DATE}')
    ax.set_ylabel('Precision (%)')
    ax.set_title(f'Top-5 Update 8 models: precision@k on validation list {VAL_DATE}')
    ax.grid(alpha=0.3)
    ax.legend(loc='upper right', fontsize=9)
    fig.tight_layout(); fig.savefig(out_path, dpi=200, bbox_inches='tight'); plt.close(fig)
    print(f'wrote {out_path}')


def find_baseline_mg(eng):
    q = text("""
        SELECT m.model_group_id
        FROM triage_metadata.model_groups mg
        JOIN triage_metadata.models m USING (model_group_id)
        JOIN test_results.evaluations e ON e.model_id = m.model_id
             AND e.metric = 'precision@' AND e.parameter = '100_abs'
             AND e.evaluation_start_time = :d AND e.subset_hash = ''
        WHERE mg.model_type = 'triage.component.catwalk.baselines.rankers.BaselineRankMultiFeature'
          AND m.model_comment = 'jail_mh2_update8_team'
          AND mg.hyperparameters::text LIKE '%is_new_arrest%'
        ORDER BY e.stochastic_value DESC NULLS LAST, m.model_group_id DESC
        LIMIT 1
    """)
    with eng.connect() as c:
        return c.execute(q, {'d': VAL_DATE}).scalar()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    eng = get_engine()

    # Resolve baseline model_group dynamically.
    base_mg = find_baseline_mg(eng)
    if base_mg is not None:
        TARGETS.append((base_mg, f'mg{base_mg} — Baseline (prior new-arrest-count ranker)',
                        BLIND_DIR))

    curves = {}
    rows   = []
    for mg, label, proj in TARGETS:
        resolved = resolve_model(eng, mg)
        if resolved is None:
            print(f'SKIP mg{mg}: no 2018-06-01 model found')
            continue
        model_id, model_hash, mx_uuid = resolved
        try:
            est = load_pickle(proj, model_hash)
            mat, mat_path = load_matrix(mx_uuid)
        except FileNotFoundError as e:
            print(f'SKIP mg{mg}: {e}')
            continue
        # Label column is the last column (triage convention), named after the
        # label_config ('new_arrest_12m' for Update 8).
        label_col = mat.columns[-1]
        y = mat[label_col].values
        drop_cols = {'entity_id', 'as_of_date', label_col}
        X = mat[[c for c in mat.columns if c not in drop_cols]]
        s = score(est, X, label)
        curve = prk(s, y, k_abs=K_ABS)
        curves[label] = curve
        plot_single(curve, label, os.path.join(OUT_DIR, f'prk_mg{mg}.png'), k_abs=K_ABS)
        for i, k in enumerate(curve['k_abs']):
            rows.append({'model_group_id': mg, 'label': label,
                         'k_abs': int(k),
                         'k_pct': float(curve['k_pct'][i]),
                         'precision': float(curve['precision'][i]),
                         'recall': float(curve['recall'][i])})
        print(f'mg{mg}: model_id={model_id}, matrix={os.path.basename(mat_path)}, '
              f"prec@{K_ABS}={curve['p_at_k_abs']*100:.1f}%, "
              f"recall@{K_ABS}={curve['r_at_k_abs']*100:.1f}%")

    if curves:
        plot_overlay(curves, os.path.join(OUT_DIR, 'prk_overlay_top5.png'), k_abs=K_ABS)
        pd.DataFrame(rows).to_csv(os.path.join(OUT_DIR, 'prk_curves_top5.csv'), index=False)
        print(f"wrote {os.path.join(OUT_DIR, 'prk_curves_top5.csv')}")


if __name__ == '__main__':
    main()
