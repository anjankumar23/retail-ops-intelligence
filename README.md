# Retail Operations & Customer Experience Intelligence

An end-to-end e-commerce analytics project that investigates delivery delays, seller reliability, category performance, revenue trends and repeat-customer behaviour.

The project demonstrates a complete analyst workflow: data generation/ingestion, cleaning, feature engineering, SQL analysis, a filterable dashboard, business recommendations and automated tests.

> **Data transparency:** the default dataset is synthetic and generated with a fixed random seed. It does not represent actual company orders or performance. An optional Olist dataset can be used for a real-world historical exercise; its records are from 2016–2018 and are not live company data.

## Business questions

An e-commerce operations team can use the analysis to investigate:

- Which customer regions and sellers have the highest late-delivery rates?
- How does customer review performance vary across delivery-delay groups?
- Which product categories contribute the most item revenue?
- Which categories combine meaningful revenue with weaker reviews?
- How are order volume and item revenue changing over time?
- What proportion of orders comes from repeat customers?
- Where should an operations manager investigate first?

## What is included

| Component | Implementation | Business use |
|---|---|---|
| Data generation | Python, NumPy and Pandas | Creates reproducible synthetic input data for immediate practice. |
| Data cleaning | Pandas | Handles duplicates, missing values, dates and numeric fields; reports data quality. |
| Feature engineering | Pandas | Creates an order-level fact table with revenue, delay, review and customer features. |
| SQL analysis | SQLite | 16 business queries using joins, aggregations, CTEs and window functions. |
| Dashboard | Streamlit and Plotly | Filters performance by date, category, customer region and order status. |
| Recommendations | Python report generator | Converts patterns into operational investigation ideas. |
| Testing | Pytest and GitHub Actions | Validates pipeline behaviour and SQL query execution. |

## Dashboard sections

Run the dashboard locally to explore four views:

1. **Executive overview:** orders, item revenue, average order value, delivery performance, monthly revenue and order-status mix.
2. **Delivery experience:** delivery timeliness, review scores by delay band and late-delivery rate by customer region.
3. **Seller and category:** seller scorecards, category revenue and low-review performance.
4. **Customer insights:** one-time, repeat and loyal customer segments and top customers by item revenue.

## Repository structure

```text
retail-ops-intelligence/
├── app.py                         # Interactive Streamlit dashboard
├── run_pipeline.py                # One-command pipeline runner
├── requirements.txt               # Python dependencies
├── pytest.ini                     # Test configuration
├── README.md
├── LICENSE
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── generate_sample_data.py     # Deterministic synthetic data generator
│   └── pipeline.py                 # Cleaning, feature engineering and exports
├── data/
│   ├── sample/                     # Synthetic CSVs generated locally
│   ├── raw/                        # Optional Olist CSVs (not committed)
│   └── processed/                  # Generated CSVs and SQLite database
├── sql/
│   └── analysis_queries.sql        # 16 business analysis queries
├── docs/
│   └── data_dictionary.md          # Field definitions and caveats
├── outputs/                        # Generated recommendations report
├── tests/
│   ├── test_pipeline.py
│   └── test_sql_queries.py
└── .github/workflows/
    └── tests.yml                   # Run pipeline and tests on GitHub Actions
```

## Run locally (Windows + VS Code)

### 1. Prerequisites

Install Python 3.10 or newer and Git. Clone this repository and open the folder in VS Code.

### 2. Create and activate a virtual environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt:

```bat
.venv\Scripts\activate.bat
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Generate sample data and run the pipeline

The sample CSV files are generated automatically the first time you run the pipeline:

```bash
python run_pipeline.py --source sample
```

To regenerate the deterministic 4,500-order sample:

```bash
python run_pipeline.py --source sample --regenerate-sample
```

The pipeline creates:

- `data/processed/orders_analytics.csv`
- Seller, category, monthly, region and customer scorecard CSVs
- `data/processed/data_quality_report.json`
- `data/processed/retail_ops.db` (SQLite)
- `outputs/business_recommendations.md`

Generated data and outputs are excluded from Git to keep the repository lightweight. They are recreated locally by the pipeline.

### 5. Launch the dashboard

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`).

### 6. Run the tests

```bash
pytest -q
```

## Optional: analyse the Olist public dataset

To run the project against the historical Brazilian E-Commerce Public Dataset by Olist:

1. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
2. Unzip it and copy the eight required CSV files into `data/raw/`.
3. Keep their original filenames; the complete list is in [data/raw/README.md](data/raw/README.md).
4. Run:

```bash
python run_pipeline.py --source olist
streamlit run app.py
```

The raw Olist files are intentionally not bundled. Review the dataset's licence and terms before reuse or redistribution. The records are historical (2016–2018), so do not describe them as current company performance.

## SQL analysis included

The SQL file contains 16 SQLite-compatible analyses, including:

- Executive KPI summary and monthly revenue movement
- Late delivery by customer region
- Seller scorecards and revenue concentration
- Category revenue and low-review rates
- Review score by delivery-delay band
- Customer segments and repeat-customer revenue contribution
- Payment-method mix
- Delivery and satisfaction trends by month
- Delivery timestamp and data-quality checks
- Seller/region delivery-risk combinations

The pipeline creates `data/processed/retail_ops.db`. Open it with DB Browser for SQLite or connect from Python:

```python
import sqlite3
import pandas as pd

with sqlite3.connect("data/processed/retail_ops.db") as connection:
    result = pd.read_sql_query(
        """
        SELECT customer_state,
               COUNT(*) AS delivered_orders,
               ROUND(100.0 * AVG(CASE WHEN is_late = 1 THEN 1.0 ELSE 0.0 END), 2)
                   AS late_rate_pct
        FROM orders_analytics
        WHERE is_delivered = 1
        GROUP BY customer_state
        ORDER BY late_rate_pct DESC
        """,
        connection,
    )
print(result)
```

## Metric definitions and limitations

- **Item revenue:** sum of item prices, excluding freight. It is not profit, gross margin or contribution margin.
- **Average order value:** average item revenue across orders with positive item revenue.
- **Late delivery:** actual delivery timestamp later than estimated delivery timestamp. Only delivered orders with both timestamps enter the denominator.
- **Low review:** review score of 1 or 2. Missing reviews are not assumed to be negative.
- **Repeat customer:** a customer key with more than one order in the selected dataset window.
- **Representative seller/category:** for orders with multiple sellers or categories, the order-level fact table assigns the seller/category contributing the most item revenue. This is a simplification; item-level attribution is required for seller contract scorecards.

The selected source tables do not include inventory snapshots, returns, refunds, shipping-cost, marketing-spend or product-margin data. Therefore, this project does not measure stockouts, return rates, actual shipping-cost savings or profit impact. Delivery delay and customer reviews may be associated, but this analysis does not prove causation.

See [docs/data_dictionary.md](docs/data_dictionary.md) for column-level definitions.

## Example business actions

| Observed pattern | Suggested follow-up |
|---|---|
| Region has a high late-delivery rate | Break it down by seller, carrier, route and promised lead time before changing delivery promises. |
| Seller has an elevated late rate and adequate order volume | Review dispatch, pickup handover and shipping-limit adherence. |
| Category has high revenue but weaker reviews | Inspect review text, product descriptions, packaging and delivery experience. |
| Review scores decline across longer delay bands | Quantify the association and test service improvements before making causal claims. |
| Repeat-customer share is low | Track acquisition cohorts and evaluate incremental repeat purchases from retention experiments. |

## License

This project is available under the MIT License. See [LICENSE](LICENSE).
