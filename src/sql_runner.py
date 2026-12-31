import json
from pathlib import Path
import duckdb
import pandas as pd
from src.config import PROCESSED_DIR, RAW_DIR, RAW_FILES

SQL_DIR = Path("sql")
DB_PATH = PROCESSED_DIR / "ecommerce.duckdb"


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    try:
        for name, fname in RAW_FILES.items():
            path = (RAW_DIR / fname).as_posix()
            con.execute(f"CREATE OR REPLACE TABLE raw_{name} AS SELECT * FROM read_csv_auto('{path}')")

        con.execute((SQL_DIR / "01_staging_views.sql").read_text(encoding="utf-8"))
        con.execute((SQL_DIR / "02_mart_star_schema.sql").read_text(encoding="utf-8"))

        sql_orders, sql_gmv, sql_late_pct, sql_review = con.execute("""
            SELECT
                (SELECT COUNT(DISTINCT order_id) FROM stg_orders_delivered),
                (SELECT ROUND(SUM(price), 2) FROM mart_order_items_enriched),
                (SELECT ROUND(100.0 * AVG(is_late), 2) FROM stg_orders_delivered),
                (SELECT ROUND(AVG(review_score), 2) FROM stg_orders_delivered)
        """).fetchone()

        # Compare apples-to-apples against Python (exact same 96,470 delivered orders!)
        dq = json.loads((PROCESSED_DIR / "dq_report.json").read_text(encoding="utf-8"))
        fact_items = pd.read_parquet(PROCESSED_DIR / "fact_order_items.parquet")
        py_gmv = round(float(fact_items.loc[(fact_items["order_status"] == "delivered") & (fact_items["is_late"].notna()), "price"].sum()), 2)

        recon = {
            "python_delivered_orders": int(dq["delivered_orders"]),
            "sql_delivered_orders": int(sql_orders),
            "python_delivered_gmv": py_gmv,
            "sql_delivered_gmv": float(sql_gmv),
            "gmv_diff": round(abs(py_gmv - float(sql_gmv)), 2),
            "python_late_pct": float(dq["late_orders_pct"]),
            "sql_late_pct": float(sql_late_pct),
            "python_avg_review": float(dq["avg_review_score"]),
            "sql_avg_review": float(sql_review),
        }
        recon["all_matched"] = (
            recon["python_delivered_orders"] == recon["sql_delivered_orders"]
            and recon["gmv_diff"] < 0.05
            and abs(recon["python_late_pct"] - recon["sql_late_pct"]) <= 0.05
            and abs(recon["python_avg_review"] - recon["sql_avg_review"]) <= 0.02
        )

        (PROCESSED_DIR / "reconciliation.json").write_text(json.dumps(recon, indent=2), encoding="utf-8")
        print("=== RECONCILIATION ===")
        print(json.dumps(recon, indent=2))

        print("\n=== TOP 10 CATEGORIES BY REVENUE AT RISK (SQL) ===")
        df_cat = con.execute("""
            SELECT category, COUNT(DISTINCT order_id) AS orders, ROUND(SUM(price), 2) AS gmv,
                   ROUND(100.0 * COUNT(DISTINCT CASE WHEN is_late = 1 THEN order_id END) / COUNT(DISTINCT order_id), 2) AS late_pct,
                   ROUND(AVG(review_score), 2) AS avg_review,
                   ROUND(SUM(CASE WHEN is_late = 1 THEN price ELSE 0 END), 2) AS revenue_at_risk
            FROM mart_order_items_enriched
            GROUP BY category HAVING COUNT(DISTINCT order_id) >= 50
            ORDER BY revenue_at_risk DESC LIMIT 10
        """).df()
        print(df_cat.to_string(index=False))

        print("\n=== REVIEW SCORE CLIFF (SQL) ===")
        df_cliff = con.execute("""
            WITH b AS (
                SELECT order_id, review_score,
                    CASE WHEN delay_days <= 0 THEN '1. On-Time / Early'
                         WHEN delay_days <= 3 THEN '2. 1-3 Days Late'
                         WHEN delay_days <= 7 THEN '3. 4-7 Days Late'
                         ELSE '4. >7 Days Late' END AS delay_bucket
                FROM stg_orders_delivered
            )
            SELECT delay_bucket, COUNT(*) AS orders, ROUND(AVG(review_score), 2) AS avg_review,
                   ROUND(100.0 * SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) / COUNT(review_score), 2) AS bad_review_pct
            FROM b GROUP BY delay_bucket ORDER BY delay_bucket
        """).df()
        print(df_cliff.to_string(index=False))
    finally:
        con.close()


if __name__ == "__main__":
    main()