from pathlib import Path

import pandas as pd

from src.generate_sample_data import generate_sample_data
from src.pipeline import (
    build_aggregate_tables,
    build_order_analytics,
    load_and_clean_sources,
)


def test_sample_pipeline_builds_one_row_per_order(tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample"
    generate_sample_data(sample_dir, n_orders=350, seed=7)
    tables, _ = load_and_clean_sources(sample_dir)
    orders = build_order_analytics(tables)

    assert len(orders) == 350
    assert orders["order_id"].is_unique
    assert orders["item_revenue"].ge(0).all()
    assert orders.loc[~orders["is_delivered"], "delay_days"].isna().all()
    assert (
        orders["is_late"]
        == (orders["is_delivered"] & orders["delay_days"].gt(0))
    ).all()


def test_aggregate_tables_have_expected_metrics(tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample"
    generate_sample_data(sample_dir, n_orders=500, seed=11)
    tables, _ = load_and_clean_sources(sample_dir)
    orders = build_order_analytics(tables)
    aggregates = build_aggregate_tables(orders)

    expected = {
        "seller_performance", "category_performance", "monthly_performance",
        "state_performance", "customer_segments",
    }
    assert set(aggregates) == expected
    assert aggregates["monthly_performance"]["purchase_month"].is_unique
    assert aggregates["customer_segments"]["customer_unique_id"].is_unique
    assert (aggregates["seller_performance"]["delivered_orders"] >= 1).all()


def test_purchase_timestamps_are_parseable(tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample"
    generate_sample_data(sample_dir, n_orders=100, seed=9)
    tables, _ = load_and_clean_sources(sample_dir)
    orders = build_order_analytics(tables)
    assert pd.api.types.is_datetime64_any_dtype(orders["order_purchase_timestamp"])
    assert orders["order_purchase_timestamp"].notna().all()
