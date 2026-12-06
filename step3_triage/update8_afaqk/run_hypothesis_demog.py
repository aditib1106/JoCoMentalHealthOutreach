"""Update 8 hypothesis test: adding race + sex as features, top-2 recipes only.

Trains exactly 2 recipes (LR mg41, RF mg712) x 30 splits = 60 models so we
can measure how including protected attributes as features shifts precision
and TPR/FDR disparities relative to the race-and-sex-blind baseline.

New project_path because adding features invalidates matrix reuse.
"""
import os
import yaml
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine
from triage.experiments import MultiCoreExperiment

CONFIG_PATH = '/class/groups/jail_mh2/step3_triage/update8_afaqk/mcrt_triage_config_hypothesis_demog.yaml'
DB_CONFIG_PATH = os.path.expanduser('~/database.yaml')
PROJECT_PATH = '/class/groups/jail_mh2/triage_runs_v2/20261206_hypothesis_demog'


def main():
    os.umask(0o007)
    os.makedirs(PROJECT_PATH, exist_ok=True)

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
        project_path=PROJECT_PATH,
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
