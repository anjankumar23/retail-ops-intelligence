-- Retail Operations & Customer Experience Intelligence
-- Run against data/processed/retail_ops.db (SQLite).
-- Item revenue excludes freight and is not profit.

-- 1. Executive KPI summary
SELECT COUNT(DISTINCT order_id) AS total_orders,
       SUM(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
       ROUND(SUM(item_revenue), 2) AS item_revenue,
       ROUND(AVG(CASE WHEN item_revenue > 0 THEN item_revenue END), 2) AS average_order_value,
       ROUND(100.0 * SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END) /
             NULLIF(SUM(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END), 0), 2) AS late_delivery_pct,
       ROUND(AVG(CASE WHEN is_delivered = 1 THEN delivery_days END), 2) AS avg_delivery_days,
       ROUND(AVG(review_score), 2) AS avg_review_score
FROM orders_analytics;

-- 2. Monthly revenue and month-over-month change
WITH monthly AS (
    SELECT purchase_month, SUM(item_revenue) AS item_revenue,
           COUNT(DISTINCT order_id) AS orders
    FROM orders_analytics GROUP BY purchase_month
)
SELECT purchase_month, orders, ROUND(item_revenue, 2) AS item_revenue,
       ROUND(item_revenue - LAG(item_revenue) OVER (ORDER BY purchase_month), 2) AS revenue_change
FROM monthly ORDER BY purchase_month;

-- 3. Delivery performance by customer region (minimum 15 delivered orders)
SELECT customer_state, COUNT(*) AS delivered_orders,
       SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
       ROUND(100.0 * AVG(CASE WHEN is_late = 1 THEN 1.0 ELSE 0.0 END), 2) AS late_rate_pct,
       ROUND(AVG(delivery_days), 2) AS avg_delivery_days
FROM orders_analytics WHERE is_delivered = 1
GROUP BY customer_state HAVING COUNT(*) >= 15 ORDER BY late_rate_pct DESC;

-- 4. Seller scorecard
SELECT primary_seller_id, primary_seller_state, COUNT(*) AS delivered_orders,
       ROUND(SUM(item_revenue), 2) AS item_revenue,
       ROUND(100.0 * AVG(CASE WHEN is_late = 1 THEN 1.0 ELSE 0.0 END), 2) AS late_rate_pct,
       ROUND(AVG(review_score), 2) AS avg_review_score
FROM orders_analytics
WHERE is_delivered = 1 AND primary_seller_id <> 'Unknown'
GROUP BY primary_seller_id, primary_seller_state
HAVING COUNT(*) >= 15 ORDER BY late_rate_pct DESC, delivered_orders DESC;

-- 5. Category performance
SELECT primary_category, COUNT(*) AS delivered_orders,
       ROUND(SUM(item_revenue), 2) AS item_revenue,
       ROUND(AVG(review_score), 2) AS avg_review_score,
       ROUND(100.0 * AVG(CASE WHEN is_low_review = 1 THEN 1.0 ELSE 0.0 END), 2) AS low_review_pct
FROM orders_analytics WHERE is_delivered = 1
GROUP BY primary_category ORDER BY item_revenue DESC;

-- 6. Delivery delay versus customer rating
SELECT delivery_bucket, COUNT(*) AS delivered_orders,
       ROUND(AVG(review_score), 2) AS avg_review_score,
       ROUND(100.0 * AVG(CASE WHEN is_low_review = 1 THEN 1.0 ELSE 0.0 END), 2) AS low_review_pct
FROM orders_analytics
WHERE is_delivered = 1 AND review_score IS NOT NULL
GROUP BY delivery_bucket
ORDER BY CASE delivery_bucket WHEN 'On time / early' THEN 1
    WHEN '1-3 days late' THEN 2 WHEN '4+ days late' THEN 3 ELSE 4 END;

-- 7. Customer segment distribution
SELECT customer_segment, COUNT(*) AS customers, ROUND(AVG(order_count), 2) AS avg_orders,
       ROUND(AVG(item_revenue), 2) AS avg_customer_item_revenue
FROM customer_segments GROUP BY customer_segment ORDER BY customers DESC;

-- 8. Repeat-customer revenue contribution
SELECT CASE WHEN is_repeat_customer = 1 THEN 'Repeat customer order'
            ELSE 'One-time customer order' END AS customer_type,
       COUNT(DISTINCT order_id) AS orders, ROUND(SUM(item_revenue), 2) AS item_revenue,
       ROUND(100.0 * SUM(item_revenue) /
             (SELECT SUM(item_revenue) FROM orders_analytics), 2) AS revenue_share_pct
FROM orders_analytics GROUP BY customer_type;

-- 9. Payment method mix
SELECT payment_type, COUNT(DISTINCT order_id) AS orders,
       ROUND(SUM(payment_value), 2) AS payment_value,
       ROUND(AVG(payment_value), 2) AS avg_payment_value
FROM orders_analytics GROUP BY payment_type ORDER BY payment_value DESC;

-- 10. Delivery and satisfaction by month
SELECT purchase_month, COUNT(*) AS delivered_orders,
       ROUND(100.0 * AVG(CASE WHEN is_late = 1 THEN 1.0 ELSE 0.0 END), 2) AS late_rate_pct,
       ROUND(AVG(review_score), 2) AS avg_review_score
FROM orders_analytics WHERE is_delivered = 1
GROUP BY purchase_month ORDER BY purchase_month;

-- 11. High-revenue, high-dissatisfaction categories
SELECT primary_category, COUNT(*) AS delivered_orders,
       ROUND(SUM(item_revenue), 2) AS item_revenue,
       ROUND(100.0 * AVG(CASE WHEN is_low_review = 1 THEN 1.0 ELSE 0.0 END), 2) AS low_review_pct
FROM orders_analytics WHERE is_delivered = 1
GROUP BY primary_category HAVING COUNT(*) >= 10
ORDER BY item_revenue DESC, low_review_pct DESC;

-- 12. Unusual delivery timestamps for manual review
SELECT order_id, order_purchase_timestamp, order_delivered_customer_date,
       order_estimated_delivery_date, delivery_days, delay_days
FROM orders_analytics
WHERE is_delivered = 1 AND (delivery_days < 0 OR promised_days < 0 OR delivery_days > 90)
ORDER BY delivery_days DESC;

-- 13. Seller revenue concentration
WITH seller_revenue AS (
    SELECT primary_seller_id, SUM(item_revenue) AS revenue
    FROM orders_analytics WHERE is_delivered = 1 GROUP BY primary_seller_id
)
SELECT primary_seller_id, ROUND(revenue, 2) AS item_revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS revenue_share_pct,
       ROUND(100.0 * SUM(revenue) OVER (
           ORDER BY revenue DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) / SUM(revenue) OVER (), 2) AS cumulative_revenue_share_pct
FROM seller_revenue ORDER BY revenue DESC;

-- 14. Delivery risk by seller and region
SELECT primary_seller_id, customer_state, COUNT(*) AS delivered_orders,
       ROUND(100.0 * AVG(CASE WHEN is_late = 1 THEN 1.0 ELSE 0.0 END), 2) AS late_rate_pct
FROM orders_analytics WHERE is_delivered = 1
GROUP BY primary_seller_id, customer_state
HAVING COUNT(*) >= 8 ORDER BY late_rate_pct DESC, delivered_orders DESC;

-- 15. Data quality checks
SELECT
    SUM(CASE WHEN is_delivered = 1 AND delivery_days IS NULL THEN 1 ELSE 0 END) AS delivered_missing_delivery_days,
    SUM(CASE WHEN is_delivered = 0 AND delay_days IS NOT NULL THEN 1 ELSE 0 END) AS undelivered_with_delay,
    SUM(CASE WHEN item_revenue < 0 THEN 1 ELSE 0 END) AS negative_item_revenue,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_ids
FROM orders_analytics;

-- 16. Reconcile customer segments to order-level revenue
SELECT cs.customer_segment, COUNT(DISTINCT o.order_id) AS orders,
       COUNT(DISTINCT o.customer_unique_id) AS customers,
       ROUND(SUM(o.item_revenue), 2) AS item_revenue,
       ROUND(AVG(o.item_revenue), 2) AS avg_order_item_revenue
FROM orders_analytics AS o
JOIN customer_segments AS cs ON o.customer_unique_id = cs.customer_unique_id
GROUP BY cs.customer_segment ORDER BY item_revenue DESC;
