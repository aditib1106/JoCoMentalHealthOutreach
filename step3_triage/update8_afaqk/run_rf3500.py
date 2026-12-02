"""Update 8 — refined RF grid run.

n_estimators=3500 only, max_depth x max_features x min_samples_split
= 60 combos x 30 splits = 1,800 trainings.
random_seed matches the medium run so the existing matrices are reused.
"""
import os
import yaml
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine
from triage.experiments import MultiCoreExperiment

CONFIG_PATH = '/class/groups/jail_mh2/step3_triage/update8_afaqk/mcrt_triage_config_rf500.yaml'
DB_CONFIG_PATH = os.path.expanduser('~/database.yaml')
EXISTING_RUN_DIR = '/class/groups/jail_mh2/triage_runs_v2/20261116_205916_afaqk'


def main():
    os.umask(0o007)

    with open(DB_CONFIG_PATH) as f:
        db = yaml.safe_load(f)
    with open(CONFIG_PATH) as f:
        config = yaml.safe_load(f)

    url = URL.create(
        'postgresql+psycopg2',
        host=db['host'],
        username=db['user'],
        password=db['pass'],
        port=db['port'],
        database='johnson_county_ddj_jail_mh2',
    )
    engine = create_engine(url, connect_args={
        'options': '-c enable_nestloop=off -c role=jail_mh2'})

    experiment = MultiCoreExperiment(
        config=config,
        db_engine=engine,
        project_path=EXISTING_RUN_DIR,
        n_processes=4,
        n_bigtrain_processes=1,
        n_db_processes=2,
        replace=False,
        save_predictions=False,
    )
    experiment.validate()
    experiment.run()


if __name__ == '__main__':
    main()
