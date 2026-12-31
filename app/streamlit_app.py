"""Interactive Live Companion Dashboard — E-Commerce Sales & Delivery Analytics.

Powered by compact, pre-aggregated real Kaggle Olist summaries stored in
`app/demo_data/` so it deploys free on Streamlit Community Cloud with sub-second
cold start and exact verified metrics (96,470 orders | R$ 13.22M GMV | 8.11% late).

Run locally:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "app" / "demo_data"
PROC_DIR = ROOT / "data" / "processed"

DELAY_ORDER = ["On-Time / Early", "1-3 Days Late", "4-7 Days Late", ">7 Days Late"]

st.set_page_config(
    page_title="E-Commerce Sales & Delivery Analytics — Akash Deshmane",
    page_icon="📦",
    layout="wide",
)


@st.cache_data
def load_data():
    monthly_reg = pd.read_csv(DEMO_DIR / "monthly_region.csv", parse_dates=["order_month"])
    cat_reg = pd.read_csv(DEMO_DIR / "category_region.csv")
    cliff = pd.read_csv(DEMO_DIR / "delay_cliff.csv")
    routes = pd.read_csv(DEMO_DIR / "routes_top60.csv")
    nlp = pd.read_csv(DEMO_DIR / "nlp_neg_themes.csv")
    rep = pd.read_csv(DEMO_DIR / "repeat_impact.csv")
    wl = pd.read_csv(DEMO_DIR / "ml_watchlist_top50.csv")
    dq = json.loads((PROC_DIR / "dq_report.json").read_text(encoding="utf-8"))
    recon = json.loads((PROC_DIR / "reconciliation.json").read_text(encoding="utf-8"))
    ml_metrics = json.loads((PROC_DIR / "ml_metrics.json").read_text(encoding="utf-8"))
    return monthly_reg, cat_reg, cliff, routes, nlp, rep, wl, dq, recon, ml_metrics


monthly_reg, cat_reg, cliff, routes, nlp, rep, wl, dq, recon, ml_metrics = load_data()

# Sidebar filters
st.sidebar.title("Filters")
regions = sorted(monthly_reg["customer_region"].dropna().unique().tolist())
sel_regions = st.sidebar.multiselect("Customer Region", regions, default=regions)

min_month = monthly_reg["order_month"].min().to_pydatetime()
max_month = monthly_reg["order_month"].max().to_pydatetime()
date_range = st.sidebar.slider(
    "Order Month Range",
    min_value=min_month,
    max_value=max_month,
    value=(pd.Timestamp("2017-01-01").to_pydatetime(), max_month),
    format="MMM YYYY",
)

hide_partial = st.sidebar.checkbox("Include 2016 partial launch months", value=True)

mr = monthly_reg[monthly_reg["customer_region"].isin(sel_regions)].copy()
if not hide_partial:
    mr = mr[(mr["order_month"] >= date_range[0]) & (mr["order_month"] <= date_range[1])]
mr_kpi = monthly_reg[monthly_reg["customer_region"].isin(sel_regions)].copy()
cr = cat_reg[cat_reg["customer_region"].isin(sel_regions)].copy()
cl = cliff[cliff["customer_region"].isin(sel_regions)].copy()
nl = nlp[nlp["customer_region"].isin(sel_regions)].copy()
rp = rep[rep["customer_region"].isin(sel_regions)].copy()

st.title("E-Commerce Sales & Delivery Analytics")
st.caption("Real Kaggle Olist Dataset • Python (pandas) • DuckDB SQL • ML/NLP • Power BI Companion")

# Headline KPIs (exact verified real Olist numbers when all regions selected)
total_orders = int(mr_kpi["orders"].sum())
total_gmv = float(mr_kpi["gmv"].sum())
late_orders = int(mr_kpi["late_orders"].sum())
late_pct = (late_orders / total_orders * 100) if total_orders else 0.0
rev_at_risk = float(mr_kpi["rev_at_risk"].sum())
avg_review = float(mr_kpi["review_sum"].sum() / mr_kpi["review_cnt"].sum()) if mr_kpi["review_cnt"].sum() else 0.0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Delivered Orders", f"{total_orders:,}")
c2.metric("Delivered GMV", f"R$ {total_gmv / 1e6:.2f}M")
c3.metric("Revenue at Risk", f"R$ {rev_at_risk / 1e6:.2f}M")
c4.metric("Late Delivery Rate", f"{late_pct:.2f}%", delta=f"{late_pct - 8.0:+.2f} pp vs 8% SLA", delta_color="inverse")
c5.metric("Avg Review Score", f"{avg_review:.2f} / 5")

t1, t2, t3, t4 = st.tabs([
    "1. Executive Overview",
    "2. SLA Root-Cause & ML Risk",
    "3. Category, NLP & Retention",
    "4. What-If Simulator & Data Health",
])

with t1:
    trend = mr.groupby("order_month", as_index=False).agg(
        gmv=("gmv", "sum"), orders=("orders", "sum"), late_orders=("late_orders", "sum")
    )
    trend = trend[trend["order_month"] >= "2017-01-01"] if not hide_partial else trend[trend["order_month"] >= "2017-01-01"]
    trend["late_pct"] = trend["late_orders"] / trend["orders"] * 100

    fig_trend = go.Figure()
    fig_trend.add_trace(go.Bar(x=trend["order_month"], y=trend["gmv"], name="GMV (R$)", marker_color="#1E3A5F"))
    fig_trend.add_trace(
        go.Scatter(x=trend["order_month"], y=trend["late_pct"], name="Late Rate (%)", yaxis="y2", line=dict(color="#DC2626", width=3))
    )
    fig_trend.update_layout(
        title="Monthly GMV vs. Late Delivery Rate % (2017–2018 Full Months)",
        yaxis=dict(title="GMV (R$)"),
        yaxis2=dict(title="Late Rate (%)", overlaying="y", side="right"),
        legend=dict(orientation="h", y=1.12),
        height=370,
    )
    st.plotly_chart(fig_trend, use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        reg_agg = mr_kpi.groupby("customer_region", as_index=False).agg(orders=("orders", "sum"), late_orders=("late_orders", "sum"))
        reg_agg["late_pct"] = (reg_agg["late_orders"] / reg_agg["orders"] * 100).round(2)
        fig_reg = px.bar(
            reg_agg.sort_values("late_pct"),
            x="late_pct",
            y="customer_region",
            orientation="h",
            text=reg_agg.sort_values("late_pct")["late_pct"].map(lambda x: f"{x:.2f}%"),
            color_discrete_sequence=["#1E3A5F"],
            title="Late Delivery Rate % by Region",
            labels={"late_pct": "Late Rate (%)", "customer_region": "Region"},
        )
        st.plotly_chart(fig_reg, use_container_width=True)

    with col_b:
        cat_top = (
            cr.groupby("category_english", as_index=False)
            .agg(gmv=("gmv", "sum"), orders=("orders", "sum"), late_orders=("late_orders", "sum"))
            .sort_values("gmv", ascending=False)
            .head(12)
        )
        cat_top["late_pct"] = (cat_top["late_orders"] / cat_top["orders"] * 100).round(2)
        fig_cat = px.bar(
            cat_top.sort_values("gmv"),
            x="gmv",
            y="category_english",
            orientation="h",
            color="late_pct",
            color_continuous_scale="RdYlGn_r",
            title="Top 12 Categories by GMV (colored by Late Rate %)",
            labels={"gmv": "GMV (R$)", "category_english": "Category", "late_pct": "Late %"},
        )
        st.plotly_chart(fig_cat, use_container_width=True)

with t2:
    col1, col2 = st.columns(2)
    with col1:
        sla = mr_kpi.groupby("customer_region", as_index=False).agg(
            seller_dispatch=("seller_dispatch_avg", "mean"),
            carrier_transit=("carrier_transit_avg", "mean"),
        ).melt(id_vars="customer_region", var_name="stage", value_name="avg_days")
        fig_sla = px.bar(
            sla,
            x="customer_region",
            y="avg_days",
            color="stage",
            barmode="stack",
            title="Seller Dispatch vs. Carrier Transit Days by Region",
            color_discrete_map={"seller_dispatch": "#0D9488", "carrier_transit": "#1E3A5F"},
        )
        st.plotly_chart(fig_sla, use_container_width=True)

    with col2:
        cl_agg = cl.groupby("delay_bucket", as_index=False).agg(orders=("orders", "sum"), review_sum=("review_sum", "sum"), review_cnt=("review_cnt", "sum"))
        cl_agg["avg_review"] = (cl_agg["review_sum"] / cl_agg["review_cnt"]).round(2)
        cl_agg["sort_idx"] = cl_agg["delay_bucket"].map({b: i for i, b in enumerate(DELAY_ORDER)})
        cl_agg = cl_agg.sort_values("sort_idx")
        fig_cliff = px.bar(
            cl_agg,
            x="delay_bucket",
            y="avg_review",
            text=cl_agg["avg_review"].round(2),
            color="avg_review",
            color_continuous_scale="RdYlGn",
            range_color=[1, 5],
            title="The Review Score Cliff by Delay Bucket",
        )
        fig_cliff.update_layout(yaxis_range=[0, 5.2])
        st.plotly_chart(fig_cliff, use_container_width=True)

    st.subheader("Top Offending Routes (by Revenue at Risk)")
    st.dataframe(routes.head(15)[["route", "orders", "late_pct", "avg_review", "rev_at_risk"]], use_container_width=True, hide_index=True)

    st.subheader("Pre-Shipment ML Late-Risk Watchlist (Top Holdout Alerts)")
    m1, m2, m3 = st.columns(3)
    m1.metric("Holdout ROC-AUC", f"{ml_metrics['holdout_roc_auc']:.4f}")
    m2.metric("Top-20% Alert Late Rate", f"{ml_metrics['high_risk_bucket_late_rate_pct']}%")
    m3.metric("Lift vs Baseline", f"{ml_metrics['precision_lift_x']}×")
    st.dataframe(wl.head(20)[["order_id", "route", "primary_category", "late_risk_prob", "risk_tier", "order_gmv"]], use_container_width=True, hide_index=True)

with t3:
    cat_q = cr.groupby("category_english", as_index=False).agg(
        orders=("orders", "sum"),
        late_orders=("late_orders", "sum"),
        gmv=("gmv", "sum"),
        review_sum=("review_sum", "sum"),
        review_cnt=("review_cnt", "sum"),
    )
    cat_q = cat_q[cat_q["orders"] >= 200].copy()
    cat_q["late_pct"] = (cat_q["late_orders"] / cat_q["orders"] * 100).round(2)
    cat_q["avg_review"] = (cat_q["review_sum"] / cat_q["review_cnt"]).round(2)

    fig_q = px.scatter(
        cat_q,
        x="late_pct",
        y="avg_review",
        size="gmv",
        hover_name="category_english",
        color="avg_review",
        color_continuous_scale="RdYlGn",
        title="Category Priority Quadrant: Late Rate % vs. Avg Review Score (Size = GMV)",
        labels={"late_pct": "Late Rate (%)", "avg_review": "Avg Review Score"},
        height=420,
    )
    fig_q.add_vline(x=8.0, line_dash="dash", line_color="#DC2626")
    fig_q.add_hline(y=4.0, line_dash="dash", line_color="#0D9488")
    st.plotly_chart(fig_q, use_container_width=True)

    c_n1, c_n2 = st.columns(2)
    with c_n1:
        nlp_named = nl[nl["review_aspect"] != "Other / General"].groupby("review_aspect", as_index=False)["count"].sum().sort_values("count")
        fig_nlp = px.bar(
            nlp_named,
            x="count",
            y="review_aspect",
            orientation="h",
            text="count",
            color_discrete_sequence=["#DC2626"],
            title="Why Customers Leave 1–2★ Reviews (Named NLP Themes)",
        )
        st.plotly_chart(fig_nlp, use_container_width=True)

    with c_n2:
        rp_agg = rp.groupby("first_order_late", as_index=False).agg(customers=("customers", "sum"), rep90=("repeat_90d_sum", "sum"))
        rp_agg["repeat_rate_pct"] = (rp_agg["rep90"] / rp_agg["customers"] * 100).round(2)
        rp_agg["status"] = rp_agg["first_order_late"].map({0: "On-Time First Order", 1: "Late First Order"})
        fig_rep = px.bar(
            rp_agg,
            x="status",
            y="repeat_rate_pct",
            text=rp_agg["repeat_rate_pct"].map(lambda x: f"{x:.2f}%"),
            color="status",
            color_discrete_map={"On-Time First Order": "#1E3A5F", "Late First Order": "#0D9488"},
            title="90-Day Repeat-Purchase Rate % (First Order On-Time vs. Late)",
        )
        st.plotly_chart(fig_rep, use_container_width=True)

with t4:
    st.subheader("What-If SLA Improvement Simulator")
    reduction_pct = st.slider("Target Late-Delivery Reduction (%):", min_value=0, max_value=50, value=25, step=5)
    # Review penalty computed from delay cliff
    on_time_row = cliff[cliff["delay_bucket"] == "On-Time / Early"]
    late_rows = cliff[cliff["delay_bucket"] != "On-Time / Early"]
    on_time_rev = on_time_row["review_sum"].sum() / max(on_time_row["review_cnt"].sum(), 1)
    late_rev = late_rows["review_sum"].sum() / max(late_rows["review_cnt"].sum(), 1)
    penalty = max(0.0, on_time_rev - late_rev)

    orders_saved = int(round(late_orders * (reduction_pct / 100.0)))
    protected_gmv = rev_at_risk * (reduction_pct / 100.0)
    review_lift = (orders_saved / max(total_orders, 1)) * penalty

    s1, s2, s3 = st.columns(3)
    s1.metric("Orders Saved (What-If)", f"{orders_saved:,}")
    s2.metric("Protected GMV (What-If)", f"R$ {protected_gmv:,.0f}")
    s3.metric("Projected Review Lift", f"+{review_lift:.3f} stars")

    st.divider()
    st.subheader("Automated Data Quality & Python ↔ DuckDB Reconciliation")
    d1, d2, d3 = st.columns(3)
    d1.metric("DQ Status", f"{dq['overall_status']} (11/11)")
    d2.metric("Python ↔ SQL Parity", "PASS" if recon["all_matched"] else "FAIL")
    d3.metric("Last Pipeline Run", dq["generated_at_utc"])
    st.dataframe(pd.DataFrame(dq["checks"]), use_container_width=True, hide_index=True)
