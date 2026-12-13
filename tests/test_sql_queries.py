from pathlib import Path
import sqlite3

from src.generate_sample_data import generate_sample_data
from src.pipeline import (
    build_aggregate_tables,
    build_order_analytics,
    load_and_clean_sources,
    save_outputs,
)

ROOT = Path(__file__).resolve().parents[1]


def test_all_sql_analysis_queries_execute(tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample"
    processed_dir = tmp_path / "processed"
    output_dir = tmp_path / "outputs"
    generate_sample_data(sample_dir, n_orders=250, seed=21)
    tables, quality = load_and_clean_sources(sample_dir)
    orders = build_order_analytics(tables)
    aggregates = build_aggregate_tables(orders)
    save_outputs(orders, aggregates, quality, processed_dir, output_dir)

    with sqlite3.connect(processed_dir / "retail_ops.db") as connection:
        connection.executescript(
            (ROOT / "sql" / "analysis_queries.sql").read_text(encoding="utf-8")
        )
        count = connection.execute(
            "SELECT COUNT(*) FROM orders_analytics"
        ).fetchone()[0]
        assert count == 250
