#!/usr/bin/env bash
# Planted case: paid social sessions quadruple in the last week at its usual low conversion rate. Every channel converts as before; the blended rate falls on mix alone.
set -euo pipefail
mkdir -p data
uv run --no-project python - <<'PY'
import csv, random
from datetime import date, timedelta
random.seed(11)
MODE = "mix"
base = {"organic": (40000, 0.040), "direct": (20000, 0.050), "email": (10000, 0.060), "paid_social": (10000, 0.015)}
rows = []
start = date(2026, 9, 14)
for w in range(9):
    wk = start + timedelta(weeks=w)
    last = w == 8
    for ch, (s, r) in base.items():
        sess = round(s * (1 + random.uniform(-0.02, 0.02)))
        rate = r * (1 + random.uniform(-0.015, 0.015))
        if last:
            sess, rate = s, r
            if MODE == "mix" and ch == "paid_social":
                sess = 40000
            if MODE == "rate":
                rate = r * 0.83
        rows.append([wk.isoformat(), ch, sess, round(sess * rate)])
with open("data/weekly_channel.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["week_start", "channel", "sessions", "orders"]); w.writerows(rows)
PY
