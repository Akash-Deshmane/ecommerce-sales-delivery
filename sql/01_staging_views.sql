CREATE OR REPLACE VIEW stg_latest_reviews AS
SELECT
    order_id,
    review_score,
    review_comment_message,
    CAST(review_creation_date AS TIMESTAMP) AS review_creation_date,
    CAST(review_answer_timestamp AS TIMESTAMP) AS review_answer_timestamp
FROM (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CAST(review_answer_timestamp AS TIMESTAMP) DESC NULLS LAST,
                     CAST(review_creation_date AS TIMESTAMP) DESC NULLS LAST
        ) AS rn
    FROM raw_order_reviews
)
WHERE rn = 1;

CREATE OR REPLACE VIEW stg_orders_delivered AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    CAST(o.order_purchase_timestamp AS TIMESTAMP) AS order_purchase_timestamp,
    CAST(o.order_delivered_customer_date AS TIMESTAMP) AS order_delivered_customer_date,
    CAST(o.order_estimated_delivery_date AS TIMESTAMP) AS order_estimated_delivery_date,
    c.customer_unique_id,
    c.customer_state,
    r.review_score,
    DATEDIFF(
        'day',
        CAST(o.order_estimated_delivery_date AS DATE),
        CAST(o.order_delivered_customer_date AS DATE)
    ) AS delay_days,
    CASE
        WHEN CAST(o.order_delivered_customer_date AS TIMESTAMP) > CAST(o.order_estimated_delivery_date AS TIMESTAMP)
        THEN 1 ELSE 0
    END AS is_late
FROM raw_orders o
LEFT JOIN raw_customers c ON o.customer_id = c.customer_id
LEFT JOIN stg_latest_reviews r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL;