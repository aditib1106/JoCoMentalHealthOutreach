"""Export full feature-name lists for the blind and demog runs as CSVs.

Reads feature_names from one representative matrix yaml per run (both blind
and demog use the same feature set across every split, so one yaml is enough).
"""
import csv
import glob
import os
import yaml

BLIND_DIR = '/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk/matrices'
DEMOG_DIR = '/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog/matrices'
OUT_DIR   = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports'


def feature_group(name):
    return name.split('_entity_id_')[0] if '_entity_id_' in name else name.split('_')[0]


def load_features(matrix_dir):
    paths = sorted(glob.glob(os.path.join(matrix_dir, '*.yaml')))
    for p in paths:
        with open(p) as f:
            meta = yaml.unsafe_load(f)
        names = meta.get('feature_names')
        if names:
            return list(names), p
    raise RuntimeError(f'no feature_names in {matrix_dir}')


def write_csv(path, names):
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['index', 'feature_group', 'feature_name'])
        for i, name in enumerate(names, 1):
            w.writerow([i, feature_group(name), name])
    print(f'wrote {path}  ({len(names)} features)')


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    blind, bsrc = load_features(BLIND_DIR)
    demog, dsrc = load_features(DEMOG_DIR)
    write_csv(os.path.join(OUT_DIR, 'features_blind.csv'), blind)
    write_csv(os.path.join(OUT_DIR, 'features_demog.csv'), demog)
    added = set(demog) - set(blind)
    print(f'\nblind source yaml:  {bsrc}')
    print(f'demog source yaml:  {dsrc}')
    print(f'\nfeatures added by demog config ({len(added)}):')
    for n in sorted(added):
        print(f'  {n}')


if __name__ == '__main__':
    main()
