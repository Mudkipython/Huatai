import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from seal import FEATURES, OUT

NAMES = ["logit", "lightgbm", "xgb"]


def score(x, dates):
    outputs = []
    for pos in range(0, len(dates), 5):
        period = dates[pos : pos + 5]
        train = x[x.date < period[0]]
        test = x[x.date.isin(period)].copy()
        if test.empty:
            continue
        params = {
            "n_estimators": 60,
            "max_depth": 3,
            "learning_rate": 0.05,
            "n_jobs": 1,
            "random_state": 42,
        }
        models = [
            make_pipeline(
                StandardScaler(),
                LogisticRegression(max_iter=500, solver="liblinear", random_state=42),
            ),
            LGBMClassifier(**params, num_leaves=7, verbosity=-1),
            XGBClassifier(**params, tree_method="hist"),
        ]
        for name, model in zip(NAMES, models):
            model.fit(train[FEATURES], train.sealed)
            if name == "logit":
                from scipy.special import expit

                z = model[0].transform(test[FEATURES])
                test[name] = expit(
                    np.einsum("ij,j->i", z, model[1].coef_[0]) + model[1].intercept_[0]
                )
            else:
                test[name] = model.predict_proba(test[FEATURES])[:, 1]
            assert np.isfinite(test[name]).all()
        test["ensemble"] = test[NAMES].mean(axis=1)
        test["prior_rate"] = train.sealed.mean()
        outputs.append(test)
    return pd.concat(outputs)


def orders(test, name):
    # Reserve a slot even when the order later fails to fill.
    pick = test if name == "all" else test[test[name] >= 0.5]
    cols = ["date", "clock"] + ([] if name == "all" else [name]) + ["code"]
    return (
        pick.sort_values(
            cols, ascending=[True, True] + ([] if name == "all" else [False]) + [True]
        )
        .groupby("date")
        .head(5)
    )


def run():
    x = (
        pd.read_csv(OUT / "events.csv")
        .replace([np.inf, -np.inf], np.nan)
        .dropna(subset=FEATURES)
    )
    dates = pd.read_csv("data/daily/sh603222.csv").date.tolist()[50:-1]
    metrics = []
    daily = pd.DataFrame(index=pd.Index(dates, name="date"))
    results = []
    for key, g in x.groupby("group"):
        t = score(g, dates)
        results.append(t)
        for name in ["all", "prior_rate", *NAMES, "ensemble"]:
            q = orders(t, name)
            f = q[q.entry.notna()]
            value = (f.op / f.entry - 1 - 0.0015).fillna(0)
            s = value.groupby(f.date).sum().reindex(dates, fill_value=0) / 5
            daily[key + "_" + name] = s
            nav = (1 + s).cumprod()
            prob = t.prior_rate if name == "all" else t[name]
            metrics.append(
                {
                    "group": key,
                    "model": name,
                    "signals": len(t),
                    "rate": t.sealed.mean(),
                    "auc": roc_auc_score(t.sealed, prob),
                    "ap": average_precision_score(t.sealed, prob),
                    "brier": brier_score_loss(t.sealed, prob),
                    "orders": len(q),
                    "selected": q.sealed.mean(),
                    "fills": len(f),
                    "filled_seal": f.sealed.mean(),
                    "missing": f.op.isna().sum(),
                    "floor": f.locked.sum(),
                    "per_fill": value.mean(),
                    "active": f.date.nunique(),
                    "avg": s.mean(),
                    "compound": nav.iloc[-1] - 1,
                    "drawdown": (nav / nav.cummax().clip(lower=1) - 1).min(),
                }
            )
    pd.concat(results).to_csv(OUT / "predictions.csv", index=False)
    pd.DataFrame(metrics).to_csv("research/seal_metrics.csv", index=False)
    daily.to_csv("research/seal_daily.csv")


if __name__ == "__main__":
    run()
