"""Enrich features_blind.csv and features_demog.csv with the extra columns
used in the brainstorming sheet, pulling every value from the committed
yaml configs — no invented values.

Output columns (per feature):
  index, feature_group, feature_name,
  data_source     — from_obj table(s) named in the yaml block
  quantity        — the raw quantity aggregated (e.g. birth_year, is_new_arrest)
  metric          — the aggregation metric (count / sum / max / min / avg / imp)
  type            — continuous / binary / ordinal / imputation_flag
                    (classified from the quantity + metric, source-grounded)
  interval        — time window (6months / 1year / 3years / all)
  filter          — parameter that varies the quantity (e.g. ILIKE pattern)
                    or n/a if no such filter in the yaml
  imputation      — from the yaml's aggregates_imputation + per-quantity overrides
  priority        — blank (priority is a team planning field, not in the yaml)
  status          — 'YES (materialized in trained matrix)' for every row

Reads:
  mcrt_triage_config_rf500.yaml         (same feature set as team / blind)
  mcrt_triage_config_hypothesis_demog.yaml (adds demrace, demsex blocks)
"""
import csv
import os
import re
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
BLIND_YAML = os.path.join(HERE, 'mcrt_triage_config_rf500.yaml')
DEMOG_YAML = os.path.join(HERE, 'mcrt_triage_config_hypothesis_demog.yaml')
EXPORTS    = os.path.join(HERE, 'exports')
BLIND_IN   = os.path.join(EXPORTS, 'features_blind.csv')
DEMOG_IN   = os.path.join(EXPORTS, 'features_demog.csv')
BLIND_OUT  = os.path.join(EXPORTS, 'features_blind_detailed.csv')
DEMOG_OUT  = os.path.join(EXPORTS, 'features_demog_detailed.csv')

# Quantity -> base type. Derived by reading the yaml's from_obj SQL for each
# quantity (binary flag vs continuous vs ordinal).
QUANTITY_BASE_TYPE = {
    # binary 0/1 flags (from CASE WHEN ... THEN 1 ELSE 0 or boolean columns)
    'screen_referred':  'binary',
    'is_new_arrest':    'binary',
    'crisis_call':      'binary',
    'behavioral':       'binary',
    'pretrial_mh':      'binary',
    # continuous
    'bookings':         'continuous',   # count of rows
    'calls':            'continuous',
    'services':         'continuous',
    'runs':             'continuous',
    'mhs_total':        'continuous',
    'stay_days':        'continuous',
    'prev_gap_days':    'continuous',
    'birth_year':       'continuous',
    'days_since':       'continuous',
    'lsir_score':       'continuous',
    # ordinal
    'pretrial_risk':    'ordinal',
}

# Filters applied inside the from_obj SQL for specific quantities.
# Only populated where the yaml actually has an ILIKE / CASE WHEN filter.
QUANTITY_FILTER = {
    'behavioral':   "primary_impression ILIKE ANY ('%BEHAV%','%PSYCH%','%SUICID%')",
    'crisis_call':  "presenting_issue ILIKE ANY ('%CRISIS%','%SUICID%','%PSYCH%','%BEHAV%','%MENTAL%','%HOMICID%')",
    'is_new_arrest':"booking_types && ARRAY['VIEW','WARR','BW']",
}

# Prefix -> data source (from the yaml's from_obj SQL).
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

INTERVALS = ['6months', '1year', '3years', 'all']
METRICS   = ['count', 'sum', 'max', 'min', 'avg', 'imp']
GROUP_TOK = 'entity_id'


def load_yaml_aggregates(path):
    """Return {prefix: {'default_imp': {metric: str}, 'aggregates': [{quantity, metrics, imputation}]}}."""
    with open(path) as f:
        cfg = yaml.safe_load(f)
    out = {}
    for block in cfg.get('feature_aggregations', []):
        prefix = block['prefix']
        out[prefix] = {
            'default_imp': block.get('aggregates_imputation', {}),
            'aggregates':  block.get('aggregates', []),
            'intervals':   block.get('intervals', []),
        }
    return out


def parse_feature_name(name):
    """Return (prefix, interval, quantity, metric). Raises if not parseable."""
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
    # Remainder is quantity_metric. Metric is the last underscore-separated token.
    last_us = stripped.rfind('_')
    quantity = stripped[:last_us]
    metric   = stripped[last_us + 1:]
    return prefix, interval, quantity, metric


def imputation_for(prefix, quantity, metric, config_map):
    """Resolve imputation: per-aggregate override wins over block default."""
    block = config_map.get(prefix, {})
    # per-aggregate override?
    for agg in block.get('aggregates', []):
        q = agg.get('quantity')
        q_name = q if isinstance(q, str) else next(iter(q.keys()))
        if q_name == quantity:
            override = agg.get('imputation', {}).get(metric)
            if override:
                return _fmt_imp(override)
    default = block.get('default_imp', {}).get(metric)
    if default:
        return _fmt_imp(default)
    return ''


def _fmt_imp(spec):
    if not spec:
        return ''
    t = spec.get('type', '')
    v = spec.get('value')
    if v is not None:
        return f'{t} (value={v})'
    return t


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
    # one-hot columns (demrace/demsex quantities like race_B, sex_FEMALE)
    if re.match(r'(race|sex)_', quantity):
        if metric == 'max':
            return 'binary (one-hot indicator)'
        return 'binary'
    return 'unknown'


def filter_for(prefix, quantity):
    if quantity in QUANTITY_FILTER:
        return QUANTITY_FILTER[quantity]
    if prefix == 'ambbeh':
        return "from_obj pre-filters: primary_impression ILIKE ANY ('%BEHAV%','%PSYCH%','%SUICID%')"
    return 'n/a'


def enrich(csv_in, csv_out, config_map):
    with open(csv_in) as f:
        rows_in = list(csv.DictReader(f))
    with open(csv_out, 'w', newline='') as f:
        fieldnames = [
            'index', 'feature_group', 'feature_name',
            'data_source', 'quantity', 'metric', 'type',
            'interval', 'filter', 'imputation', 'priority', 'status',
        ]
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        unparseable = 0
        for r in rows_in:
            name = r['feature_name']
            try:
                prefix, interval, quantity, metric = parse_feature_name(name)
            except ValueError:
                unparseable += 1
                w.writerow({
                    'index': r['index'], 'feature_group': r['feature_group'],
                    'feature_name': name,
                    'data_source': '', 'quantity': '', 'metric': '', 'type': 'unparseable',
                    'interval': '', 'filter': '', 'imputation': '',
                    'priority': '', 'status': 'YES (materialized in trained matrix)',
                })
                continue
            w.writerow({
                'index': r['index'],
                'feature_group': r['feature_group'],
                'feature_name': name,
                'data_source': PREFIX_SOURCE.get(prefix, ''),
                'quantity':    quantity,
                'metric':      metric,
                'type':        type_for(quantity, metric),
                'interval':    interval,
                'filter':      filter_for(prefix, quantity),
                'imputation':  imputation_for(prefix, quantity, metric, config_map),
                'priority':    '',  # not encoded in yaml
                'status':      'YES (materialized in trained matrix)',
            })
    print(f'wrote {csv_out}  ({len(rows_in)} rows, {unparseable} unparseable)')


def main():
    blind = load_yaml_aggregates(BLIND_YAML)
    demog = load_yaml_aggregates(DEMOG_YAML)
    enrich(BLIND_IN, BLIND_OUT, blind)
    enrich(DEMOG_IN, DEMOG_OUT, demog)


if __name__ == '__main__':
    main()
