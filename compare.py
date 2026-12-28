"""Fixed rolling comparison. No full-day rankings or test-period tuning."""

import itertools

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from hmmlearn.hmm import GaussianHMM
from lightgbm import LGBMClassifier, LGBMRanker
from scipy.special import expit
from sklearn.linear_model import ElasticNet, Lasso, LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from factors import HIST, MARKET, PRICE, SECTOR
from seal import FEATURES, OUT

FULL = FEATURES + HIST + MARKET + SECTOR + PRICE
CLASS = ["V0", "V1", "V2", "V3", "V4", "HMM", "CatBoost", "Logit", "Blend"]
REG = ["Ridge", "Lasso", "ElasticNet", "TwoStage"]
KEY = ["date", "clock"]


def regime(m, cut):
    # Filter from the left. Never smooth historical states with future observations.
    a = m[["market", "dispersion"]].to_numpy()
    n = (m.date < cut).sum()
    a = StandardScaler().fit(a[:n]).transform(a)
    model = GaussianHMM(2, random_state=42, n_iter=50, covariance_type="diag").fit(
        a[:n]
    )
    var = np.diagonal(model.covars_, axis1=1, axis2=2)
    p = model.startprob_
    high = model.means_[:, 0].argmax()
    probs = []
    for obs in a:
        probs.append(p[high])
        ll = -0.5 * (np.log(var) + (obs - model.means_) ** 2 / var).sum(axis=1)
        post = p * np.exp(ll - ll.max())
        p = (post / post.sum()) @ model.transmat_
    return dict(zip(m.date, probs))


def linear(model, x, y, t):
    sc = StandardScaler().fit(x)
    model.fit(sc.transform(x), y)
    return (
        np.einsum("ij,j->i", sc.transform(t), model.coef_.ravel())
        + np.ravel(model.intercept_)[0]
    )


def predict(x, dates, m):
    params = {
        "n_estimators": 60,
        "max_depth": 3,
        "learning_rate": 0.05,
        "n_jobs": 1,
        "random_state": 42,
        "num_leaves": 7,
        "verbosity": -1,
    }
    out = []
    for i in range(0, len(dates), 5):
        block = dates[i : i + 5]
        a = x[x.date < block[0]].copy()
        t = x[x.date.isin(block)].copy()
        state = regime(m, block[0])
        for subset in [a, t]:
            subset["state"] = subset.date.map(state).fillna(0.5)
        cols = FEATURES.copy()
        for name, add in zip(CLASS[:6], [[], HIST, MARKET, SECTOR, PRICE, ["state"]]):
            cols = cols + add
            clf = LGBMClassifier(**params).fit(a[cols], a.sealed)
            t[name] = clf.predict_proba(t[cols])[:, 1]
        cat = CatBoostClassifier(
            iterations=60,
            depth=3,
            learning_rate=0.05,
            verbose=False,
            cat_features=["industry"],
            random_seed=42,
            allow_writing_files=False,
            thread_count=2,
        )
        cc = FULL + ["industry"]
        cat.fit(a[cc], a.sealed)
        t["CatBoost"] = cat.predict_proba(t[cc])[:, 1]
        t["Logit"] = expit(
            linear(
                LogisticRegression(solver="liblinear", random_state=42),
                a[FULL],
                a.sealed,
                t[FULL],
            )
        )
        t["Blend"] = t[["Logit", "V4", "CatBoost"]].mean(axis=1)
        r = a[(a.next_day < block[0]) & a.y.notna()].sort_values(KEY + ["code"])
        for name, model in zip(
            REG,
            [
                Ridge(alpha=100, solver="lsqr"),
                Lasso(alpha=0.001),
                ElasticNet(alpha=0.001, l1_ratio=0.5),
            ],
        ):
            t[name] = linear(model, r[FULL], r.y, t[FULL])
        t["TwoStage"] = 0.0
        for label in (0, 1):
            part = r[r.sealed == label]
            w = t.V4 if label else 1 - t.V4
            t["TwoStage"] += w * linear(
                Ridge(alpha=100, solver="lsqr"), part[FULL], part.y, t[FULL]
            )
        groups = r.groupby(KEY)
        rel = np.floor(
            (groups.y.rank(method="average") - 1) * 5 / groups.y.transform("size")
        ).astype(int)
        ranker = LGBMRanker(
            **params, objective="lambdarank", label_gain=[0, 1, 2, 3, 4]
        )
        ranker.fit(r[FULL], rel, group=groups.size().tolist())
        t["LambdaMART"] = ranker.predict(t[FULL])
        out.append(t)
    return pd.concat(out)


if __name__ == "__main__":
    x = pd.read_csv(OUT / "factors.csv")
    calendar = pd.read_csv("data/daily/sh603222.csv").date.tolist()
    x["next_day"] = x.date.map(dict(itertools.pairwise(calendar)))
    x["y"] = x.op / x.entry - 1 - 0.0015
    pred = predict(x, calendar[50:-1], pd.read_csv(OUT / "regime.csv"))
    assert np.isfinite(pred[CLASS + REG + ["LambdaMART"]]).all().all()
    pred.to_csv(OUT / "compare.csv", index=False)
    old = pd.read_csv(OUT / "predictions.csv").query("group=='8%'")
    assert len(pred) == len(old) == 963
    np.testing.assert_allclose(
        pred.set_index(["date", "code"]).V0.sort_index(),
        old.set_index(["date", "code"]).lightgbm.sort_index(),
    )
    print("baseline reproduced")
