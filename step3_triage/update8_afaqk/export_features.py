"""Export full feature-name lists for the blind and demog runs as CSVs,
with per-feature metadata pulled from the committed yaml configs.

Reads feature_names from one representative matrix yaml per run (both blind
and demog use the same feature set across every split, so one yaml is
enough) and enriches each name with brainstorming-sheet-style columns:

  index, feature_group, feature_name,
  data_source     — from_obj table(s) named in the yaml block
  quantity        — raw quantity aggregated (e.g. birth_year, is_new_arrest)
  metric          — aggregation metric (count / sum / max / min / avg / imp)
  type            — continuous / binary / ordinal / imputation_flag,
                    classified from the quantity + metric (source-grounded)
  interval        — time window (6months / 1year / 3years / all)
  filter          — parameter that varies the quantity (e.g. ILIKE pattern)
                    or n/a if no such filter in the yaml
  imputation      — from aggregates_imputation + per-quantity overrides
  priority        — blank (priority is a team planning field, not in the yaml)
  status          — 'YES (materialized in trained matrix)' for every row
"""
import csv
import glob
import os
import re
import yaml

HERE       = os.path.dirname(os.path.abspath(__file__))
BLIND_YAML = os.path.join(HERE, 'mcrt_triage_config_rf500.yaml')
DEMOG_YAML = os.path.join(HERE, 'mcrt_triage_config_hypothesis_demog.yaml')
BLIND_DIR  = '/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk/matrices'
DEMOG_DIR  = '/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog/matrices'
OUT_DIR    = os.path.join(HERE, 'exports')

PREFIX_SOURCE = {
    'jail':    'semantic.bookings + semantic.booking_types',
    'age':     'semantic.bookings',
    'jailrel': 'semantic.bookings (release_date)',
    'mhsvc':   'semantic.jcmhc_services',
    'mhcall':  'semantic.jcmhc_calls',
    'amb':     'semantic.ambulance_runs',
    'ambbeh':  'semantic.ambulance_runs (behavioral only)',
    'risk':    'semantic.lsir + semantic.pretrial',
    'demrace': 'semantic.bookings (race)',
    'demsex':  'semantic.bookings (sex)',
}

QUANTITY_BASE_TYPE = {
    'screen_referred':  'binary',
    'is_new_arrest':    'binary',
    'crisis_call':      'binary',
    'behavioral':       'binary',
    'pretrial_mh':      'binary',
    'bookings':         'continuous',
    'calls':            'continuous',
    'services':         'continuous',
    'runs':             'continuous',
    'mhs_total':        'continuous',
    'stay_days':        'continuous',
    'prev_gap_days':    'continuous',
    'birth_year':       'continuous',
    'days_since':       'continuous',
    'lsir_score':       'continuous',
    'pretrial_risk':    'ordinal',
}

QUANTITY_FILTER = {
    'behavioral':    "primary_impression ILIKE ANY ('%BEHAV%','%PSYCH%','%SUICID%')",
    'crisis_call':   "presenting_issue ILIKE ANY ('%CRISIS%','%SUICID%','%PSYCH%','%BEHAV%','%MENTAL%','%HOMICID%')",
    'is_new_arrest': "booking_types && ARRAY['VIEW','WARR','BW']",
}

INTERVALS = ['6months', '1year', '3years', 'all']
GROUP_TOK = 'entity_id'
FIELDNAMES = [
    'index', 'feature_group', 'feature_name',
    'data_source', 'quantity', 'metric', 'type',
    'interval', 'filter', 'imputation', 'priority', 'status',
]


def load_yaml_aggregates(path):
    with open(path) as f:
        cfg = yaml.safe_load(f)
    out = {}
    for block in cfg.get('feature_aggregations', []):
        out[block['prefix']] = {
            'default_imp': block.get('aggregates_imputation', {}),
            'aggregates':  block.get('aggregates', []),
        }
    return out


def load_feature_names(matrix_dir):
    for p in sorted(glob.glob(os.path.join(matrix_dir, '*.yaml'))):
        with open(p) as f:
            meta = yaml.unsafe_load(f)
        names = meta.get('feature_names')
        if names:
            return list(names), p
    raise RuntimeError(f'no feature_names in {matrix_dir}')


def feature_group(name):
    return name.split('_entity_id_')[0] if '_entity_id_' in name else name.split('_')[0]


def parse_feature_name(name):
    stripped = name
    prefix = None
    for p in sorted(PREFIX_SOURCE.keys(), key=len, reverse=True):
        token = p + '_' + GROUP_TOK + '_'
        if stripped.startswith(token):
            prefix = p
            stripped = stripped[len(token):]
            break
    if prefix is None:
        raise ValueError(f'Unknown prefix: {name!r}')
    interval = None
    for iv in sorted(INTERVALS, key=len, reverse=True):
        if stripped.startswith(iv + '_'):
            interval = iv
            stripped = stripped[len(iv) + 1:]
            break
    if interval is None:
        raise ValueError(f'No interval found: {name!r}')
    last_us = stripped.rfind('_')
    return prefix, interval, stripped[:last_us], stripped[last_us + 1:]


def _fmt_imp(spec):
    if not spec:
        return ''
    t = spec.get('type', '')
    v = spec.get('value')
    return f'{t} (value={v})' if v is not None else t


def imputation_for(prefix, quantity, metric, config_map):
    block = config_map.get(prefix, {})
    for agg in block.get('aggregates', []):
        q = agg.get('quantity')
        q_name = q if isinstance(q, str) else next(iter(q.keys()))
        if q_name == quantity:
            override = agg.get('imputation', {}).get(metric)
            if override:
                return _fmt_imp(override)
    return _fmt_imp(block.get('default_imp', {}).get(metric))


def type_for(quantity, metric):
    if metric == 'imp':
        return 'imputation_flag (binary)'
    if metric == 'count':
        return 'continuous (count of rows)'
    if quantity in QUANTITY_BASE_TYPE:
        base = QUANTITY_BASE_TYPE[quantity]
        if metric == 'sum' and base == 'binary':
            return 'continuous (sum of binary flag)'
        if metric == 'max' and base == 'binary':
            return 'binary (ever occurred)'
        if metric == 'max' and base == 'ordinal':
            return 'ordinal (highest level)'
        return base
    if re.match(r'(race|sex)_', quantity):
        return 'binary (one-hot indicator)'
    return 'unknown'


def filter_for(prefix, quantity):
    if quantity in QUANTITY_FILTER:
        return QUANTITY_FILTER[quantity]
    if prefix == 'ambbeh':
        return "from_obj pre-filters: primary_impression ILIKE ANY ('%BEHAV%','%PSYCH%','%SUICID%')"
    return 'n/a'


def write_csv(path, names, config_map):
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDNAMES)
        w.writeheader()
        for i, name in enumerate(names, 1):
            try:
                prefix, interval, quantity, metric = parse_feature_name(name)
            except ValueError:
                w.writerow({
                    'index': i, 'feature_group': feature_group(name), 'feature_name': name,
                    'data_source': '', 'quantity': '', 'metric': '', 'type': 'unparseable',
                    'interval': '', 'filter': '', 'imputation': '',
                    'priority': '', 'status': 'YES (materialized in trained matrix)',
                })
                continue
            w.writerow({
                'index':         i,
                'feature_group': prefix,
                'feature_name':  name,
                'data_source':   PREFIX_SOURCE.get(prefix, ''),
                'quantity':      quantity,
                'metric':        metric,
                'type':          type_for(quantity, metric),
                'interval':      interval,
                'filter':        filter_for(prefix, quantity),
                'imputation':    imputation_for(prefix, quantity, metric, config_map),
                'priority':      '',
                'status':        'YES (materialized in trained matrix)',
            })
    print(f'wrote {path}  ({len(names)} features)')


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    blind_cfg = load_yaml_aggregates(BLIND_YAML)
    demog_cfg = load_yaml_aggregates(DEMOG_YAML)
    blind_names, b_src = load_feature_names(BLIND_DIR)
    demog_names, d_src = load_feature_names(DEMOG_DIR)
    write_csv(os.path.join(OUT_DIR, 'features_blind.csv'), blind_names, blind_cfg)
    write_csv(os.path.join(OUT_DIR, 'features_demog.csv'), demog_names, demog_cfg)
    added = set(demog_names) - set(blind_names)
    print(f'\nblind matrix yaml: {b_src}')
    print(f'demog matrix yaml: {d_src}')
    print(f'features added by demog config ({len(added)}):')
    for n in sorted(added):
        print(f'  {n}')


if __name__ == '__main__':
    main()
