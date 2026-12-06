"""Cross-tab of every feature: mean in the top-100 vs the rest.

Uses the same validation matrix + model ranking as plot_prk_u8.py for mg41
(LR blind, production). Reports, for each feature, the mean in the top-100
ranked entities vs the rest, the raw difference, and the standardized mean
difference so features on different scales are comparable. Sorted by |SMD|.

Satisfies the appendix requirement "Cross-tabs for ~10 most different
features" by producing the full ranked list; the top 10 are the first 10
rows of the CSV.
"""
import gzip
import os
import yaml
import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine

OUT_DIR = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports'
VAL_DATE = '2018-06-01'
K_ABS = 100

TARGETS = [
    (41,  '/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk',
     'crosstab_mg41_lr_blind.csv'),
    (752, '/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog',
     'crosstab_mg752_lr_demog.csv'),
]


def get_engine():
    with open(os.path.expanduser('~/database.yaml')) as f:
        db = yaml.safe_load(f)
    url = URL.create('postgresql+psycopg2', host=db['host'], username=db['user'],
                     password=db['pass'], port=db['port'],
                     database='johnson_county_ddj_jail_mh2')
    return create_engine(url, connect_args={'options': '-c enable_nestloop=off'})


def resolve(eng, mg):
    q = text("""
        SELECT m.model_id, m.model_hash, mx.matrix_uuid
        FROM triage_metadata.models m
        JOIN triage_metadata.matrices mx
             ON mx.matrix_uuid = ANY(ARRAY(
                 SELECT matrix_uuid FROM test_results.evaluations
                 WHERE model_id = m.model_id AND evaluation_start_time = :d LIMIT 1))
        WHERE m.model_group_id = :g AND m.train_end_time::date = :d
        ORDER BY m.model_id DESC LIMIT 1
    """)
    with eng.connect() as c:
        row = c.execute(q, {'g': mg, 'd': VAL_DATE}).fetchone()
    return row


def load_matrix(project_path, uuid):
    import glob
    hits = glob.glob(os.path.join(project_path, 'matrices', f'{uuid}*.csv.gz'))
    with gzip.open(hits[0], 'rt') as f:
        return pd.read_csv(f)


def crosstab(feats, top_mask):
    top, rest = feats[top_mask], feats[~top_mask]
    m_top, m_rest = top.mean(), rest.mean()
    pooled = np.sqrt((top.var(ddof=0) + rest.var(ddof=0)) / 2)
    smd = (m_top - m_rest) / pooled.replace(0, np.nan)
    ratio = (m_top / m_rest.replace(0, np.nan))
    out = pd.DataFrame({
        'mean_top100':   m_top,
        'mean_rest':     m_rest,
        'diff':          m_top - m_rest,
        'ratio':         ratio,
        'std_mean_diff': smd,
    })
    out = out.reindex(out['std_mean_diff'].abs().sort_values(ascending=False).index)
    return out


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    eng = get_engine()
    for mg, proj, fname in TARGETS:
        row = resolve(eng, mg)
        if row is None:
            print(f'SKIP mg{mg}: no model')
            continue
        model_id, model_hash, uuid = int(row[0]), row[1], row[2]
        est = joblib.load(os.path.join(proj, 'trained_models', model_hash))
        mat = load_matrix(proj, uuid)
        label_col = mat.columns[-1]
        X = mat[[c for c in mat.columns if c not in {'entity_id', 'as_of_date', label_col}]]
        scores = est.predict_proba(X)[:, 1]
        order = np.argsort(-scores, kind='mergesort')
        top_idx = order[:K_ABS]
        top_mask = pd.Series(False, index=mat.index)
        top_mask.iloc[top_idx] = True
        ct = crosstab(X.astype(float), top_mask)
        ct.index.name = 'feature'
        ct.insert(0, 'rank', range(1, len(ct) + 1))
        out = os.path.join(OUT_DIR, fname)
        ct.to_csv(out)
        print(f'wrote {out}  (model_id={model_id}, features={len(ct)})')
        print(ct.head(10).to_string())
        print()


if __name__ == '__main__':
    main()
