"""
Work-Order KPI Dashboard: prebuilt gaming-PC assembly
Tracks throughput, cycle time, on-time delivery, first-pass yield, WIP and the bottleneck stage.
Run:  streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from generate_data import STAGE_COLS, STAGE_NAMES, generate

st.set_page_config(page_title="Work-Order KPI Dashboard", page_icon="🏭", layout="wide")

ACCENT = "#1f77b4"
HOT = "#d62728"


# ---------- data ----------
@st.cache_data
def load_data():
    df, now = generate()
    df["status"] = df["shipped_at"].notna().map({True: "Shipped", False: "In Progress"})
    # hours spent in each stage
    for prev, curr, name in zip(STAGE_COLS[:-1], STAGE_COLS[1:], STAGE_NAMES):
        df[f"{name}_hrs"] = (df[curr] - df[prev]).dt.total_seconds() / 3600
    df["cycle_days"] = (df["shipped_at"] - df["ordered_at"]).dt.total_seconds() / 86400
    df["on_time"] = df["shipped_at"] <= df["due_at"]

    def current_step(r):
        for col, name in zip(STAGE_COLS[1:], STAGE_NAMES):
            if pd.isna(r[col]):
                return name
        return "Shipped"

    df["current_step"] = df.apply(current_step, axis=1)
    return df, now


df_all, NOW = load_data()

# ---------- sidebar filters ----------
st.sidebar.header("Filters")
min_d, max_d = df_all["ordered_at"].min().date(), df_all["ordered_at"].max().date()
date_range = st.sidebar.date_input("Order date", (min_d, max_d), min_value=min_d, max_value=max_d)
lines = st.sidebar.multiselect("Line", sorted(df_all["line"].unique()), default=sorted(df_all["line"].unique()))
products = st.sidebar.multiselect("Product", sorted(df_all["product"].unique()),
                                  default=sorted(df_all["product"].unique()))
st.sidebar.caption(f"Data snapshot: {NOW:%b %d, %Y %H:%M}  \nSynthetic data for demonstration.")

start, end = (date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (min_d, max_d))
df = df_all[
    (df_all["ordered_at"].dt.date >= start) & (df_all["ordered_at"].dt.date <= end)
    & df_all["line"].isin(lines) & df_all["product"].isin(products)
]
if df.empty:
    st.warning("No orders match these filters.")
    st.stop()

shipped = df[df["status"] == "Shipped"]
wip = df[df["status"] == "In Progress"]
tested = df[df["test_result"].notna()]

# ---------- KPIs ----------
stage_avg = shipped[[f"{s}_hrs" for s in STAGE_NAMES]].mean()
stage_avg.index = STAGE_NAMES
bottleneck = stage_avg.idxmax()

days_span = max((shipped["shipped_at"].max() - shipped["shipped_at"].min()).days, 1) if len(shipped) else 1
throughput = len(shipped) / days_span
avg_cycle = shipped["cycle_days"].mean()
on_time = shipped["on_time"].mean() * 100 if len(shipped) else 0
fpy = (tested["test_result"] == "Pass").mean() * 100 if len(tested) else 0


def last_vs_prev(frame, col, fn):
    """Compare the last 7 days with the 7 days before (by ship date)."""
    last = frame[frame["shipped_at"] > NOW - pd.Timedelta(days=7)]
    prev = frame[(frame["shipped_at"] <= NOW - pd.Timedelta(days=7)) & (frame["shipped_at"] > NOW - pd.Timedelta(days=14))]
    if last.empty or prev.empty:
        return None
    return fn(last[col]) - fn(prev[col])


st.title("🏭 Work-Order KPI Dashboard")
st.caption("Prebuilt gaming-PC assembly · Ordered → Kitted → Assembled → Tested → Packed → Shipped")

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Throughput", f"{throughput:.1f} /day", help="Orders shipped per day")
d_cycle = last_vs_prev(shipped, "cycle_days", pd.Series.mean)
k2.metric("Avg cycle time", f"{avg_cycle:.1f} days",
          None if d_cycle is None else f"{round(d_cycle, 1) + 0.0:+.1f} d vs prior wk", delta_color="inverse")
d_ot = last_vs_prev(shipped, "on_time", lambda s: s.mean() * 100)
k3.metric("On-time delivery", f"{on_time:.0f}%", None if d_ot is None else f"{d_ot:+.0f} pts vs prior wk")
k4.metric("First-pass yield", f"{fpy:.0f}%", help="Share of units that pass test on the first try")
k5.metric("Current WIP", f"{len(wip)} orders")
k6.metric("Bottleneck", bottleneck, f"{stage_avg.max():.1f} hrs avg", delta_color="off")

tab1, tab2, tab3, tab4 = st.tabs(["📈 Overview", "🔀 Flow & Bottleneck", "✅ Quality", "📋 Orders"])

# ---------- Overview ----------
with tab1:
    c1, c2 = st.columns(2)
    daily = shipped.set_index("shipped_at").resample("D").size().rename("shipped").to_frame()
    daily["7-day avg"] = daily["shipped"].rolling(7, min_periods=1).mean()
    fig = go.Figure()
    fig.add_bar(x=daily.index, y=daily["shipped"], name="Shipped", marker_color="#aec7e8")
    fig.add_scatter(x=daily.index, y=daily["7-day avg"], name="7-day avg", line=dict(color=ACCENT, width=3))
    fig.update_layout(title="Daily throughput", height=360, margin=dict(t=50, b=10), legend=dict(orientation="h"))
    c1.plotly_chart(fig, width="stretch")

    weekly = shipped.set_index("shipped_at").resample("W")["on_time"].mean().mul(100).rename("On-time %").reset_index()
    fig = px.line(weekly, x="shipped_at", y="On-time %", markers=True, title="On-time delivery by week")
    fig.add_hline(y=95, line_dash="dash", line_color="gray", annotation_text="95% target")
    fig.update_layout(height=360, margin=dict(t=50, b=10), yaxis_range=[0, 105], xaxis_title=None)
    c2.plotly_chart(fig, width="stretch")

    by_line = shipped.groupby("line").agg(
        shipped=("order_id", "count"), avg_cycle_days=("cycle_days", "mean"),
        on_time_pct=("on_time", lambda s: s.mean() * 100)).round(1)
    by_line = by_line.join(tested.groupby("line")["test_result"].apply(lambda s: (s == "Pass").mean() * 100)
                           .round(1).rename("fpy_pct"))
    st.subheader("Line comparison")
    st.dataframe(by_line, width="stretch")

# ---------- Flow & Bottleneck ----------
with tab2:
    c1, c2 = st.columns(2)
    colors = [HOT if s == bottleneck else ACCENT for s in STAGE_NAMES]
    fig = go.Figure(go.Bar(x=STAGE_NAMES, y=stage_avg.values, marker_color=colors,
                           text=[f"{v:.1f} h" for v in stage_avg.values], textposition="outside"))
    fig.update_layout(title="Average hours per stage (bottleneck in red)", height=380,
                      margin=dict(t=50, b=10), yaxis_title="Hours")
    c1.plotly_chart(fig, width="stretch")

    wip_counts = wip["current_step"].value_counts().reindex(STAGE_NAMES, fill_value=0)
    fig = go.Figure(go.Bar(x=STAGE_NAMES, y=wip_counts.values,
                           marker_color=[HOT if s == wip_counts.idxmax() else ACCENT for s in STAGE_NAMES],
                           text=wip_counts.values, textposition="outside"))
    fig.update_layout(title="Work in progress: orders waiting at each stage", height=380,
                      margin=dict(t=50, b=10), yaxis_title="Orders")
    c2.plotly_chart(fig, width="stretch")

    c3, c4 = st.columns(2)
    fig = px.histogram(shipped, x="cycle_days", nbins=30, title="Cycle time distribution",
                       color_discrete_sequence=[ACCENT])
    fig.add_vline(x=avg_cycle, line_dash="dash", annotation_text=f"avg {avg_cycle:.1f} d")
    fig.update_layout(height=340, margin=dict(t=50, b=10), xaxis_title="Days from order to ship")
    c3.plotly_chart(fig, width="stretch")

    with c4:
        st.markdown("#### Little's Law check")
        st.caption("WIP ≈ Throughput × Cycle time. If they match, the line is in steady state.")
        predicted = throughput * avg_cycle
        a, b = st.columns(2)
        a.metric("Predicted WIP", f"{predicted:.0f}")
        b.metric("Actual WIP", f"{len(wip)}")
        st.markdown(
            f"**Insight:** {bottleneck} takes **{stage_avg.max():.1f} h** on average, "
            f"{stage_avg.max() / stage_avg.drop(bottleneck).mean():.1f}× the average of the other stages"
            + (", and holds the most waiting orders" if wip_counts.idxmax() == bottleneck else "")
            + f". Adding capacity or cutting rework at {bottleneck} is the biggest lever on cycle time."
        )

# ---------- Quality ----------
with tab3:
    c1, c2 = st.columns(2)
    q = tested.groupby("line")["test_result"].apply(lambda s: (s == "Pass").mean() * 100).reset_index(name="FPY %")
    fig = px.bar(q, x="line", y="FPY %", text_auto=".0f", title="First-pass yield by line",
                 color_discrete_sequence=[ACCENT])
    fig.update_layout(height=360, margin=dict(t=50, b=10), yaxis_range=[0, 105], xaxis_title=None)
    c1.plotly_chart(fig, width="stretch")

    rw = tested[tested["rework_hours"] > 0].groupby("product")["rework_hours"].sum().reset_index()
    fig = px.bar(rw, x="product", y="rework_hours", text_auto=".0f", title="Total rework hours by product",
                 color_discrete_sequence=[HOT])
    fig.update_layout(height=360, margin=dict(t=50, b=10), xaxis_title=None, yaxis_title="Hours")
    c2.plotly_chart(fig, width="stretch")

    sh = tested.dropna(subset=["assembly_shift"]).groupby("assembly_shift")["test_result"] \
        .apply(lambda s: (s == "Pass").mean() * 100).reindex(["Day", "Swing", "Night"]).round(1)
    st.markdown("**First-pass yield by assembly shift:** " + " · ".join(f"{k} {v:.0f}%" for k, v in sh.dropna().items()))

# ---------- Orders ----------
with tab4:
    risk = wip.copy()
    risk["hours_to_due"] = ((risk["due_at"] - NOW).dt.total_seconds() / 3600).round(1)
    risk = risk[risk["hours_to_due"] < 24].sort_values("hours_to_due")
    risk["flag"] = risk["hours_to_due"].apply(lambda h: "🔴 Past due" if h < 0 else "🟠 Due < 24h")
    st.subheader(f"At-risk orders ({len(risk)})")
    st.dataframe(risk[["flag", "order_id", "product", "line", "current_step", "ordered_at", "due_at", "hours_to_due"]],
                 width="stretch", hide_index=True)

    st.subheader("All orders")
    show = df[["order_id", "product", "line", "status", "current_step", "ordered_at", "shipped_at",
               "due_at", "cycle_days", "on_time", "test_result"]]
    st.dataframe(show, width="stretch", hide_index=True)
    st.download_button("Download CSV", show.to_csv(index=False), "work_orders.csv", "text/csv")
