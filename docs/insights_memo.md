# Executive Insights & Recommendations Memo

**Dataset:** Brazilian E-Commerce Public Dataset by Olist (Kaggle)  
**Date Range:** `2016-09-04` to `2018-10-17`  
**Scope:** `96,470` delivered orders with valid delivery timestamps (`99,441` total orders; `625` canceled; `609` unavailable; `8` delivered orders missing delivery date excluded from SLA averages = `0.0083%`)  
**Currency:** Brazilian Real (`BRL` / `R$`)

---

## Executive Summary

Across **`96,470`** delivered orders representing **`R$ 13,220,248.93`** in GMV (reconciled with **`0.00` diff** across Python, DuckDB SQL, and Power BI DAX), **`8.11%`** of orders arrived after the estimated delivery date. Those late orders represent **`R$ 1.16M` (`8.77%` of GMV)** in revenue at risk — indicating that higher-value orders are disproportionately delayed.

Average review score overall is **`4.16 / 5`**, but late delivery triggers a severe rating collapse (`4.3` on-time → `1.7` when >7 days late), accounts for **51.2% of all named 1–2★ complaints**, and reduces 90-day repeat purchasing by **`10.7%` relative**.

---

## Key Findings

1. **The Review Score Cliff (`-2.6` stars):**
   - **On-Time / Early:** `4.3` stars
   - **1–3 Days Late:** `3.3` stars (`-1.0` star immediate penalty)
   - **4–7 Days Late:** `2.1` stars (`-2.2` stars)
   - **>7 Days Late:** `1.7` stars (`-2.6` stars)

2. **Root-Cause SLA Split (Carrier Transit, Not Seller Dispatch):**
   - Seller dispatch (`approved → carrier`) remains nearly flat across all 5 regions (~2.5–3 days).
   - Carrier transit (`carrier → customer`) drives almost the entire regional gap — **Northeast (`14.33%` late)** and **North (`9.80%`)** vs. **Center-West (`7.97%`)**, **Southeast (`7.45%`)**, and **South (`7.05%`)**.

3. **Top Offending Origin → Destination Routes:**
   - **`SP → RJ`:** `8,158` orders | **`15.48%` late** | `3.89` avg review | **`R$ 167,737.29`** at risk (#1 dollar exposure)
   - **`SP → CE`:** `969` orders | **`15.27%` late** | `3.97` avg review | `R$ 22,402.80` at risk
   - **`SP → BA`:** `2,307` orders | **`14.85%` late** | `3.87` avg review | `R$ 30,568.81` at risk
   - **`SP → ES`:** `1,461` orders | **`14.17%` late** | `4.05` avg review | `R$ 24,699.74` at risk
   - **`PR → RJ`:** `963` orders | **`14.02%` late** | `3.90` avg review | `R$ 20,046.46` at risk

4. **Priority "Fix First" Categories (`>8%` late & `<4.0` stars):**
   - **`bed_bath_table`** (largest GMV exposure inside the Fix-First quadrant)
   - **`office_furniture`** (lowest review score ~`3.5★`, ~`9.2%` late)
   - **`audio`** (~`13%` late, ~`3.8★`) and **`home_comfort`** (~`10.5%` late, ~`3.8★`)

5. **NLP Review Complaint Drivers (`98,673` deduplicated reviews; `10,838` negative written):**
   - **`Late / Non-Delivery`:** **`2,462`** (**51.2%** of all categorized complaints — nearly 4× larger than #2!)
   - `Customer Service / Refund`: `664` | `Product Quality`: `597` | `Wrong / Missing Item`: `558` | `Damaged / Defective`: `529`
   - `Other / General`: `6,028` *(future v2 opportunity: multilingual embeddings or expanded Portuguese phrase taxonomy)*

6. **90-Day Repeat-Purchase Impact (`customer_unique_id` grain):**
   - **On-Time First Order:** **`2.06%`** repeat within 90 days
   - **Late First Order:** **`1.84%`** repeat within 90 days (**`10.7%` relative drop**)

7. **Pre-Shipment ML Late-Risk Model & Base-Rate Drift:**
   - Chronological split (`77,176` train / `19,294` holdout), zero post-shipment data leakage (`L2 Logistic Regression`).
   - Holdout **`ROC-AUC: 0.7019`**, **`PR-AUC: 0.1066`**.
   - Top-20% alert queue achieves **`8.58%` late rate vs. `5.29%` baseline (`1.62×` lift)**.
   - Notable drift: late rate improved from `8.11%` overall to `5.29%` in the latest 20% window — justifying periodic model recalibration.

---

## Prioritized Recommendations

1. **Renegotiate 3PL SLAs & Add Secondary Carriers on Top 5 Corridors:** Focus immediately on `SP → RJ`, `SP → BA`, `SP → CE`, `SP → ES`, and `PR → RJ` — targeting carrier transit bottlenecks rather than penalizing seller handling.
2. **Proactive Pre-Shipment Risk Intervention:** Trigger automated SMS/email expectation updates (and expedited shipping upgrades for high-value orders) on orders scoring in the ML model's **top-20% High-Risk** queue.
3. **Category-Level Fulfillment Playbooks:** Audit promised lead times and carrier selection for **`bed_bath_table`**, **`office_furniture`**, **`audio`**, and **`home_comfort`**, especially ahead of peak seasonal surges (Black Friday / Q4).
4. **Expand Review Intelligence (v2):** Upgrade keyword/regex aspect tagging to multilingual transformer embeddings to classify the remaining `6,028` `Other / General` negative comments.

---

## Estimated Impact (What-If SLA Simulator @ 25% Late-Rate Reduction)

| Metric | Estimated Impact |
| :--- | :--- |
| Late Orders Avoided | **`1.96K`** (~`1,956` orders) |
| Protected GMV | **`R$ 289.73K`** |
| Projected Overall Review Score Lift | **`+0.04` stars** |
