# Phase 1 — EDA & Grain Audit Notes

## Table Sizes & Date Range
- Purchase date range: `2016-09-04` to `2018-10-17`
- Total orders: `99,441` | Delivered orders: `96,478` | Canceled: `625` | Unavailable: `609`

## Data Quality Findings & Cleaning Plan
1. **Duplicate reviews per order:** `551` duplicate `order_id` rows → Keep latest review by `review_answer_timestamp`.
2. **Multi-item orders:** `9,803` orders have >1 item → Separate `fact_orders` (order grain) and `fact_order_items` (item grain) so GMV is never double-counted.
3. **Repeat customers:** `99,441` unique `customer_id` vs `96,096` `customer_unique_id` → Use `customer_unique_id` for 90-day repeat-purchase rate.
4. **Missing delivery dates (delivered):** `8` rows (`0.008%`) → Exclude from delivery SLA averages and log in DQ report.
5. **Untranslated categories:** `pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos` → Map manually via `EXTRA_TRANSLATIONS`.
6. **Null product categories & blank comments:** `610` products (`1.85%`) missing category → `"uncategorized"`; `58,247` reviews (`58.70%`) blank → `"No Written Comment"`.
7. **Price / Freight / Review sanity:** Price `0.85–6735.0`, Freight `0.0–409.68`, Review scores `[1, 2, 3, 4, 5]`.