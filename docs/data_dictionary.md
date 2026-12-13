# Data Dictionary

The pipeline creates one row per order in `data/processed/orders_analytics.csv` and the SQLite table `orders_analytics`.

| Column | Meaning | Notes |
|---|---|---|
| `order_id` | Order key | Unique after de-duplication. |
| `customer_id` | Order-specific customer key | Source customer key. |
| `customer_unique_id` | Customer identity across orders | Used for repeat-purchase analysis. |
| `order_status` | Order status | Normalised to lowercase. |
| `order_purchase_timestamp` | Purchase timestamp | Parsed as datetime. |
| `purchase_date` / `purchase_month` | Purchase date/month | ISO date and `YYYY-MM`. |
| `customer_state` | Customer region | Missing values become `Unknown`. |
| `primary_seller_id` | Seller with the largest item revenue on the order | Representative seller for multi-seller orders. |
| `primary_seller_state` | State of representative seller | Same representative-seller caveat applies. |
| `primary_category` | Category with the largest item revenue on the order | Representative category for multi-category orders. |
| `payment_type` | Most common payment type | Multiple payment rows are reduced to the mode. |
| `item_revenue` | Sum of item prices | Excludes freight; not profit or margin. |
| `freight_value` | Sum of freight charges | Kept separate from item revenue. |
| `revenue_including_freight` | Item revenue plus freight | May differ from recorded payments. |
| `payment_value` | Sum of recorded payment values | Aggregated across payment rows. |
| `items_count` | Number of order-item rows | Does not infer item quantity. |
| `seller_count` | Number of distinct sellers | Count of seller IDs. |
| `delivery_days` | Purchase-to-delivery duration | Only populated for qualifying delivered orders. |
| `promised_days` | Purchase-to-estimated-delivery duration | Useful for promised lead-time analysis. |
| `delay_days` | Actual delivery minus estimated delivery | Positive means late; zero/negative means on time or early. |
| `delivery_bucket` | Delivery timeliness group | Undelivered orders are kept separate. |
| `is_delivered` | Delivered-order eligibility flag | Requires delivered status and actual/estimated delivery timestamps. |
| `is_late` | Late-delivery flag | True only for qualifying delivered orders later than estimate. |
| `review_score` | Latest available order review | Multiple reviews per order are reduced to the latest when dated. |
| `is_low_review` | Review score is 1 or 2 | Missing reviews are not considered negative. |
| `customer_order_count` | Orders for this customer in the dataset | Depends on the observed data window. |
| `is_repeat_customer` | Customer has more than one order in the dataset | Depends on the observed data window. |

## Aggregate outputs

- `seller_performance.csv`: delivered orders, item revenue, late rate, delivery days and review score by representative seller.
- `category_performance.csv`: revenue and customer-experience measures by representative category.
- `monthly_performance.csv`: monthly order, revenue and delivery metrics.
- `state_performance.csv`: delivery performance by customer region.
- `customer_segments.csv`: one-time, repeat and loyal customer segments.
- `data_quality_report.json`: cleaning counts, key null counts and consistency checks.

## Interpretation limits

1. Delay and low review scores may be associated; this analysis does not prove causation.
2. Representative seller/category fields simplify multi-seller and multi-category orders. Use item-level attribution for contractual scorecards.
3. The selected tables do not contain inventory snapshots, returns, refunds, shipping costs, marketing spend or product margins. The project cannot measure stockouts, return rates, shipping savings or profit.
4. The included sample data is synthetic. It is not a record of an actual company.
