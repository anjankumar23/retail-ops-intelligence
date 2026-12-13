"""Generate deterministic, clearly synthetic e-commerce operational data.

The generated tables intentionally resemble the public Olist dataset schema so
that the same pipeline can process the sample data and downloaded Olist CSVs.
"""
from __future__ import annotations

from pathlib import Path
import argparse

import numpy as np
import pandas as pd


CATEGORIES = [
    "electronics", "fashion", "home_decor", "beauty", "sports",
    "books", "toys", "kitchen", "footwear", "accessories",
    "furniture", "personal_care",
]
STATES = ["MH", "KA", "DL", "TN", "TS", "UP", "GJ", "WB", "RJ", "KL"]
CITIES = {
    "MH": ["Mumbai", "Pune", "Nagpur"], "KA": ["Bengaluru", "Mysuru"],
    "DL": ["New Delhi"], "TN": ["Chennai", "Coimbatore"],
    "TS": ["Hyderabad", "Warangal"], "UP": ["Lucknow", "Noida", "Kanpur"],
    "GJ": ["Ahmedabad", "Surat"], "WB": ["Kolkata"],
    "RJ": ["Jaipur", "Jodhpur"], "KL": ["Kochi", "Thiruvananthapuram"],
}


def generate_sample_data(output_dir: Path, n_orders: int = 4500, seed: int = 42) -> None:
    """Write Olist-shaped synthetic CSV files to ``output_dir``."""
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    n_sellers, n_products = 95, 120
    repeat_order_count = (int(n_orders * 0.12) // 2) * 2
    repeat_customer_count = repeat_order_count // 2
    one_time_order_count = n_orders - repeat_order_count
    n_customers = one_time_order_count + repeat_customer_count
    seller_ids = [f"S{idx:04d}" for idx in range(1, n_sellers + 1)]
    product_ids = [f"P{idx:05d}" for idx in range(1, n_products + 1)]
    unique_customers = [f"U{idx:05d}" for idx in range(1, n_customers + 1)]

    seller_states = rng.choice(STATES, size=n_sellers)
    seller_risk = rng.beta(2.0, 8.0, size=n_sellers)
    sellers = pd.DataFrame({
        "seller_id": seller_ids,
        "seller_city": [rng.choice(CITIES[s]) for s in seller_states],
        "seller_state": seller_states,
    })
    seller_risk_map = dict(zip(seller_ids, seller_risk))

    product_categories = rng.choice(
        CATEGORIES, size=n_products,
        p=[.14, .15, .10, .08, .07, .06, .08, .08, .08, .06, .05, .05],
    )
    products = pd.DataFrame({
        "product_id": product_ids,
        "product_category_name": product_categories,
        "product_weight_g": rng.integers(100, 12000, size=n_products),
        "product_length_cm": rng.integers(8, 100, size=n_products),
        "product_height_cm": rng.integers(3, 80, size=n_products),
        "product_width_cm": rng.integers(5, 90, size=n_products),
    })
    missing_product_idx = rng.choice(products.index, size=4, replace=False)
    products.loc[missing_product_idx, "product_category_name"] = np.nan
    translations = pd.DataFrame({
        "product_category_name": CATEGORIES,
        "product_category_name_english": [c.replace("_", " ").title() for c in CATEGORIES],
    })

    customers = []
    one_time_ids = unique_customers[:one_time_order_count]
    repeat_ids = unique_customers[one_time_order_count:]
    sampled_unique = np.array(one_time_ids + [uid for uid in repeat_ids for _ in range(2)])
    rng.shuffle(sampled_unique)
    customer_profile = {}
    for uid in unique_customers:
        state = rng.choice(STATES)
        customer_profile[uid] = (state, rng.choice(CITIES[state]))

    orders_rows, items_rows, payments_rows, reviews_rows = [], [], [], []
    order_ids = [f"ORD{idx:06d}" for idx in range(1, n_orders + 1)]
    start = pd.Timestamp("2025-01-01")
    end = pd.Timestamp("2026-11-30 23:59:59")
    total_seconds = int((end - start).total_seconds())
    purchase_offsets = rng.integers(0, total_seconds, size=n_orders)

    category_price = {
        "electronics": 3200, "fashion": 950, "home_decor": 1800,
        "beauty": 650, "sports": 1400, "books": 420, "toys": 800,
        "kitchen": 1100, "footwear": 1700, "accessories": 700,
        "furniture": 6200, "personal_care": 500,
    }

    for i, order_id in enumerate(order_ids):
        customer_id = f"C{i + 1:06d}"
        uid = sampled_unique[i]
        cust_state, cust_city = customer_profile[uid]
        customers.append({
            "customer_id": customer_id,
            "customer_unique_id": uid,
            "customer_city": cust_city,
            "customer_state": cust_state,
        })

        purchase = start + pd.to_timedelta(int(purchase_offsets[i]), unit="s")
        status_draw = rng.random()
        if status_draw < 0.945:
            status = "delivered"
        elif status_draw < 0.970:
            status = "canceled"
        elif status_draw < 0.987:
            status = "shipped"
        else:
            status = "processing"

        approved = purchase + pd.Timedelta(hours=int(rng.integers(1, 36)))
        estimate = purchase + pd.Timedelta(days=int(rng.integers(5, 12)))
        carrier = pd.NaT
        delivered = pd.NaT

        n_items = int(rng.choice([1, 2, 3], p=[.73, .22, .05]))
        order_line_prices, order_line_freight, order_sellers = [], [], []
        for item_no in range(1, n_items + 1):
            product_idx = int(rng.integers(0, n_products))
            product_id = product_ids[product_idx]
            category = product_categories[product_idx]
            category_key = category if isinstance(category, str) and category else "fashion"
            seller_idx = int(rng.integers(0, n_sellers))
            seller_id = seller_ids[seller_idx]
            base_price = category_price[category_key]
            price = round(float(rng.lognormal(np.log(base_price), 0.52)), 2)
            freight = round(float(max(15, rng.normal(65 + price * 0.012, 22))), 2)
            shipping_limit = purchase + pd.Timedelta(days=int(rng.integers(1, 4)))
            items_rows.append({
                "order_id": order_id,
                "order_item_id": item_no,
                "product_id": product_id,
                "seller_id": seller_id,
                "shipping_limit_date": shipping_limit,
                "price": price,
                "freight_value": freight,
            })
            order_line_prices.append(price)
            order_line_freight.append(freight)
            order_sellers.append(seller_id)

        item_total = float(sum(order_line_prices))
        freight_total = float(sum(order_line_freight))
        payment_total = round(item_total + freight_total, 2)
        payment_type = rng.choice(
            ["credit_card", "upi", "debit_card", "net_banking", "cash_on_delivery"],
            p=[.39, .31, .13, .09, .08],
        )
        if rng.random() < 0.08:
            first = round(payment_total * float(rng.uniform(.25, .65)), 2)
            payments_rows.append({
                "order_id": order_id, "payment_sequential": 1,
                "payment_type": payment_type,
                "payment_installments": int(rng.integers(1, 5)),
                "payment_value": first,
            })
            payments_rows.append({
                "order_id": order_id, "payment_sequential": 2,
                "payment_type": "wallet", "payment_installments": 1,
                "payment_value": round(payment_total - first, 2),
            })
        else:
            payments_rows.append({
                "order_id": order_id, "payment_sequential": 1,
                "payment_type": payment_type,
                "payment_installments": int(rng.integers(1, 7)) if payment_type == "credit_card" else 1,
                "payment_value": payment_total,
            })

        if status == "delivered":
            seller_risk_avg = float(np.mean([seller_risk_map[s] for s in order_sellers]))
            remote_penalty = 1.8 if cust_state in {"UP", "RJ", "WB", "KL"} else 0.0
            delay_noise = int(rng.normal(0, 2.6))
            delivery_duration = max(2, int(3 + seller_risk_avg * 12 + remote_penalty + delay_noise))
            carrier = purchase + pd.Timedelta(days=max(1, delivery_duration // 4))
            delivered = purchase + pd.Timedelta(days=delivery_duration)
            delivery_delay = (delivered - estimate).days
            rating = int(np.clip(round(rng.normal(4.55 - max(delivery_delay, 0) * 0.23, 0.85)), 1, 5))
            if rng.random() > 0.79:
                reviews_rows.append({
                    "review_id": f"REV{i + 1:06d}",
                    "order_id": order_id,
                    "review_score": rating,
                    "review_comment_message": "Synthetic sample review",
                })
        elif status == "shipped":
            carrier = purchase + pd.Timedelta(days=int(rng.integers(1, 4)))

        orders_rows.append({
            "order_id": order_id,
            "customer_id": customer_id,
            "order_status": status,
            "order_purchase_timestamp": purchase,
            "order_approved_at": approved,
            "order_delivered_carrier_date": carrier,
            "order_delivered_customer_date": delivered,
            "order_estimated_delivery_date": estimate,
        })

    customers_df = pd.DataFrame(customers).drop_duplicates("customer_id")
    if len(customers_df) > 20:
        customers_df.loc[rng.choice(customers_df.index, 8, replace=False), "customer_city"] = np.nan

    frames = {
        "orders": pd.DataFrame(orders_rows),
        "customers": customers_df,
        "order_items": pd.DataFrame(items_rows),
        "order_payments": pd.DataFrame(payments_rows),
        "order_reviews": pd.DataFrame(reviews_rows),
        "products": products,
        "sellers": sellers,
        "product_category_name_translation": translations,
    }
    for name, frame in frames.items():
        frame.to_csv(output_dir / f"{name}.csv", index=False)

    print(f"Generated {n_orders:,} synthetic orders in: {output_dir.resolve()}")
    print("Reminder: these records are synthetic and must not be represented as real company data.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", type=Path,
        default=Path(__file__).resolve().parents[1] / "data" / "sample",
    )
    parser.add_argument("--orders", type=int, default=4500)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate_sample_data(args.output_dir, args.orders, args.seed)


if __name__ == "__main__":
    main()
