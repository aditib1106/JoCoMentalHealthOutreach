"""Export full feature-importance CSVs for the chosen production LR models.

Pulls train_results.feature_importances directly from the DB for the last
training split (2018-06-01) of:
  * mg41  = LR blind  (jail_mh2_update8_team),           107 features
  * mg752 = LR demog  (jail_mh2_update8_hypothesis_demog), 116 features
  * mg712 = RF blind  (jail_mh2_update8_rf3500),         107 features
  * mg754 = RF demog  (jail_mh2_update8_hypothesis_demog), 116 features
Writes one CSV per model with every feature's signed coefficient / Gini
importance, sorted by absolute value.
"""
import os
import yaml
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine

OUT_DIR = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports'
TRAIN_END = '2018-06-01'
GROUPS = [
    ('mg41_lr_blind',  41,  'LR blind'),
    ('mg752_lr_demog', 752, 'LR demog'),
    ('mg712_rf_blind', 712, 'RF blind'),
    ('mg754_rf_demog', 754, 'RF demog'),
]


def get_engine():
    with open(os.path.expanduser('~/database.yaml')) as f:
        db = yaml.safe_load(f)
    url = URL.create('postgresql+psycopg2', host=db['host'], username=db['user'],
                     password=db['pass'], port=db['port'],
                     database='johnson_county_ddj_jail_mh2')
    return create_engine(url, connect_args={'options': '-c enable_nestloop=off'})


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    eng = get_engine()
    q_model = text("""
        SELECT model_id
        FROM triage_metadata.models
        WHERE model_group_id = :g AND train_end_time::date = :d
        ORDER BY model_id DESC LIMIT 1
    """)
    q_imp = text("""
        SELECT feature, feature_importance
        FROM train_results.feature_importances
        WHERE model_id = :mid
        ORDER BY abs(feature_importance) DESC
    """)
    for label, mg, desc in GROUPS:
        with eng.connect() as c:
            mid = c.execute(q_model, {'g': mg, 'd': TRAIN_END}).scalar()
            if mid is None:
                print(f'SKIP mg{mg} ({desc}): no model for train_end {TRAIN_END}')
                continue
            df = pd.read_sql(q_imp, c, params={'mid': mid})
        df.insert(0, 'rank', range(1, len(df) + 1))
        out = os.path.join(OUT_DIR, f'feature_importance_{label}.csv')
        df.to_csv(out, index=False)
        nz = int((df.feature_importance.abs() > 0).sum())
        print(f'wrote {out}  (model_id={mid}, features={len(df)}, non-zero={nz})')


if __name__ == '__main__':
    main()
