"""Interactive Streamlit dashboard for retail operations analytics."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / "data" / "processed"

st.set_page_config(page_title="Retail Operations Intelligence", page_icon="📦", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    path = PROCESSED / "orders_analytics.csv"
    if not path.exists():
        return pd.DataFrame()
    frame = pd.read_csv(path, parse_dates=["order_purchase_timestamp"])
    for column in ["is_delivered", "is_late", "is_repeat_customer", "is_low_review"]:
        frame[column] = frame[column].astype(str).str.lower().eq("true")
    return frame


def pct(value: float) -> str:
    return f"{value:.1%}" if pd.notna(value) else "—"


df = load_data()
st.title("📦 Retail Operations & Customer Experience Intelligence")
st.caption("An end-to-end analytics project for delivery reliability, seller performance, revenue and customer experience.")

if df.empty:
    st.warning("Processed data was not found. From the project root, run `python run_pipeline.py --source sample`, then refresh this page.")
    st.stop()

with st.sidebar:
    st.header("Dashboard filters")
    min_date = df["order_purchase_timestamp"].min().date()
    max_date = df["order_purchase_timestamp"].max().date()
    date_range = st.date_input("Purchase date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
    category_values = ["All"] + sorted(df["primary_category"].dropna().astype(str).unique().tolist())
    chosen_category = st.selectbox("Product category", category_values)
    state_values = ["All"] + sorted(df["customer_state"].dropna().astype(str).unique().tolist())
    chosen_state = st.selectbox("Customer state / region", state_values)
    status_values = ["All"] + sorted(df["order_status"].dropna().astype(str).unique().tolist())
    chosen_status = st.selectbox("Order status", status_values)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range

filtered = df[df["order_purchase_timestamp"].dt.date.between(start_date, end_date)].copy()
if chosen_category != "All":
    filtered = filtered[filtered["primary_category"].eq(chosen_category)]
if chosen_state != "All":
    filtered = filtered[filtered["customer_state"].eq(chosen_state)]
if chosen_status != "All":
    filtered = filtered[filtered["order_status"].eq(chosen_status)]

delivered = filtered[filtered["is_delivered"]].copy()
order_count = filtered["order_id"].nunique()
revenue = filtered["item_revenue"].sum()
aov = filtered.loc[filtered["item_revenue"].gt(0), "item_revenue"].mean()
late_rate = delivered["is_late"].mean() if not delivered.empty else float("nan")
avg_delivery = delivered["delivery_days"].mean() if not delivered.empty else float("nan")
review_avg = delivered["review_score"].mean() if not delivered.empty else float("nan")

st.caption(f"Showing {order_count:,} orders from {start_date:%d %b %Y} to {end_date:%d %b %Y}.")
metric_cols = st.columns(5)
metric_cols[0].metric("Orders", f"{order_count:,}")
metric_cols[1].metric("Item revenue", f"{revenue:,.0f}", help="Sum of item prices; excludes freight. Currency follows the selected dataset.")
metric_cols[2].metric("Average order value", f"{aov:,.0f}" if pd.notna(aov) else "—")
metric_cols[3].metric("Late delivery rate", pct(late_rate))
metric_cols[4].metric("Average review", f"{review_avg:.2f}/5" if pd.notna(review_avg) else "—")

st.divider()
overview_tab, delivery_tab, seller_tab, customer_tab = st.tabs([
    "Executive overview", "Delivery experience", "Seller & category", "Customer insights"
])

with overview_tab:
    left, right = st.columns(2)
    with left:
        monthly = filtered.groupby("purchase_month", as_index=False).agg(
            item_revenue=("item_revenue", "sum"), orders=("order_id", "nunique")
        ).sort_values("purchase_month")
        fig = px.line(monthly, x="purchase_month", y="item_revenue", markers=True,
                      title="Monthly item revenue", labels={"purchase_month": "Month", "item_revenue": "Item revenue"})
        st.plotly_chart(fig, use_container_width=True)
    with right:
        status = filtered.groupby("order_status", as_index=False).agg(orders=("order_id", "nunique"))
        fig = px.pie(status, names="order_status", values="orders", hole=.45, title="Order status mix")
        st.plotly_chart(fig, use_container_width=True)
    st.subheader("Performance snapshot")
    summary = pd.DataFrame({
        "Metric": ["Delivered orders", "Late orders", "Average delivery days", "Repeat-customer order share", "Orders with a review"],
        "Value": [
            f"{len(delivered):,}",
            f"{int(delivered['is_late'].sum()):,}",
            f"{avg_delivery:.1f} days" if pd.notna(avg_delivery) else "—",
            pct(filtered["is_repeat_customer"].mean()),
            f"{filtered['review_score'].notna().sum():,}",
        ],
    })
    st.dataframe(summary, hide_index=True, use_container_width=True)

with delivery_tab:
    if delivered.empty:
        st.info("No delivered orders exist for the selected filters.")
    else:
        left, right = st.columns(2)
        with left:
            buckets = delivered.groupby("delivery_bucket", as_index=False).agg(orders=("order_id", "nunique"))
            fig = px.bar(buckets, x="delivery_bucket", y="orders", title="Delivery timeliness distribution",
                         labels={"delivery_bucket": "Delivery status", "orders": "Orders"})
            st.plotly_chart(fig, use_container_width=True)
        with right:
            review_delay = delivered.dropna(subset=["review_score", "delay_days"]).copy()
            review_delay["delay_band"] = pd.cut(
                review_delay["delay_days"], bins=[-1000, 0, 3, 7, 1000],
                labels=["On time / early", "1–3 days late", "4–7 days late", "8+ days late"]
            )
            delay_review = review_delay.groupby("delay_band", observed=False, as_index=False).agg(
                avg_review=("review_score", "mean"), orders=("order_id", "nunique")
            )
            fig = px.bar(delay_review, x="delay_band", y="avg_review", title="Average review by delivery delay",
                         hover_data=["orders"], labels={"delay_band": "Delivery delay", "avg_review": "Average review"},
                         range_y=[0, 5])
            st.plotly_chart(fig, use_container_width=True)
        state_perf = delivered.groupby("customer_state", as_index=False).agg(
            delivered_orders=("order_id", "nunique"), late_orders=("is_late", "sum"),
            avg_delivery_days=("delivery_days", "mean")
        )
        state_perf["late_rate"] = state_perf["late_orders"] / state_perf["delivered_orders"]
        state_perf = state_perf.sort_values("late_rate", ascending=False)
        fig = px.bar(state_perf, x="customer_state", y="late_rate", color="delivered_orders",
                     title="Late-delivery rate by customer region",
                     labels={"customer_state": "Customer region", "late_rate": "Late-delivery rate", "delivered_orders": "Delivered orders"})
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(state_perf.rename(columns={"customer_state": "Region", "delivered_orders": "Delivered orders",
                                                "late_orders": "Late orders", "avg_delivery_days": "Avg delivery days",
                                                "late_rate": "Late rate"}), hide_index=True, use_container_width=True)

with seller_tab:
    if delivered.empty:
        st.info("No delivered orders exist for the selected filters.")
    else:
        seller_perf = delivered.groupby(["primary_seller_id", "primary_seller_state"], as_index=False).agg(
            delivered_orders=("order_id", "nunique"), item_revenue=("item_revenue", "sum"),
            late_orders=("is_late", "sum"), avg_review_score=("review_score", "mean")
        )
        seller_perf["late_delivery_rate"] = seller_perf["late_orders"] / seller_perf["delivered_orders"]
        seller_perf = seller_perf[seller_perf["delivered_orders"] >= 5].sort_values("late_delivery_rate", ascending=False)
        category_perf = delivered.groupby("primary_category", as_index=False).agg(
            delivered_orders=("order_id", "nunique"), item_revenue=("item_revenue", "sum"),
            avg_review_score=("review_score", "mean"), low_review_orders=("is_low_review", "sum")
        )
        category_perf["low_review_rate"] = category_perf["low_review_orders"] / category_perf["delivered_orders"]
        left, right = st.columns(2)
        with left:
            fig = px.bar(seller_perf.head(12), x="primary_seller_id", y="late_delivery_rate",
                         hover_data=["delivered_orders", "avg_review_score"], title="Sellers with highest late-delivery rate (5+ orders)",
                         labels={"primary_seller_id": "Seller", "late_delivery_rate": "Late-delivery rate"})
            st.plotly_chart(fig, use_container_width=True)
        with right:
            fig = px.bar(category_perf.sort_values("item_revenue", ascending=False), x="primary_category", y="item_revenue",
                         title="Item revenue by category", labels={"primary_category": "Category", "item_revenue": "Item revenue"})
            fig.update_xaxes(tickangle=-30)
            st.plotly_chart(fig, use_container_width=True)
        st.subheader("Seller scorecard")
        st.dataframe(seller_perf, hide_index=True, use_container_width=True)
        st.subheader("Category scorecard")
        st.dataframe(category_perf.sort_values("low_review_rate", ascending=False), hide_index=True, use_container_width=True)

with customer_tab:
    segment = filtered.groupby("customer_unique_id", as_index=False).agg(
        orders=("order_id", "nunique"), item_revenue=("item_revenue", "sum")
    )
    segment["segment"] = segment["orders"].map(lambda n: "Loyal (3+)" if n >= 3 else ("Repeat (2)" if n == 2 else "One-time"))
    left, right = st.columns(2)
    with left:
        segment_mix = segment.groupby("segment", as_index=False).agg(customers=("customer_unique_id", "nunique"))
        fig = px.pie(segment_mix, names="segment", values="customers", hole=.45, title="Customer segment mix")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        top_customers = segment.sort_values("item_revenue", ascending=False).head(10)
        fig = px.bar(top_customers, x="customer_unique_id", y="item_revenue", title="Top 10 customers by item revenue",
                     labels={"customer_unique_id": "Customer key", "item_revenue": "Item revenue"})
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Customer IDs are anonymised keys. Repeat behaviour is measured only within the selected date/filter window.")

st.divider()
with st.expander("Definitions and caveats"):
    st.markdown("""
    - **Item revenue:** sum of item prices; freight is reported separately. It is not profit or contribution margin.
    - **Late delivery:** delivered timestamp is later than the estimated delivery timestamp. Undelivered orders are excluded from the late-rate denominator.
    - **Low review:** review score of 1 or 2. Missing reviews are not treated as low reviews.
    - **Repeat customer:** a customer key with more than one order in the selected data window.
    - The included sample data is synthetic. Olist is historical public data; its dates should not be described as current company performance.
    - The analysis identifies associations and investigation priorities; it does not establish that delivery delays alone cause low ratings.
    """)

st.caption("Built with Python, Pandas, SQLite, SQL, Plotly and Streamlit.")
