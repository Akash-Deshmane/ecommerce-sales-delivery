# E-Commerce Sales & Delivery Analytics

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://ecommerce-sales-delivery-4exp2cvcqbmhxngikmksup.streamlit.app/)

> **Live Interactive Dashboard:** [ecommerce-sales-delivery-4exp2cvcqbmhxngikmksup.streamlit.app](https://ecommerce-sales-delivery-4exp2cvcqbmhxngikmksup.streamlit.app/)

An end-to-end **Python (`pandas`) • SQL (`DuckDB`) • Machine Learning & NLP • Power BI** analytics project built on the real **Brazilian E-Commerce Public Dataset by Olist** (`99,441` total orders; `96,470` delivered orders; `R$ 13.22M` GMV).

This project goes beyond descriptive dashboards by adding **grain-safe star-schema modeling**, **automated data quality contracts (`11/11 PASS`)**, **exact zero-diff Python ↔ DuckDB SQL ↔ Power BI reconciliation**, **root-cause SLA decomposition (Seller Dispatch vs. Carrier Transit)**, **multilingual NLP review aspect tagging**, a **leakage-free pre-shipment ML late-delivery risk model**, **90-day repeat-purchase impact**, and an interactive **What-If SLA Simulator**.

---

## Dashboard Showcase (4 Interactive Power BI Pages)

### 1. Executive Overview — GMV, Regional SLA & Top Categories
![Executive Overview](docs/screenshots/page1_executive_overview.jpg)

### 2. SLA Root-Cause (Seller vs. Carrier), Routes & Pre-Shipment ML Watchlist
![SLA Root-Cause & ML Risk](docs/screenshots/page2_sla_root_cause_ml.jpg)

### 3. Category Priority Quadrant, NLP Complaint Themes & 90-Day Retention Impact
![Category, NLP & Retention](docs/screenshots/page3_category_nlp_retention.jpg)

### 4. What-If SLA Simulator, ML Model Evaluation & Automated Data Quality Health
![SLA Simulator & Data Health](docs/screenshots/page4_simulator_dq.png)

---

## Architecture

```mermaid
flowchart LR
    A["Olist Raw CSVs (8 Tables)"] --> B["Python ETL (pandas) & Star Schema"]
    B --> C["Automated DQ Checks (11/11 PASS)"]
    B --> D["DuckDB SQL Views & Business Queries"]
    C --> E["Python <-> SQL Reconciliation (0.00 diff)"]
    B --> F["NLP Review Aspect Tagger (PT/EN)"]
    B --> G["Pre-Shipment ML Late-Risk Model"]
    D --> H["Power BI Star Schema & DAX (4 Pages)"]
    F --> H
    G --> H
```

---

## Verified Reconciliation (Python ↔ DuckDB SQL ↔ Power BI DAX)

| Metric | Python (`pandas`) | DuckDB SQL | Power BI DAX | Diff |
| :--- | :---: | :---: | :---: | :---: |
| **Delivered Orders** | `96,470` | `96,470` | `96K` (`96,470`) | **`0`** |
| **Delivered GMV (BRL / `R$`)** | `13,220,248.93` | `13,220,248.93` | `13.22M` | **`0.00`** |
| **Late Delivery Rate %** | `8.11%` | `8.11%` | `8.11%` | **`0.00%`** |
| **Average Review Score** | `4.16` | `4.16` | `4.16` | **`0.00`** |
| **Revenue at Risk (Late Orders)** | — | — | `R$ 1.16M` (`8.77%` of GMV) | — |

Audit logs committed in repo:
- [data/processed/dq_report.json](data/processed/dq_report.json) — **11/11 PASS**
- [data/processed/reconciliation.json](data/processed/reconciliation.json) — **`"all_matched": true`**
- [data/processed/ml_metrics.json](data/processed/ml_metrics.json) — Holdout evaluation metrics

---

## Key Business Findings & Quantified Impact

1. **The Review Score Cliff (`-2.6` stars):** On-time orders average **`4.3★`**, dropping immediately to **`3.3★`** at `1–3` days late, **`2.1★`** at `4–7` days late, and **`1.7★`** beyond `7` days late.
2. **Carrier Transit Drives Delays (Not Seller Dispatch):** Seller dispatch stays nearly flat (~2.5–3 days) across every region, while carrier transit drives **2× worse late rates** in **Northeast (`14.33%`)** and **North (`9.80%`)** vs. **South (`7.05%`)** and **Southeast (`7.45%`)**.
3. **Top Offending Corridor:** **`SP → RJ`** accounts for **`8,158` orders**, **`15.48%` late rate**, **`3.89★`** avg review, and **`R$ 167,737.29`** in revenue at risk — followed by `SP → CE` (`15.27%`), `SP → BA` (`14.85%`), `SP → ES` (`14.17%`), and `PR → RJ` (`14.02%`).
4. **Priority Categories (`>8%` late & `<4.0★`):** **`bed_bath_table`** (largest GMV bubble in the Fix-First quadrant), **`office_furniture`** (~`3.5★`), **`audio`** (~`13%` late), and **`home_comfort`**.
5. **NLP Review Drivers (`98,673` deduplicated reviews):** Among `10,838` negative written reviews, **`Late / Non-Delivery` (`2,462`)** is **51.2% of all named 1–2★ complaints** — nearly 4× larger than `Customer Service / Refund` (`664`), `Product Quality` (`597`), `Wrong / Missing Item` (`558`), and `Damaged / Defective` (`529`).
6. **90-Day Repeat-Purchase Loss:** Customers whose *first* order arrived on time repurchased within 90 days at **`2.06%`** vs. **`1.84%`** for late first orders (**`10.7%` relative drop**).
7. **Pre-Shipment ML Late-Risk Model (Zero Leakage):** Chronological `77,176` / `19,294` split using strictly pre-shipment features and lagged Bayesian seller/route historical late rates (`L2 Logistic Regression`). Achieves **`ROC-AUC: 0.7019`**, **`PR-AUC: 0.1066`**, and **`1.62×` lift** (`8.58%` late rate in top-20% alert queue vs. `5.29%` baseline), while surfacing real-world base-rate drift (`8.11%` overall → `5.29%` in latest 20% window).
8. **What-If SLA Simulator (`25%` late-rate reduction):** Avoids **`1.96K` late orders**, protects **`R$ 289.73K` in GMV**, and lifts overall review score by **`+0.04` stars**.

See the full executive write-up in [docs/insights_memo.md](docs/insights_memo.md) and the Phase 1 data/grain audit in [docs/eda_notes.md](docs/eda_notes.md).

---

## Project Structure

```text
ecommerce-sales-delivery/
├── data/
│   ├── raw/                  # Place 8 Olist Kaggle CSVs here (gitignored)
│   └── processed/            # Star schema CSV/Parquet + committed audit JSONs
│       ├── dq_report.json
│       ├── reconciliation.json
│       └── ml_metrics.json
├── docs/
│   ├── eda_notes.md          # Phase 1 grain audit & data quirks
│   ├── insights_memo.md      # Findings, recommendations & What-If impact
│   └── screenshots/          # All 4 Power BI dashboard pages
├── powerbi/
│   ├── dax_measures.dax      # All reconciled & What-If DAX measures
│   └── theme_ecommerce.json  # Custom Power BI executive theme
├── sql/
│   ├── 01_staging_views.sql  # Deduplicated reviews (ROW_NUMBER) & delivered orders
│   ├── 02_mart_star_schema.sql
│   └── 03_business_queries.sql  # MoM growth, rolling 3M late %, routes, review cliff
├── src/
│   ├── config.py             # Paths, 27-state region map, category fixes
│   ├── eda.py                # Phase 1 EDA & grain audit
│   ├── ingest_clean.py       # pandas ETL -> grain-safe star schema
│   ├── dq_checks.py          # 11 automated DQ contract checks
│   ├── sql_runner.py         # DuckDB loader, SQL views & reconciliation
│   ├── review_nlp.py         # Portuguese/English review aspect tagger
│   └── late_risk_model.py    # Leakage-free pre-shipment risk classifier
├── requirements.txt
└── README.md
```

---

## How to Reproduce Locally

1. **Clone & install dependencies:**
   ```bash
   git clone https://github.com/Akash-Deshmane/ecommerce-sales-delivery.git
   cd ecommerce-sales-delivery
   python -m venv .venv
   .venv\Scripts\activate      # Windows (macOS/Linux: source .venv/bin/activate)
   pip install -r requirements.txt
   ```
2. **Download the dataset:**  
   Download the **Brazilian E-Commerce Public Dataset by Olist** from Kaggle and place the 8 CSV files into `data/raw/`.
3. **Run the pipeline step by step:**
   ```bash
   python -m src.eda
   python -m src.ingest_clean
   python -m src.dq_checks
   python -m src.sql_runner
   python -m src.review_nlp
   python -m src.late_risk_model
   ```
4. **Open in Power BI:**  
   Load the 9 processed CSVs from `data/processed/` plus `dq_report.json`, apply `powerbi/theme_ecommerce.json`, wire the star-schema relationships, and paste the measures from `powerbi/dax_measures.dax`.
5. **Run the Interactive Streamlit Companion App (free browser demo):**
   ```bash
   streamlit run app/streamlit_app.py
   ```
   Powered by compact, real Olist summary CSVs in `app/demo_data/` (~41 KB total) for instant cold start on [Streamlit Community Cloud](https://share.streamlit.io).

---

## CI Quality Checks
Every push runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml), syntax-checking all Python modules and verifying that `dq_report.json` (`PASS`), `reconciliation.json` (`all_matched: true`), and `ml_metrics.json` (`ROC-AUC >= 0.65`) stay green.

---

## Key Data Engineering Decisions
- **Grain Safety:** Separated `fact_orders` (order grain, `551` duplicate reviews removed keeping latest answer) from `fact_order_items` (item grain, `9,803` multi-item orders) so GMV is never double-counted.
- **Customer Identity:** Used `customer_unique_id` (`96,096`) instead of order-level `customer_id` (`99,441`) for repeat-purchase analysis.
- **Category Translation Completeness:** Caught & manually mapped `pc_gamer` and `portateis_cozinha_e_preparadores_de_alimentos` → `kitchen_appliances`, and labeled `610` null categories as `uncategorized`.
- **DAX Filter-Context Safety:** Used `KEEPFILTERS(...)` / direct predicates on `fact_order_items` so outer filters (`is_late = 1`, `category_english`) are never overwritten by inner `CALCULATE` clauses.
- **Zero Data Leakage in ML:** Used strictly pre-shipment features, lagged Bayesian seller/route rates (`cumsum() - current`), and a chronological 80/20 split.

---

## Author
**Akash Deshmane**  
*Built with Python (`pandas`), DuckDB SQL, Power BI, and pure-NumPy/scikit-learn ML.*
