from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw")

files = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "translation": "product_category_name_translation.csv",
    "payments": "olist_order_payments_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
}

tables = {name: pd.read_csv(RAW_DIR / filename) for name, filename in files.items()}

print("=== 1. SHAPES & MISSING VALUES ===")
for name, df in tables.items():
    nulls = df.isna().sum()
    nulls = nulls[nulls > 0]
    print(f"\n[{name}] rows={len(df):,}, cols={df.shape[1]}")
    if len(nulls):
        for col, cnt in nulls.items():
            print(f"   missing {col}: {cnt:,} ({cnt / len(df) * 100:.2f}%)")
    else:
        print("   no missing values")



orders = tables["orders"]
items = tables["order_items"]
reviews = tables["order_reviews"]
customers = tables["customers"]
products = tables["products"]
translation = tables["translation"]

print("\n=== 2. ORDER STATUS COUNTS ===")
print(orders["order_status"].value_counts())

print("\n=== 3. GRAIN & DUPLICATE CHECKS ===")
print("orders.order_id unique?:", orders["order_id"].is_unique)
print(
    "order_items (order_id, order_item_id) duplicates:",
    items.duplicated(subset=["order_id", "order_item_id"]).sum(),
)
print("Duplicate order_id in reviews:", reviews["order_id"].duplicated().sum())
print(
    "Orders with >1 item:",
    (items.groupby("order_id").size() > 1).sum(),
)
print(
    "Unique customer_id vs customer_unique_id:",
    customers["customer_id"].nunique(),
    "vs",
    customers["customer_unique_id"].nunique(),
)
delivered = orders[orders["order_status"] == "delivered"]
print(
    "Delivered orders missing delivered_customer_date:",
    delivered["order_delivered_customer_date"].isna().sum(),
)

print("\n=== 4. DATE RANGE & VALUE SANITY ===")
purchase_dt = pd.to_datetime(orders["order_purchase_timestamp"], errors="coerce")
print("Purchase date range:", purchase_dt.min(), "to", purchase_dt.max())
print("Price min / max:", items["price"].min(), "/", items["price"].max())
print("Freight min / max:", items["freight_value"].min(), "/", items["freight_value"].max())
print("Review score values:", sorted(reviews["review_score"].dropna().unique().tolist()))

missing_trans = set(products["product_category_name"].dropna()) - set(
    translation["product_category_name"]
)
print("Categories missing English translation:", missing_trans)