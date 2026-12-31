-- Q1: Monthly GMV, MoM Growth %, Late Rate %, Rolling 3M Late Rate
WITH monthly AS (
    SELECT
        order_month,
        COUNT(DISTINCT order_id) AS total_orders,
        SUM(price) AS gmv,
        100.0 * COUNT(DISTINCT CASE WHEN is_late = 1 THEN order_id END)
              / NULLIF(COUNT(DISTINCT order_id), 0) AS late_delivery_pct
    FROM mart_order_items_enriched
    GROUP BY 1
)
SELECT
    order_month,
    total_orders,
    ROUND(gmv, 2) AS gmv,
    ROUND(100.0 * (gmv - LAG(gmv) OVER (ORDER BY order_month))
          / NULLIF(LAG(gmv) OVER (ORDER BY order_month), 0), 2) AS mom_gmv_growth_pct,
    ROUND(late_delivery_pct, 2) AS late_delivery_pct,
    ROUND(AVG(late_delivery_pct) OVER (
        ORDER BY order_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_3m_late_pct
FROM monthly
ORDER BY order_month;

-- Q2: Top 15 Categories by Revenue at Risk
SELECT
    category,
    COUNT(DISTINCT order_id) AS orders,
    ROUND(SUM(price), 2) AS gmv,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN is_late = 1 THEN order_id END)
          / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS late_pct,
    ROUND(AVG(review_score), 2) AS avg_review,
    ROUND(SUM(CASE WHEN is_late = 1 THEN price ELSE 0 END), 2) AS revenue_at_risk
FROM mart_order_items_enriched
GROUP BY category
HAVING COUNT(DISTINCT order_id) >= 50
ORDER BY revenue_at_risk DESC
LIMIT 15;

-- Q3: Review Score Cliff by Delay Bucket (Order Grain!)
WITH bucketed AS (
    SELECT
        order_id,
        review_score,
        CASE
            WHEN delay_days <= 0 THEN '1. On-Time / Early'
            WHEN delay_days <= 3 THEN '2. 1-3 Days Late'
            WHEN delay_days <= 7 THEN '3. 4-7 Days Late'
            ELSE '4. >7 Days Late'
        END AS delay_bucket
    FROM stg_orders_delivered
)
SELECT
    delay_bucket,
    COUNT(*) AS orders,
    ROUND(AVG(review_score), 2) AS avg_review,
    ROUND(100.0 * SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) / COUNT(review_score), 2) AS bad_review_pct
FROM bucketed
GROUP BY delay_bucket
ORDER BY delay_bucket;