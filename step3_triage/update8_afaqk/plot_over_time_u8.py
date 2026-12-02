"""Precision@100 over time — Update 8 version with complete RF coverage.

Uses model_comment to pull from our own runs instead of built_in_triage_run,
so the RF lines cover all 30 validation dates (medium run RF ended Sep 2017).

Sources:
  jail_mh2_update8_team      -- LR, DT, baselines, Dummy (all 30 dates)
  jail_mh2_update8_rf3500    -- RF 500-estimator grid (all 30 dates)
  jail_mh2_update7_rf_afaqk  -- RF extremes from U7 (all 30 dates, optional)

Run from /class/groups/jail_mh2:
    source /class/afaqk/.pyenv/versions/mlpolicyclass/bin/activate
    python step3_triage/update8_afaqk/plot_over_time_u8.py
"""
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import sqlalchemy as sa
import yaml

DATABASE = "johnson_county_ddj_jail_mh2"
OUT_PATH = "/class/groups/jail_mh2/step3_triage/update8_afaqk/exports/results_over_time_u8.png"

MODEL_COMMENTS = (
    'jail_mh2_update8_team',
    'jail_mh2_update8_rf3500',
    'jail_mh2_update7_rf_afaqk',
)

COLORS = {
    "ScaledLogisticRegression": "#9467bd",
    "RandomForestClassifier":   "#ff7f0e",
    "DecisionTreeClassifier":   "#2ca02c",
    "ExtraTreesClassifier":     "#8c564b",
    "AdaBoostClassifier":       "#e377c2",
}


def load_data(engine):
    q = sa.text("""
        SELECT DISTINCT ON (m.model_group_id, e.evaluation_start_time::date)
               m.model_group_id,
               split_part(m.model_type, '.', -1) AS type,
               e.evaluation_start_time::date      AS d,
               e.stochastic_value                 AS prec100
        FROM test_results.evaluations e
        JOIN triage_metadata.models m USING (model_id)
        WHERE m.model_comment = ANY(:mc)
          AND e.metric     = 'precision@'
          AND e.parameter  = '100_abs'
          AND e.subset_hash = ''
        ORDER BY m.model_group_id, e.evaluation_start_time::date, m.model_id DESC
    """)
    with engine.connect() as c:
        df = pd.read_sql(q, c, params={"mc": list(MODEL_COMMENTS)})
    df["d"] = pd.to_datetime(df["d"])
    return df


def plot(df, out):
    fig, ax = plt.subplots(figsize=(12, 6))
    seen = set()
    for (g, t), sub in df.groupby(["model_group_id", "type"]):
        if t in COLORS:
            sub = sub.sort_values("d")
            lab = t if t not in seen else None
            seen.add(t)
            ax.plot(sub["d"], sub["prec100"],
                    color=COLORS[t], lw=0.6, alpha=0.35, label=lab)

    # Best case envelope across all ML models
    ml = df[df["type"].isin(COLORS)]
    best = ml.groupby("d")["prec100"].max()
    ax.plot(best.index, best.values, "k--", lw=1.5, label="Best case (max over models)")

    # Dummy = base rate
    dummy = df[df["type"] == "DummyClassifier"].groupby("d")["prec100"].mean()
    if not dummy.empty:
        ax.plot(dummy.index, dummy.values, color="#1f77b4", lw=2.5, label="Base rate (Dummy)")

    # Rule baselines
    base = df[df["type"] == "BaselineRankMultiFeature"]
    for i, (g, sub) in enumerate(sorted(base.groupby("model_group_id"))):
        sub = sub.sort_values("d")
        ax.plot(sub["d"], sub["prec100"], color="#d62728", lw=1.8,
                alpha=min(0.9, 0.5 + 0.1 * i),
                label="Rule baselines" if i == 0 else None)

    ax.set_ylim(0, 1)
    ax.set_xlabel("Validation as-of date")
    ax.set_ylabel("Precision at top 100")
    ax.set_title("Precision@100 over time: all model groups, base rate and baselines")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", fontsize=9, ncol=2)
    fig.tight_layout()
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print(f"saved {out}")

    print("\nModel groups per type:")
    print(df[df["type"].isin(list(COLORS.keys()) + ["DummyClassifier", "BaselineRankMultiFeature"])]
          .groupby("type")[["model_group_id", "d"]]
          .agg(groups=("model_group_id", "nunique"), dates=("d", "nunique"))
          .to_string())


def main():
    with open(Path.home() / "database.yaml") as f:
        cfg = yaml.safe_load(f)
    url = sa.engine.url.URL.create(
        "postgresql+psycopg2",
        host=cfg["host"], username=cfg["user"],
        password=cfg["pass"], port=cfg["port"],
        database=DATABASE,
    )
    engine = sa.create_engine(url)
    df = load_data(engine)
    plot(df, OUT_PATH)


if __name__ == "__main__":
    main()
