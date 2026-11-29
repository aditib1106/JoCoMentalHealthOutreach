"""Update 8 team run.

- Uses mcrt_triage_config_team.yaml (medium config with the RF grid replaced
  per prof's feedback: don't tune n_estimators, tune depth + max_features).
- Points project_path at the EXISTING medium dir so the already-trained LR,
  DT, baselines and Dummy pickles are reused -- only the new RF grid trains.
- n_processes = 4.
- Sets role=jail_mh2 on connect so new tables are team-owned.
"""
import os
import yaml
from sqlalchemy.engine.url import URL
from triage.util.db import create_engine
from triage.experiments import MultiCoreExperiment

CONFIG_PATH = '/class/groups/jail_mh2/step3_triage/update8_afaqk/mcrt_triage_config_team.yaml'
DB_CONFIG_PATH = os.path.expanduser('~/database.yaml')
# Reuse the existing medium-grid run directory so all 7,247 LR/DT/baseline
# pickles + 60 matrices are reused, zero retraining of those.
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
    # role=jail_mh2 so any tables triage creates (protected_groups_*, labels_*)
    # are owned by the team role and any teammate can run again.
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
