"""Run the complete Retail Operations & Customer Experience pipeline."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from src.generate_sample_data import generate_sample_data
from src.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        choices=["sample", "olist"],
        default="sample",
        help="Use synthetic demonstration data or downloaded Olist data.",
    )
    parser.add_argument(
        "--regenerate-sample",
        action="store_true",
        help="Regenerate deterministic synthetic CSVs before processing.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    root = Path(__file__).resolve().parent
    sample_dir = root / "data" / "sample"

    if args.source == "sample" and (
        args.regenerate_sample or not (sample_dir / "orders.csv").exists()
    ):
        generate_sample_data(sample_dir)

    summary = run_pipeline(args.source, root)
    print("\nPIPELINE SUMMARY")
    for key, value in summary.items():
        print(f"{key}: {value}")
    print("\nNext: run `streamlit run app.py` to open the dashboard.")


if __name__ == "__main__":
    main()
