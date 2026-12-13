# Optional real dataset

For an optional real-world validation run, download the **Brazilian E-Commerce Public Dataset by Olist**:

https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

Unzip the archive and copy these eight CSV files into this folder, keeping their original filenames:

- `olist_orders_dataset.csv`
- `olist_customers_dataset.csv`
- `olist_order_items_dataset.csv`
- `olist_order_payments_dataset.csv`
- `olist_order_reviews_dataset.csv`
- `olist_products_dataset.csv`
- `olist_sellers_dataset.csv`
- `product_category_name_translation.csv`

Run `python run_pipeline.py --source olist` from the repository root. The pipeline recognises both original Olist filenames and the simplified filenames used by the synthetic sample generator.

The raw files are intentionally excluded from Git. Review the dataset's current licence and terms before reuse or redistribution. Olist records are historical (2016–2018), not live data.
