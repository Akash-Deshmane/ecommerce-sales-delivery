import json
from datetime import datetime, timezone
import pandas as pd
from src.config import PROCESSED_DIR


def check(name: str, passed: bool, details: str, metric=None) -> dict:
    return {"check": name, "status": "PASS" if passed else "FAIL", "details": details, "metric": metric}


def main() -> None:
    fact_orders = pd.read_parquet(PROCESSED_DIR / "fact_orders.parquet")
    fact_items = pd.read_parquet(PROCESSED_DIR / "fact_order_items.parquet")
    dim_customer = pd.read_parquet(PROCESSED_DIR / "dim_customer.parquet")
    dim_product = pd.read_parquet(PROCESSED_DIR / "dim_product.parquet")
    dim_seller = pd.read_parquet(PROCESSED_DIR / "dim_seller.parquet")

    delivered = fact_orders[fact_orders["order_status"] == "delivered"]
    missing_deliv_pct = float(delivered["order_delivered_customer_date"].isna().mean() * 100)
    scores = fact_orders["review_score"].dropna()

    checks = [
        check("unique_fact_orders_pk", fact_orders["order_id"].is_unique, "Zero duplicate order_id", int(fact_orders["order_id"].duplicated().sum())),
        check("unique_fact_items_pk", int(fact_items.duplicated(["order_id", "order_item_id"]).sum()) == 0, "Zero duplicate (order_id, order_item_id)", int(fact_items.duplicated(["order_id", "order_item_id"]).sum())),
        check("unique_dim_customer_pk", dim_customer["customer_id"].is_unique, "Zero duplicate customer_id"),
        check("unique_dim_product_pk", dim_product["product_id"].is_unique, "Zero duplicate product_id"),
        check("unique_dim_seller_pk", dim_seller["seller_id"].is_unique, "Zero duplicate seller_id"),
        check("non_negative_price", bool((fact_items["price"] >= 0).all()), "All prices >= 0"),
        check("non_negative_freight", bool((fact_items["freight_value"] >= 0).all()), "All freight >= 0"),
        check("valid_review_scores", bool(scores.between(1, 5).all()), "All review scores in [1, 5]"),
        check("fk_items_to_orders", bool(fact_items["order_id"].isin(fact_orders["order_id"]).all()), "All items link to fact_orders"),
        check("fk_items_to_products", bool(fact_items["product_id"].isin(dim_product["product_id"]).all()), "All items link to dim_product"),
        check("delivered_date_completeness", missing_deliv_pct < 0.1, "Delivered missing date < 0.1%", round(missing_deliv_pct, 4)),
    ]

    delivered_clean = delivered[delivered["order_delivered_customer_date"].notna()]
    delivered_gmv = float(fact_items.loc[fact_items["order_status"] == "delivered", "price"].sum())
    report = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "overall_status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL",
        "delivered_orders": int(len(delivered_clean)),
        "delivered_gmv": round(delivered_gmv, 2),
        "late_orders_pct": round(float(delivered_clean["is_late"].mean() * 100), 2),
        "avg_review_score": round(float(delivered_clean["review_score"].mean()), 2),
        "checks": checks,
    }
    (PROCESSED_DIR / "dq_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()