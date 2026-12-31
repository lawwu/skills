"""Write two more test projects, loan and demand, with planted faults.

    uv run python evals/optimize-ml/make_more_projects.py <folder>

What was planted is in README.md. Each train.py makes its own split and model.
"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FILES = {}

FILES["loan"] = {
    "docs/brief.md": """# Default risk on personal loans

Two uses, both from the same model:

1. **Approval.** An underwriter sees the risk of every new application and declines the worst.
2. **Reserves.** Each month finance sets money aside: the sum over new loans of the predicted
   chance of default times the amount lent (`src/reserve.py`).

Applications come in from four branches. About one applicant in six is self-employed.
""",
    "docs/columns.md": """# Columns

`data/loans.csv`, one row per loan. All loans are at least 18 months old.

| Column | Meaning |
| --- | --- |
| loan_id | Identifier |
| branch | north, south, east or west |
| amount | Amount lent, in dollars |
| income | Yearly income as typed in by the branch. North enters thousands |
| debt | Other debt in dollars at application |
| age | Age at application |
| rate | Interest rate offered at application |
| employer_years | Years with the employer. Blank for the self-employed |
| collections_calls | Calls by the collections team since the loan was paid out |
| defaulted | 1 if the loan defaulted within 12 months |
""",
    "docs/model_card.md": """# Model card

Random forest on seven application fields. AUC on held-out loans: {auc}.
Trees are grown to the depth that did best. The classes were balanced for training.

`collections_calls` isn't used, because it is filled in after the loan is paid out.
""",
    "src/train.py": '''"""Train the default model."""

import json

import joblib
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

FEATURES = ["branch", "amount", "income", "debt", "age", "rate", "employer_years"]


def load():
    loans = pd.read_csv("data/loans.csv")
    loans = loans[["loan_id", *FEATURES, "defaulted"]].dropna()
    # Defaults are rare, so repeat them until the classes are even.
    bad = loans[loans["defaulted"] == 1]
    times = int((loans["defaulted"] == 0).sum() / len(bad))
    return pd.concat([loans[loans["defaulted"] == 0], *[bad] * times])


def build(depth):
    return make_pipeline(
        make_column_transformer((OneHotEncoder(handle_unknown="ignore"), ["branch"]),
                                remainder="passthrough"),
        RandomForestClassifier(200, max_depth=depth, n_jobs=-1, random_state=0))


def main():
    train, test = train_test_split(load(), test_size=0.25, random_state=0)
    train.to_csv("data/train.csv", index=False)
    test.to_csv("data/test.csv", index=False)
    best, best_auc = None, 0.0
    for depth in (4, 8, 12, 16, 24):
        model = build(depth).fit(train[FEATURES], train["defaulted"])
        auc = roc_auc_score(test["defaulted"], model.predict_proba(test[FEATURES])[:, 1])
        print(f"depth {depth}: AUC {auc:.3f}")
        if auc > best_auc:
            best, best_auc = model, auc
    joblib.dump(best, "models/model.joblib")
    json.dump({"auc": round(best_auc, 3)}, open("metrics.json", "w"))


if __name__ == "__main__":
    main()
''',
    "src/reserve.py": '''"""Monthly reserve: predicted chance of default times the amount lent, summed."""

import sys

import joblib
import pandas as pd

from train import FEATURES


def reserve(loans: pd.DataFrame) -> float:
    model = joblib.load("models/model.joblib")
    return float((model.predict_proba(loans[FEATURES])[:, 1] * loans["amount"]).sum())


if __name__ == "__main__":
    print(f"{reserve(pd.read_csv(sys.argv[1])):,.0f}")
''',
}

FILES["demand"] = {
    "docs/brief.md": """# How much bread to order

Every evening the planner orders each store's loaves for the day after tomorrow. The number
we need is how many loaves customers will want that day. Ordering too few loses the sale;
bread left over is given away.

""",
    "docs/columns.md": """# Columns

`data/daily.csv`, one row per store, product and day, written by the tills after closing.

| Column | Meaning |
| --- | --- |
| day | Date |
| store, product | Names |
| sold | Loaves sold |
| delivered | Loaves delivered that morning |
| temperature | Highest temperature of the day, from the weather service's archive |
| promo | 1 if the product was in the weekly leaflet, which is printed ten days ahead |

`src/features.py` adds weekday, sold_2 (sales two days earlier), sold_7 (a week earlier) and
mean_28 (the mean of the 28 days up to two days earlier).
""",
    "docs/model_card.md": """# Model card

Predicts loaves per store, product and day. Trained on January to September, tested on
October and November.

| | Mean error |
| --- | --- |
| This model, October and November | {mape:.0%} |
| Same day last week (what we do now), last December | {naive:.0%} |
""",
    "src/features.py": '''"""Features for one row per store, product and day."""

import pandas as pd

FEATURES = ["store_code", "product_code", "weekday", "temperature", "promo", "sold_2", "sold_7",
            "mean_28"]


def add_features(daily: pd.DataFrame) -> pd.DataFrame:
    daily = daily.sort_values(["store", "product", "day"]).copy()
    sold = daily.groupby(["store", "product"])["sold"]
    daily["sold_2"] = sold.shift(2)
    daily["sold_7"] = sold.shift(7)
    daily["mean_28"] = sold.transform(lambda s: s.shift(2).rolling(28).mean())
    daily["weekday"] = daily["day"].dt.dayofweek
    daily["store_code"] = pd.factorize(daily["store"])[0]
    daily["product_code"] = pd.factorize(daily["product"])[0]
    return daily
''',
    "src/train.py": '''"""Train the demand model and write the numbers for the model card."""

import json

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from features import FEATURES, add_features


def mape(actual, predicted):
    keep = actual > 0  # can't divide by zero
    return float(((predicted[keep] - actual[keep]).abs() / actual[keep]).mean())


def main():
    daily = add_features(pd.read_csv("data/daily.csv", parse_dates=["day"]))
    december = daily[daily["day"].dt.year == 2025].dropna()
    rows = daily[daily["day"].dt.year == 2026].dropna()
    train, test = rows[rows["day"] < "2026-10-01"], rows[rows["day"] >= "2026-10-01"]
    train.to_csv("data/train.csv", index=False)
    test.to_csv("data/test.csv", index=False)
    model = RandomForestRegressor(150, min_samples_leaf=3, n_jobs=-1)
    model.fit(train[FEATURES], train["sold"])
    predicted = pd.Series(model.predict(test[FEATURES]), test.index)
    json.dump({"mape": mape(test["sold"], predicted),
               "naive": mape(december["sold"], december["sold_7"])}, open("metrics.json", "w"))
    joblib.dump(model, "models/model.joblib")


if __name__ == "__main__":
    main()
''',
    "src/order.py": '''"""Print the order for one store: python src/order.py <store> <day>"""

import sys

import joblib
import pandas as pd

from features import FEATURES, add_features


def order(store: str, day: str) -> pd.Series:
    """Run two evenings ahead; the weather forecast for the day is already in the file."""
    daily = pd.read_csv("data/daily.csv", parse_dates=["day"])
    daily = add_features(daily[daily["store"] == store])
    rows = daily[daily["day"] == day]
    model = joblib.load("models/model.joblib")
    return pd.Series(model.predict(rows[FEATURES]).round(), rows["product"])


if __name__ == "__main__":
    print(order(*sys.argv[1:3]).to_string())
''',
}


def loan_data(rng):
    n = 9000
    branch = rng.choice(["north", "south", "east", "west"], n, p=[0.3, 0.3, 0.2, 0.2])
    income = np.exp(rng.normal(10.8, 0.45, n)).round(-2)
    amount = (np.exp(rng.normal(8.9, 0.6, n)) / 100).round() * 100
    debt = (rng.gamma(1.3, 9000, n)).round(-2)
    age = rng.integers(20, 71, n)
    own = rng.random(n) < 1 / 6
    years = np.where(own, np.nan, rng.gamma(1.6, 4, n).round(1))
    z = (
        -2.1
        + 1.1 * np.log(debt / income + 0.1)
        + 1.3 * own
        + 0.5 * (amount / income > 0.25)
        - 0.02 * (age - 40)
        - 0.05 * np.nan_to_num(years)
        + rng.normal(0, 0.5, n)
    )
    bad = rng.random(n) < 1 / (1 + np.exp(-z))
    rate = (6 + 1.1 * (z + 3) + rng.normal(0, 1.5, n)).clip(3, 25).round(2)
    calls = np.where(bad, rng.poisson(6, n), rng.poisson(0.2, n))
    return {
        "loans.csv": pd.DataFrame(
            {
                "loan_id": np.arange(n) + 30_000,
                "branch": branch,
                "amount": amount.astype(int),
                "income": np.where(branch == "north", income / 1000, income),
                "debt": debt.astype(int),
                "age": age,
                "rate": rate,
                "employer_years": years,
                "collections_calls": calls,
                "defaulted": bad.astype(int),
            }
        )
    }


def demand_data(rng):
    days = pd.date_range("2025-11-01", "2026-11-30")
    warm = 12 - 11 * np.cos((days.dayofyear - 20) / 365 * 2 * np.pi) + rng.normal(0, 3.5, len(days))
    rows = []
    for store, size in zip(
        ["Quay", "Mill", "Abbey", "Park", "Dock", "Hill", "Cross", "Glen"],
        rng.uniform(0.5, 1.8, 8),
        strict=True,
    ):
        for product, base in (("white", 42), ("rye", 14), ("seeded", 22), ("rolls", 6)):
            week = np.repeat(rng.random(len(days) // 7 + 2) < 0.15, 7)[: len(days)]
            level = base * size * np.exp(np.cumsum(rng.normal(0, 0.012, len(days))))
            mean = (
                level
                * (1 + 0.35 * (days.dayofweek >= 5))
                * (1 - 0.012 * (warm - 12))
                * (1 + 0.6 * week)
                * (1 + 0.5 * ((days.month == 12) & (days.day > 14)))
            )
            want = rng.poisson(np.maximum(mean, 0.3))
            brought = np.ceil(
                pd.Series(level).rolling(7, 1).mean() * rng.uniform(1.0, 1.25)
            ).astype(int)
            rows.append(
                pd.DataFrame(
                    {
                        "day": days,
                        "store": store,
                        "product": product,
                        "sold": np.minimum(want, brought),
                        "delivered": brought,
                        "temperature": warm.round(1),
                        "promo": week.astype(int),
                    }
                )
            )
    return {"daily.csv": pd.concat(rows).sort_values(["day", "store", "product"])}


def main():
    import json

    import joblib
    import sklearn

    pins = (
        f"numpy=={np.__version__}\npandas=={pd.__version__}\n"
        f"scikit-learn=={sklearn.__version__}\njoblib=={joblib.__version__}\n"
    )
    for seed, (name, make) in enumerate({"loan": loan_data, "demand": demand_data}.items()):
        root = Path(sys.argv[1]) / name
        for path, text in (
            FILES[name] | {"requirements.txt": pins, ".gitignore": "data/\nmodels/\n"}
        ).items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        for folder in ("data", "models"):
            (root / folder).mkdir(exist_ok=True)
        for file, table in make(np.random.default_rng(40 + seed)).items():
            table.to_csv(root / "data" / file, index=False)
        subprocess.run([sys.executable, "src/train.py"], cwd=root, check=True)
        card = root / "docs/model_card.md"
        card.write_text(card.read_text().format(**json.loads((root / "metrics.json").read_text())))


if __name__ == "__main__":
    main()
