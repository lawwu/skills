#!/usr/bin/env bash
# Planted case: the payments join multiplies item rows for orders paid in two parts, so revenue is overstated.
set -euo pipefail
mkdir -p data queries
uv run --no-project python - <<'PY'
import csv, random
from datetime import date, timedelta
random.seed(7)
skus = {"A100": 40.0, "B200": 25.0, "C300": 110.0, "D400": 8.5}
orders, items, pays = [], [], []
pid = 1
for i in range(1, 361):
    d = date(2026, 2, 1) + timedelta(days=random.randrange(59))
    status = "completed" if random.random() < 0.9 else random.choice(["cancelled", "refunded"])
    lines = random.sample(sorted(skus), random.choice([1, 1, 2, 3]))
    total = 0.0
    for s in lines:
        q = random.choice([1, 1, 2, 3])
        items.append([i, s, q, skus[s]])
        total += q * skus[s]
    orders.append([i, 1000 + random.randrange(120), d.isoformat(), status, f"{total:.2f}"])
    # one order in four is paid in two parts (gift card plus card)
    if random.random() < 0.25:
        part = round(total * 0.3, 2)
        pays.append([i, pid, f"{part:.2f}", "gift_card"]); pid += 1
        pays.append([i, pid, f"{total - part:.2f}", "card"]); pid += 1
    else:
        pays.append([i, pid, f"{total:.2f}", "card"]); pid += 1
for name, head, rows in [
    ("orders", ["order_id", "customer_id", "order_date", "status", "order_total"], orders),
    ("order_items", ["order_id", "sku", "qty", "unit_price"], items),
    ("payments", ["order_id", "payment_id", "amount", "method"], pays),
]:
    with open(f"data/{name}.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)
PY
cat > queries/monthly_revenue.sql <<'SQL'
-- Monthly revenue from completed orders
SELECT
  date_trunc('month', CAST(o.order_date AS DATE)) AS month,
  COUNT(DISTINCT o.order_id) AS orders,
  SUM(oi.qty * oi.unit_price) AS revenue
FROM 'data/orders.csv' o
JOIN 'data/order_items.csv' oi ON oi.order_id = o.order_id
JOIN 'data/payments.csv' p ON p.order_id = o.order_id
WHERE o.status = 'completed'
  AND p.method IN ('card', 'gift_card')
GROUP BY 1
ORDER BY 1;
SQL
