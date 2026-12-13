"""Reusable ingestion, cleaning, feature engineering and export pipeline."""
from __future__ import annotations

from pathlib import Path
import json
import logging
import sqlite3

import numpy as np
import pandas as pd

LOGGER = logging.getLogger(__name__)
DATE_COLUMNS = [
    "order_purchase_timestamp", "order_approved_at",
    "order_delivered_carrier_date", "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
FILE_ALIASES = {
    "orders": ["orders.csv", "olist_orders_dataset.csv"],
    "customers": ["customers.csv", "olist_customers_dataset.csv"],
    "order_items": ["order_items.csv", "olist_order_items_dataset.csv"],
    "order_payments": ["order_payments.csv", "olist_order_payments_dataset.csv"],
    "order_reviews": ["order_reviews.csv", "olist_order_reviews_dataset.csv"],
    "products": ["products.csv", "olist_products_dataset.csv"],
    "sellers": ["sellers.csv", "olist_sellers_dataset.csv"],
    "product_category_name_translation": ["product_category_name_translation.csv"],
}


def _read_csvs(source_dir: Path) -> dict[str, pd.DataFrame]:
    selected = {}
    missing = []
    for table, aliases in FILE_ALIASES.items():
        match = next((source_dir / name for name in aliases if (source_dir / name).exists()), None)
        if match is None:
            missing.append(" or ".join(aliases))
        else:
            selected[table] = match
    if missing:
        raise FileNotFoundError(
            f"Missing required CSV files in {source_dir}: {'; '.join(missing)}. "
            "Copy the eight Olist CSVs into data/raw/ or use --source sample."
        )
    return {name: pd.read_csv(path) for name, path in selected.items()}


def _safe_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", utc=True).dt.tz_convert(None)


def _mode_or_unknown(series: pd.Series) -> str:
    values = series.dropna()
    if values.empty:
        return "Unknown"
    mode = values.mode()
    return str(mode.iloc[0]) if not mode.empty else "Unknown"


def load_and_clean_sources(source_dir: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    """Load source CSVs, remove duplicates, normalise types and report quality."""
    raw = _read_csvs(source_dir)
    clean = {}
    report: dict = {"source_directory": str(source_dir), "tables": {}}
    for name, frame in raw.items():
        before = len(frame)
        frame = frame.drop_duplicates().copy()
        report["tables"][name] = {
            "input_rows": int(before),
            "after_exact_deduplication": int(len(frame)),
        }
        clean[name] = frame

    key_specs = {
        "orders": ["order_id"], "customers": ["customer_id"],
        "order_items": ["order_id", "order_item_id"], "products": ["product_id"],
        "sellers": ["seller_id"],
        "product_category_name_translation": ["product_category_name"],
    }
    for table, keys in key_specs.items():
        before = len(clean[table])
        clean[table] = clean[table].drop_duplicates(subset=keys, keep="last")
        report["tables"][table]["rows_removed_by_key_deduplication"] = int(before - len(clean[table]))

    reviews = clean["order_reviews"].copy()
    if "review_creation_date" in reviews.columns:
        reviews["review_creation_date"] = _safe_datetime(reviews["review_creation_date"])
        reviews = reviews.sort_values("review_creation_date")
    reviews = reviews.drop_duplicates("order_id", keep="last")
    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")
    clean["order_reviews"] = reviews

    for col in DATE_COLUMNS:
        if col in clean["orders"]:
            clean["orders"][col] = _safe_datetime(clean["orders"][col])
    for table, col in [
        ("order_items", "price"), ("order_items", "freight_value"),
        ("order_payments", "payment_value"), ("order_reviews", "review_score"),
    ]:
        clean[table][col] = pd.to_numeric(clean[table][col], errors="coerce")

    clean["customers"]["customer_unique_id"] = clean["customers"].get(
        "customer_unique_id", clean["customers"]["customer_id"]
    ).fillna(clean["customers"]["customer_id"])
    clean["products"]["product_category_name"] = clean["products"]["product_category_name"].fillna("unknown")
    clean["sellers"]["seller_state"] = clean["sellers"]["seller_state"].fillna("Unknown")
    clean["customers"]["customer_state"] = clean["customers"]["customer_state"].fillna("Unknown")

    null_checks = {}
    for table, columns in {
        "orders": ["order_id", "order_status", "order_purchase_timestamp"],
        "order_items": ["order_id", "product_id", "seller_id", "price", "freight_value"],
        "customers": ["customer_id", "customer_unique_id", "customer_state"],
    }.items():
        for col in columns:
            null_checks[f"{table}.{col}"] = int(clean[table][col].isna().sum())
    report["key_column_null_counts"] = null_checks
    return clean, report


def build_order_analytics(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Build a one-row-per-order analytical fact table."""
    items = tables["order_items"].merge(
        tables["products"][["product_id", "product_category_name"]],
        on="product_id", how="left", validate="many_to_one",
    ).merge(
        tables["product_category_name_translation"],
        on="product_category_name", how="left", validate="many_to_one",
    ).merge(
        tables["sellers"][["seller_id", "seller_state"]],
        on="seller_id", how="left", validate="many_to_one",
    )
    items["product_category_name_english"] = items["product_category_name_english"].fillna(
        items["product_category_name"].fillna("Unknown")
    )
    items["seller_state"] = items["seller_state"].fillna("Unknown")
    items["price"] = pd.to_numeric(items["price"], errors="coerce").fillna(0).clip(lower=0)
    items["freight_value"] = pd.to_numeric(items["freight_value"], errors="coerce").fillna(0).clip(lower=0)

    item_agg = items.groupby("order_id", as_index=False).agg(
        item_revenue=("price", "sum"),
        freight_value=("freight_value", "sum"),
        items_count=("order_item_id", "count"),
        seller_count=("seller_id", "nunique"),
    )
    category_rank = (
        items.groupby(["order_id", "product_category_name_english"], as_index=False)
        .agg(category_revenue=("price", "sum"))
        .sort_values(["order_id", "category_revenue"], ascending=[True, False])
        .drop_duplicates("order_id")
        [["order_id", "product_category_name_english"]]
        .rename(columns={"product_category_name_english": "primary_category"})
    )
    seller_rank = (
        items.groupby(["order_id", "seller_id", "seller_state"], as_index=False)
        .agg(seller_revenue=("price", "sum"))
        .sort_values(["order_id", "seller_revenue"], ascending=[True, False])
        .drop_duplicates("order_id")
        .rename(columns={"seller_id": "primary_seller_id", "seller_state": "primary_seller_state"})
        [["order_id", "primary_seller_id", "primary_seller_state"]]
    )
    item_agg = item_agg.merge(category_rank, on="order_id", how="left", validate="one_to_one")
    item_agg = item_agg.merge(seller_rank, on="order_id", how="left", validate="one_to_one")

    payments = tables["order_payments"].groupby("order_id", as_index=False).agg(
        payment_value=("payment_value", "sum"),
        payment_type=("payment_type", _mode_or_unknown),
    )
    reviews = tables["order_reviews"].groupby("order_id", as_index=False).agg(
        review_score=("review_score", "mean")
    )
    result = tables["orders"].merge(
        tables["customers"][["customer_id", "customer_unique_id", "customer_state"]],
        on="customer_id", how="left", validate="many_to_one",
    ).merge(item_agg, on="order_id", how="left", validate="one_to_one").merge(
        payments, on="order_id", how="left", validate="one_to_one"
    ).merge(reviews, on="order_id", how="left", validate="one_to_one")

    for col in ["item_revenue", "freight_value", "items_count", "seller_count"]:
        result[col] = result[col].fillna(0)
    for col in [
        "primary_category", "primary_seller_id", "primary_seller_state",
        "customer_state", "payment_type",
    ]:
        result[col] = result[col].fillna("Unknown")
    result["customer_unique_id"] = result["customer_unique_id"].fillna(result["customer_id"])
    result["order_status"] = result["order_status"].fillna("unknown").astype(str).str.lower().str.strip()

    result["is_delivered"] = (
        result["order_status"].eq("delivered")
        & result["order_delivered_customer_date"].notna()
        & result["order_estimated_delivery_date"].notna()
    )
    result["delivery_days"] = (
        result["order_delivered_customer_date"] - result["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400
    result["promised_days"] = (
        result["order_estimated_delivery_date"] - result["order_purchase_timestamp"]
    ).dt.total_seconds() / 86400
    result["delay_days"] = (
        result["order_delivered_customer_date"] - result["order_estimated_delivery_date"]
    ).dt.total_seconds() / 86400
    result.loc[~result["is_delivered"], ["delivery_days", "delay_days"]] = np.nan
    result["is_late"] = result["is_delivered"] & result["delay_days"].gt(0)
    result["delivery_bucket"] = np.select(
        [
            ~result["is_delivered"], result["delay_days"].le(0),
            result["delay_days"].le(3), result["delay_days"].gt(3),
        ],
        ["Not delivered", "On time / early", "1-3 days late", "4+ days late"],
        default="Unknown",
    )
    result["is_low_review"] = result["review_score"].le(2).fillna(False)
    customer_orders = result.groupby("customer_unique_id")["order_id"].transform("nunique")
    result["customer_order_count"] = customer_orders.astype(int)
    result["is_repeat_customer"] = customer_orders.gt(1)
    result["purchase_month"] = result["order_purchase_timestamp"].dt.to_period("M").astype(str)
    result["purchase_date"] = result["order_purchase_timestamp"].dt.date.astype(str)
    result["revenue_including_freight"] = result["item_revenue"] + result["freight_value"]

    keep = [
        "order_id", "customer_id", "customer_unique_id", "order_status",
        "order_purchase_timestamp", "purchase_date", "purchase_month",
        "order_approved_at", "order_delivered_carrier_date",
        "order_delivered_customer_date", "order_estimated_delivery_date",
        "customer_state", "primary_seller_state", "primary_seller_id",
        "primary_category", "payment_type", "item_revenue", "freight_value",
        "revenue_including_freight", "payment_value", "items_count", "seller_count",
        "delivery_days", "promised_days", "delay_days", "delivery_bucket",
        "is_delivered", "is_late", "review_score", "is_low_review",
        "customer_order_count", "is_repeat_customer",
    ]
    return result[keep].sort_values("order_purchase_timestamp").reset_index(drop=True)


def build_aggregate_tables(orders: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Create dashboard-ready scorecards from the order-level fact table."""
    delivered = orders[orders["is_delivered"]].copy()
    seller = delivered.groupby(["primary_seller_id", "primary_seller_state"], as_index=False).agg(
        delivered_orders=("order_id", "nunique"),
        item_revenue=("item_revenue", "sum"),
        late_orders=("is_late", "sum"),
        avg_delivery_days=("delivery_days", "mean"),
        avg_review_score=("review_score", "mean"),
    )
    seller["late_delivery_rate"] = seller["late_orders"] / seller["delivered_orders"].replace(0, np.nan)

    category = delivered.groupby("primary_category", as_index=False).agg(
        delivered_orders=("order_id", "nunique"),
        item_revenue=("item_revenue", "sum"),
        avg_review_score=("review_score", "mean"),
        low_review_orders=("is_low_review", "sum"),
        late_orders=("is_late", "sum"),
    )
    category["low_review_rate"] = category["low_review_orders"] / category["delivered_orders"].replace(0, np.nan)
    category["late_delivery_rate"] = category["late_orders"] / category["delivered_orders"].replace(0, np.nan)

    monthly = orders.groupby("purchase_month", as_index=False).agg(
        orders=("order_id", "nunique"), item_revenue=("item_revenue", "sum"),
        delivered_orders=("is_delivered", "sum"), late_orders=("is_late", "sum"),
        avg_review_score=("review_score", "mean"),
    )
    monthly["late_delivery_rate"] = monthly["late_orders"] / monthly["delivered_orders"].replace(0, np.nan)

    state = delivered.groupby("customer_state", as_index=False).agg(
        delivered_orders=("order_id", "nunique"), item_revenue=("item_revenue", "sum"),
        late_orders=("is_late", "sum"), avg_delivery_days=("delivery_days", "mean"),
        avg_review_score=("review_score", "mean"),
    )
    state["late_delivery_rate"] = state["late_orders"] / state["delivered_orders"].replace(0, np.nan)

    customer = orders.groupby("customer_unique_id", as_index=False).agg(
        order_count=("order_id", "nunique"), item_revenue=("item_revenue", "sum"),
        first_order=("order_purchase_timestamp", "min"),
        last_order=("order_purchase_timestamp", "max"),
    )
    customer["customer_segment"] = np.select(
        [customer["order_count"].ge(3), customer["order_count"].eq(2)],
        ["Loyal (3+ orders)", "Repeat (2 orders)"],
        default="One-time (1 order)",
    )
    return {
        "seller_performance": seller.sort_values("late_delivery_rate", ascending=False),
        "category_performance": category.sort_values("item_revenue", ascending=False),
        "monthly_performance": monthly,
        "state_performance": state.sort_values("late_delivery_rate", ascending=False),
        "customer_segments": customer,
    }


def write_recommendations(
    orders: pd.DataFrame,
    aggregates: dict[str, pd.DataFrame],
    output_file: Path,
) -> None:
    delivered = orders[orders["is_delivered"]]
    lines = [
        "# Business Recommendations",
        "",
        "These findings are generated from the selected dataset. They are investigation leads, not proof of causation.",
        "",
    ]
    if delivered.empty:
        lines.append("No delivered orders were available for analysis.")
    else:
        avg_review = delivered["review_score"].mean()
        lines.extend([
            "## Executive findings",
            f"- Late-delivery rate among delivered orders: **{delivered['is_late'].mean():.1%}**.",
            f"- Average delivery time: **{delivered['delivery_days'].mean():.1f} days**.",
            f"- Average review score where provided: **{avg_review:.2f}/5**." if pd.notna(avg_review) else "- Review scores are unavailable.",
            f"- Repeat-customer order share: **{orders['is_repeat_customer'].mean():.1%}**.",
            "",
            "## Recommended actions",
            "1. Investigate late-delivery regions by seller, route and promised lead time before changing service promises.",
            "2. Review dispatch and carrier handover for sellers with elevated late rates and sufficient order volume.",
            "3. Inspect products, packaging and delivery experience in categories with weaker customer reviews.",
            "4. Track repeat-purchase cohorts and test post-purchase engagement using incremental outcomes.",
            "5. Add shipping, return, refund and margin data before estimating cost savings or profit impact.",
        ])
        seller = aggregates["seller_performance"].query("delivered_orders >= 15").head(5)
        category = aggregates["category_performance"].sort_values("low_review_rate", ascending=False).head(3)
        state = aggregates["state_performance"].query("delivered_orders >= 15").head(3)
        lines.extend(["", "## Sellers to investigate (15+ delivered orders)"])
        lines.extend([
            f"- `{r.primary_seller_id}` ({r.primary_seller_state}): {r.late_delivery_rate:.1%} late across {int(r.delivered_orders)} orders."
            for r in seller.itertuples(index=False)
        ] or ["- No sellers met the minimum sample threshold."])
        lines.extend(["", "## Categories to investigate"])
        lines.extend([
            f"- {r.primary_category}: {r.low_review_rate:.1%} low-review orders."
            for r in category.itertuples(index=False)
        ])
        lines.extend(["", "## Regions to investigate (15+ delivered orders)"])
        lines.extend([
            f"- {r.customer_state}: {r.late_delivery_rate:.1%} late across {int(r.delivered_orders)} orders."
            for r in state.itertuples(index=False)
        ] or ["- No regions met the minimum sample threshold."])
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_outputs(
    orders: pd.DataFrame,
    aggregates: dict[str, pd.DataFrame],
    quality: dict,
    processed_dir: Path,
    output_dir: Path,
) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    orders.to_csv(processed_dir / "orders_analytics.csv", index=False)
    for name, frame in aggregates.items():
        frame.to_csv(processed_dir / f"{name}.csv", index=False)

    delivered = orders[orders["is_delivered"]]
    quality.update({
        "final_order_rows": int(len(orders)),
        "unique_order_ids": int(orders["order_id"].nunique()),
        "delivered_orders": int(orders["is_delivered"].sum()),
        "orders_without_purchase_timestamp": int(orders["order_purchase_timestamp"].isna().sum()),
        "duplicate_order_ids_in_final": int(orders["order_id"].duplicated().sum()),
        "delivered_orders_missing_delivery_metrics": int(delivered["delivery_days"].isna().sum()),
    })
    (processed_dir / "data_quality_report.json").write_text(
        json.dumps(quality, indent=2, default=str), encoding="utf-8"
    )
    write_recommendations(orders, aggregates, output_dir / "business_recommendations.md")

    with sqlite3.connect(processed_dir / "retail_ops.db") as connection:
        orders.to_sql("orders_analytics", connection, if_exists="replace", index=False)
        for name, frame in aggregates.items():
            frame.to_sql(name, connection, if_exists="replace", index=False)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_purchase_month ON orders_analytics(purchase_month)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_category ON orders_analytics(primary_category)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_orders_state ON orders_analytics(customer_state)")


def run_pipeline(source: str = "sample", project_dir: Path | None = None) -> dict[str, object]:
    """Run the full ingestion, cleaning, aggregation and export flow."""
    project_dir = project_dir or Path(__file__).resolve().parents[1]
    source_dir = project_dir / "data" / ("sample" if source == "sample" else "raw")
    processed_dir = project_dir / "data" / "processed"
    output_dir = project_dir / "outputs"
    LOGGER.info("Loading %s dataset from %s", source, source_dir)
    tables, quality = load_and_clean_sources(source_dir)
    orders = build_order_analytics(tables)
    aggregates = build_aggregate_tables(orders)
    save_outputs(orders, aggregates, quality, processed_dir, output_dir)
    summary = {
        "source": source,
        "orders": int(orders["order_id"].nunique()),
        "delivered_orders": int(orders["is_delivered"].sum()),
        "item_revenue": round(float(orders["item_revenue"].sum()), 2),
        "late_delivery_rate": round(float(orders.loc[orders["is_delivered"], "is_late"].mean()), 4)
        if orders["is_delivered"].any() else None,
        "processed_directory": str(processed_dir),
    }
    LOGGER.info("Pipeline completed: %s", summary)
    return summary
