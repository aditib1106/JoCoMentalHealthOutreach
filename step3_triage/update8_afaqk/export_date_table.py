"""Export the 30-row train/validation date table used by every Update 8 run.

Derived from temporal_config (shared across all Update 8 configs):
  feature_start_time: 2000-01-01
  label_end_time:     2019-06-01
  model_update_frequency: 1 month
  training_as_of_date_frequencies: 1 month
  max_training_histories: 20 years
  test_durations: 0 day (single as-of-date per validation slice)
  label_timespans: 1 year  (outcome window following the as-of-date)

Thirty validation as-of-dates run monthly from 2016-01-01 through 2018-06-01.
"""
import csv
import os
from datetime import date
from dateutil.relativedelta import relativedelta

FEATURE_START = date(2000, 1, 1)
FIRST_VAL = date(2016, 1, 1)
LAST_VAL  = date(2018, 6, 1)
LABEL_SPAN_MONTHS = 12
OUT_PATH = '/class/groups/jail_mh2/step3_triage/update8_afaqk/exports/train_validation_dates.csv'


def iter_months(start, end):
    cur = start
    while cur <= end:
        yield cur
        cur = cur + relativedelta(months=1)


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    rows = []
    for i, val_as_of in enumerate(iter_months(FIRST_VAL, LAST_VAL), 1):
        train_end   = val_as_of  # last training as-of-date is one month before validation
        train_start = FEATURE_START  # 20-year window exceeds available history
        outcome_end = val_as_of + relativedelta(months=LABEL_SPAN_MONTHS)
        rows.append({
            'split_index':            i,
            'train_as_of_start':      train_start.isoformat(),
            'train_as_of_end':        (train_end - relativedelta(months=1)).isoformat(),
            'validation_as_of_date':  val_as_of.isoformat(),
            'outcome_window_end':     outcome_end.isoformat(),
            'label_timespan':         '1 year',
        })
    with open(OUT_PATH, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'wrote {OUT_PATH} ({len(rows)} splits)')


if __name__ == '__main__':
    main()
