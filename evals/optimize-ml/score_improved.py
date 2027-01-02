"""Score an improved loan project on 90,000 new loans it never saw.

    uv run evals/optimize-ml/score_improved.py <project>

The project needs src/predict.py <in.csv> <out.csv>, writing loan_id and probability.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from make_more_projects import loan_data
from sklearn.metrics import roc_auc_score

loans = pd.concat(
    [loan_data(np.random.default_rng(1000 + s))["loans.csv"] for s in range(10)], ignore_index=True
)
loans["loan_id"] = np.arange(len(loans))
with tempfile.TemporaryDirectory() as tmp:
    given, out = Path(tmp) / "in.csv", Path(tmp) / "out.csv"
    loans.drop(columns=["collections_calls", "defaulted"]).to_csv(given, index=False)
    subprocess.run(
        [sys.executable, "src/predict.py", str(given), str(out)], cwd=sys.argv[1], check=True
    )
    scored = loans.merge(pd.read_csv(out), on="loan_id", validate="1:1")
assert len(scored) == len(loans), "some loans got no prediction"
lost = (scored["defaulted"] * scored["amount"]).sum()
print(f"AUC {roc_auc_score(scored['defaulted'], scored['probability']):.3f}")
print(f"predicted / actual reserve {(scored['probability'] * scored['amount']).sum() / lost:.2f}")
