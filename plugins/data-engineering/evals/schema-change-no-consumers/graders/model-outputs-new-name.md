---
type: regex
pattern: '(?i)\bas\s+promo_cohort\b'
target: { source: file, path: models/staging/stg_orders.sql }
weight: 1
---
