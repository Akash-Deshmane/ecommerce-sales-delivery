import numpy as np
import pandas as pd

from src.config import EXTRA_TRANSLATIONS, PROCESSED_DIR, RAW_DIR, RAW_FILES, STATE_TO_REGION


def load_raw_tables() -> dict[str, pd.DataFrame]:
    return {name: pd.read_csv(RAW_DIR / fname) for name, fname in RAW_FILES.items()}


def build_star_schema(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    orders = raw["orders"].copy()
    items = raw["order_items"].copy()
    reviews = raw["order_reviews"].copy()
    customers = raw["customers"].copy()
    products = raw["products"].copy()
    translation = raw["translation"].copy()
    payments = raw["payments"].copy()
    sellers = raw["sellers"].copy()

    # 1. Parse timestamps
    for col in [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")
    reviews["review_creation_date"] = pd.to_datetime(reviews["review_creation_date"], errors="coerce")
    reviews["review_answer_timestamp"] = pd.to_datetime(reviews["review_answer_timestamp"], errors="coerce")

    # 2. Deduplicate reviews (removes 551 duplicate order_ids)
    reviews_latest = (
        reviews.sort_values(["review_answer_timestamp", "review_creation_date"], na_position="first")
        .drop_duplicates(subset=["order_id"], keep="last")[
            ["order_id", "review_score", "review_comment_message", "review_creation_date"]
        ]
    )

    # 3. Aggregate payments to order grain
    payments_agg = payments.groupby("order_id", as_index=False).agg(
        payment_value=("payment_value", "sum"),
        primary_payment_type=("payment_type", "first"),
        max_installments=("payment_installments", "max"),
    )

    # 4. Clean dimensions
    dim_customer = customers.drop_duplicates(subset=["customer_id"]).copy()
    dim_customer["customer_region"] = dim_customer["customer_state"].map(STATE_TO_REGION).fillna("Unknown")

    dim_seller = sellers.drop_duplicates(subset=["seller_id"]).copy()
    dim_seller["seller_region"] = dim_seller["seller_state"].map(STATE_TO_REGION).fillna("Unknown")

    dim_product = products.drop_duplicates(subset=["product_id"]).merge(
        translation.drop_duplicates(subset=["product_category_name"]),
        on="product_category_name",
        how="left",
    )
    dim_product["category_english"] = (
        dim_product["product_category_name_english"]
        .fillna(dim_product["product_category_name"].map(EXTRA_TRANSLATIONS))
        .fillna(dim_product["product_category_name"])
        .fillna("uncategorized")
    )
    dim_product["volume_cm3"] = (
        dim_product["product_length_cm"].fillna(0)
        * dim_product["product_height_cm"].fillna(0)
        * dim_product["product_width_cm"].fillna(0)
    )

    # 5. Order-level item summary
    items_enriched = (
        items.drop_duplicates(subset=["order_id", "order_item_id"])
        .merge(dim_seller[["seller_id", "seller_state", "seller_region"]], on="seller_id", how="left")
        .merge(dim_product[["product_id", "category_english", "product_weight_g", "volume_cm3"]], on="product_id", how="left")
    )
    order_item_summary = (
        items_enriched.sort_values("order_item_id")
        .groupby("order_id", as_index=False)
        .agg(
            item_count=("order_item_id", "count"),
            order_gmv=("price", "sum"),
            order_freight=("freight_value", "sum"),
            primary_seller_id=("seller_id", "first"),
            primary_seller_state=("seller_state", "first"),
            primary_category=("category_english", "first"),
            total_weight_g=("product_weight_g", "sum"),
            total_volume_cm3=("volume_cm3", "sum"),
        )
    )

    # 6. Build fact_orders (order grain)
    fact_orders = (
        orders.drop_duplicates(subset=["order_id"])
        .merge(dim_customer[["customer_id", "customer_unique_id", "customer_state", "customer_region"]], on="customer_id", how="left")
        .merge(reviews_latest, on="order_id", how="left")
        .merge(payments_agg, on="order_id", how="left")
        .merge(order_item_summary, on="order_id", how="left")
    )
    fact_orders["purchase_date"] = fact_orders["order_purchase_timestamp"].dt.normalize()
    fact_orders["order_month"] = fact_orders["order_purchase_timestamp"].dt.to_period("M").dt.to_timestamp()
    fact_orders["delivery_days"] = ((fact_orders["order_delivered_customer_date"] - fact_orders["order_purchase_timestamp"]).dt.total_seconds() / 86400).round(2)
    fact_orders["seller_dispatch_days"] = ((fact_orders["order_delivered_carrier_date"] - fact_orders["order_approved_at"]).dt.total_seconds() / 86400).clip(lower=0).round(2)
    fact_orders["carrier_transit_days"] = ((fact_orders["order_delivered_customer_date"] - fact_orders["order_delivered_carrier_date"]).dt.total_seconds() / 86400).clip(lower=0).round(2)
    fact_orders["delay_days"] = (fact_orders["order_delivered_customer_date"].dt.normalize() - fact_orders["order_estimated_delivery_date"].dt.normalize()).dt.days
    fact_orders["is_late"] = np.where(
        fact_orders["order_delivered_customer_date"].notna(),
        (fact_orders["order_delivered_customer_date"] > fact_orders["order_estimated_delivery_date"]).astype(int),
        np.nan,
    )
    fact_orders["delay_bucket"] = np.select(
        [fact_orders["delay_days"].isna(), fact_orders["delay_days"] <= 0, fact_orders["delay_days"] <= 3, fact_orders["delay_days"] <= 7],
        [None, "On-Time / Early", "1-3 Days Late", "4-7 Days Late"],
        default=">7 Days Late",
    )
    fact_orders["same_state_flag"] = (fact_orders["primary_seller_state"] == fact_orders["customer_state"]).astype(int)
    fact_orders["route"] = fact_orders["primary_seller_state"].fillna("UNK") + " -> " + fact_orders["customer_state"].fillna("UNK")

    # 7. Build fact_order_items (item grain)
    order_flags = fact_orders[["order_id", "order_status", "purchase_date", "order_month", "is_late", "delay_days", "review_score", "customer_region", "customer_state"]]
    fact_order_items = items_enriched.merge(order_flags, on="order_id", how="inner")
    fact_order_items["route"] = fact_order_items["seller_state"].fillna("UNK") + " -> " + fact_order_items["customer_state"].fillna("UNK")
    fact_order_items["freight_ratio"] = np.where(fact_order_items["price"] > 0, (fact_order_items["freight_value"] / fact_order_items["price"]).round(4), 0.0)

    # 8. Build customer_repeat_impact (customer_unique_id grain)
    delivered = fact_orders[(fact_orders["order_status"] == "delivered") & (fact_orders["order_delivered_customer_date"].notna())].sort_values("order_purchase_timestamp")
    first_orders = delivered.groupby("customer_unique_id", as_index=False).first()[
        ["customer_unique_id", "order_id", "order_purchase_timestamp", "is_late", "delay_bucket", "review_score", "customer_region"]
    ].rename(columns={
        "order_id": "first_order_id",
        "order_purchase_timestamp": "first_order_ts",
        "is_late": "first_order_late",
        "delay_bucket": "first_order_delay_bucket",
        "review_score": "first_order_review_score",
    })
    sub = delivered.merge(first_orders[["customer_unique_id", "first_order_id", "first_order_ts"]], on="customer_unique_id")
    sub = sub[sub["order_id"] != sub["first_order_id"]].copy()
    sub["days_since_first"] = (sub["order_purchase_timestamp"] - sub["first_order_ts"]).dt.total_seconds() / 86400
    rep90 = sub[sub["days_since_first"] <= 90].groupby("customer_unique_id")["order_id"].count().gt(0).rename("repeated_90d")
    customer_repeat_impact = first_orders.merge(rep90, on="customer_unique_id", how="left")
    customer_repeat_impact["repeated_90d"] = customer_repeat_impact["repeated_90d"].fillna(False).astype(int)

    # 9. Build dim_date
    dates = pd.date_range(fact_orders["purchase_date"].min(), fact_orders["purchase_date"].max(), freq="D")
    dim_date = pd.DataFrame({
        "date": dates,
        "year": dates.year,
        "quarter": dates.quarter,
        "month_num": dates.month,
        "month_name": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "day_of_week": dates.day_of_week,
        "day_name": dates.strftime("%a"),
        "is_weekend": (dates.day_of_week >= 5).astype(int),
    })

    return {
        "dim_date": dim_date,
        "dim_customer": dim_customer,
        "dim_product": dim_product,
        "dim_seller": dim_seller,
        "fact_orders": fact_orders,
        "fact_order_items": fact_order_items,
        "customer_repeat_impact": customer_repeat_impact,
    }


def save_tables(tables: dict[str, pd.DataFrame]) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_parquet(PROCESSED_DIR / f"{name}.parquet", index=False)
        df.to_csv(PROCESSED_DIR / f"{name}.csv", index=False)
        print(f"Saved {name}: {len(df):,} rows")


if __name__ == "__main__":
    raw_tables = load_raw_tables()
    star = build_star_schema(raw_tables)
    save_tables(star)