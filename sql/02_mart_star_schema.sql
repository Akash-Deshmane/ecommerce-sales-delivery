CREATE OR REPLACE VIEW mart_order_items_enriched AS
SELECT
    oi.order_id,
    oi.order_item_id,
    od.order_purchase_timestamp,
    DATE_TRUNC('month', od.order_purchase_timestamp) AS order_month,
    oi.product_id,
    COALESCE(
        t.product_category_name_english,
        CASE p.product_category_name
            WHEN 'pc_gamer' THEN 'pc_gamer'
            WHEN 'portateis_cozinha_e_preparadores_de_alimentos' THEN 'kitchen_appliances'
            ELSE p.product_category_name
        END,
        'uncategorized'
    ) AS category,
    oi.seller_id,
    s.seller_state,
    od.customer_state,
    s.seller_state || ' -> ' || od.customer_state AS route,
    oi.price,
    oi.freight_value,
    od.delay_days,
    od.is_late,
    od.review_score
FROM stg_orders_delivered od
INNER JOIN raw_order_items oi ON od.order_id = oi.order_id
LEFT JOIN raw_products p ON oi.product_id = p.product_id
LEFT JOIN raw_translation t ON p.product_category_name = t.product_category_name
LEFT JOIN raw_sellers s ON oi.seller_id = s.seller_id;