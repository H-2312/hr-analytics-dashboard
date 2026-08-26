
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
except ImportError:
    st_autorefresh = None

st.set_page_config(
    page_title="HR Analytics | Executive Workforce Insights",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------
# Styling
# -----------------------------
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #f7e7f5 0%, #f3eefb 55%, #eaf6ff 100%);
    }
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 2rem;
        max-width: 1500px;
    }
    .hero {
        background: linear-gradient(90deg, #ead0e7, #e6d8f5, #dceffc);
        border: 1px solid #c5a9d7;
        border-radius: 18px;
        padding: 18px 24px;
        margin-bottom: 14px;
        box-shadow: 0 6px 18px rgba(75, 45, 95, .10);
    }
    .hero h1 {
        margin: 0;
        font-size: 30px;
        color: #35243d;
        letter-spacing: .2px;
    }
    .hero p {
        margin: 5px 0 0 0;
        color: #5d5262;
        font-size: 14px;
    }
    .kpi {
        border-radius: 16px;
        padding: 15px 18px;
        background: rgba(255,255,255,.82);
        border: 2px solid #b7d8f2;
        box-shadow: 0 5px 14px rgba(44, 67, 88, .10);
        min-height: 104px;
    }
    .kpi.pink { border-color: #e3b9d8; }
    .kpi.blue { border-color: #9fd4f3; }
    .kpi.green { border-color: #b7decf; }
    .kpi.gold { border-color: #e6d1a6; }
    .kpi .value {
        font-size: 27px;
        font-weight: 800;
        color: #2f3440;
    }
    .kpi .label {
        font-size: 12px;
        color: #6c6470;
        margin-top: 2px;
    }
    .section-title {
        font-size: 18px;
        font-weight: 750;
        color: #3e3145;
        margin: 10px 0 5px 0;
    }
    .insight {
        background: rgba(255,255,255,.80);
        border-left: 5px solid #8b65b6;
        border-radius: 12px;
        padding: 11px 14px;
        margin-bottom: 8px;
        color: #443a48;
        font-size: 13px;
    }
    [data-testid="stSidebar"] {
        background: rgba(250,245,252,.94);
    }
</style>
""", unsafe_allow_html=True)


DATA_FILE = Path(__file__).with_name("Employee_Performance_Financial_Wellness_Dataset.xlsx")


def clean_data(raw):
    df = raw.copy()

    # Remove exact duplicates.
    df = df.drop_duplicates().reset_index(drop=True)

    # Fill missing values.
    text_cols = df.select_dtypes(include=["object"]).columns
    for c in text_cols:
        df[c] = df[c].fillna("Not Available")

    num_cols = df.select_dtypes(include=[np.number]).columns
    for c in num_cols:
        if df[c].isna().any():
            df[c] = df[c].fillna(df[c].mean())

    # Date conversion: source workbook stores Excel serial dates.
    if pd.api.types.is_numeric_dtype(df["Hire Date"]):
        df["Hire Date"] = pd.to_datetime(
            df["Hire Date"], unit="D", origin="1899-12-30", errors="coerce"
        )
    else:
        df["Hire Date"] = pd.to_datetime(df["Hire Date"], errors="coerce")

    # Standardized derived fields.
    df["Employee Name"] = (
        df["Employee Name"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip().str.title()
    )

    df["Total Sales"] = df[["Q1 Sales", "Q2 Sales", "Q3 Sales", "Q4 Sales"]].sum(axis=1)
    df["Bonus Amount"] = df["Salary (INR)"] * df["Bonus %"] / 100
    df["Total Compensation"] = df["Salary (INR)"] + df["Bonus Amount"]

    r = df["Interest Rate (%)"] / 100 / 12
    n = df["Loan Term (Years)"] * 12
    p = df["Loan Amount (INR)"]
    df["Monthly EMI"] = np.where(
        r == 0, p / n, p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    )

    df["Performance Category"] = pd.cut(
        df["Performance Rating"],
        bins=[-np.inf, 3, 4, 4.5, np.inf],
        labels=["Needs Improvement", "Good", "Very Good", "Outstanding"],
    )
    df["Hire Year"] = df["Hire Date"].dt.year
    df["Employee ID"] = [f"EMP{i:04d}" for i in range(1, len(df) + 1)]

    return df


@st.cache_data(ttl=20)
def load_excel(path, file_bytes=None):
    if file_bytes is not None:
        from io import BytesIO
        raw = pd.read_excel(BytesIO(file_bytes), sheet_name="Employee Data")
    else:
        raw = pd.read_excel(path, sheet_name="Employee Data")
    return clean_data(raw)


# -----------------------------
# Header / live refresh
# -----------------------------
st.markdown("""
<div class="hero">
  <h1>HR Analytics Dashboard | Executive Workforce Insights</h1>
  <p>Interactive workforce performance, compensation and employee financial wellness dashboard</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("Dashboard Controls")

    auto = st.checkbox("Auto-refresh data", value=False)
    refresh_seconds = st.slider("Refresh interval (seconds)", 10, 300, 30, 10)

    uploaded = st.file_uploader(
        "Upload updated Excel data",
        type=["xlsx"],
        help="Use the same workbook structure. The sheet named 'Employee Data' is used.",
    )

    st.caption("Default source: Employee_Performance_Financial_Wellness_Dataset.xlsx")

    if auto and st_autorefresh is not None:
        st_autorefresh(interval=refresh_seconds * 1000, key="data_refresh")
    elif auto and st_autorefresh is None:
        st.warning("Install streamlit-autorefresh to enable automatic refresh.")

    st.divider()
    st.subheader("Filters")

if uploaded is not None:
    data = load_excel(str(DATA_FILE), file_bytes=uploaded.getvalue())
else:
    data = load_excel(str(DATA_FILE))

# -----------------------------
# Filters
# -----------------------------
with st.sidebar:
    departments = sorted(data["Department"].dropna().unique().tolist())
    locations = sorted(data["Location"].dropna().unique().tolist())
    performance = ["Needs Improvement", "Good", "Very Good", "Outstanding"]
    years = sorted([int(x) for x in data["Hire Year"].dropna().unique()])

    selected_dept = st.multiselect("Department", departments, default=departments)
    selected_loc = st.multiselect("Office Location", locations, default=locations)
    selected_perf = st.multiselect("Performance Category", performance, default=performance)
    selected_year = st.multiselect("Hiring Year", years, default=years)

filtered = data[
    data["Department"].isin(selected_dept)
    & data["Location"].isin(selected_loc)
    & data["Performance Category"].astype(str).isin(selected_perf)
    & data["Hire Year"].isin(selected_year)
].copy()

if filtered.empty:
    st.error("No records match the selected filters. Please broaden the filters.")
    st.stop()

# -----------------------------
# KPIs
# -----------------------------
def money_short(x):
    x = float(x)
    if abs(x) >= 1e9:
        return f"₹{x/1e9:.2f}B"
    if abs(x) >= 1e6:
        return f"₹{x/1e6:.1f}M"
    if abs(x) >= 1e3:
        return f"₹{x/1e3:.0f}K"
    return f"₹{x:,.0f}"


kpi_cols = st.columns(5)
kpis = [
    ("Headcount", f"{len(filtered):,}", "pink"),
    ("Total Sales", money_short(filtered["Total Sales"].sum()), "blue"),
    ("Average Salary", money_short(filtered["Salary (INR)"].mean()), "green"),
    ("Avg Performance", f"{filtered['Performance Rating'].mean():.2f} / 5", "gold"),
    ("Total Compensation", money_short(filtered["Total Compensation"].sum()), "pink"),
]
for col, (label, value, cls) in zip(kpi_cols, kpis):
    with col:
        st.markdown(
            f'<div class="kpi {cls}"><div class="value">{value}</div>'
            f'<div class="label">{label}</div></div>',
            unsafe_allow_html=True,
        )

st.write("")

# -----------------------------
# Tabs
# -----------------------------
tab1, tab2, tab3 = st.tabs(
    ["Executive Overview", "Workforce & Performance", "Compensation & Financial"]
)

PLOT_CONFIG = {"displayModeBar": False, "responsive": True}


def polish(fig, height=330):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=45, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.62)",
        font=dict(color="#443a48"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


with tab1:
    st.markdown('<div class="section-title">Quarterly Sales Snapshot</div>', unsafe_allow_html=True)
    qcols = st.columns(4)
    quarters = ["Q1 Sales", "Q2 Sales", "Q3 Sales", "Q4 Sales"]
    for col, q in zip(qcols, quarters):
        with col:
            st.markdown(
                f'<div class="kpi blue"><div class="value">{money_short(filtered[q].sum())}</div>'
                f'<div class="label">{q}</div></div>',
                unsafe_allow_html=True,
            )

    c1, c2 = st.columns(2)

    dept_sales = (
        filtered.groupby("Department", as_index=False)["Total Sales"]
        .sum()
        .sort_values("Total Sales", ascending=False)
    )
    fig = px.bar(
        dept_sales,
        x="Department",
        y="Total Sales",
        title="Total Sales by Department",
        text_auto=".2s",
    )
    fig.update_traces(marker_line_width=0)
    c1.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    dept_salary = (
        filtered.groupby("Department", as_index=False)["Salary (INR)"]
        .mean()
        .sort_values("Salary (INR)", ascending=False)
    )
    fig = px.pie(
        dept_salary,
        names="Department",
        values="Salary (INR)",
        hole=.52,
        title="Average Salary Distribution by Department",
    )
    c2.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    c3, c4 = st.columns(2)
    loc_perf = (
        filtered.groupby("Location", as_index=False)["Performance Rating"]
        .mean()
        .sort_values("Performance Rating", ascending=False)
    )
    fig = px.bar(
        loc_perf,
        x="Location",
        y="Performance Rating",
        title="Average Performance Rating by Location",
        text_auto=".2f",
    )
    fig.update_yaxes(range=[0, 5])
    c3.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    hire = filtered.groupby("Hire Year", as_index=False).size().rename(columns={"size": "Headcount"})
    fig = px.line(
        hire,
        x="Hire Year",
        y="Headcount",
        markers=True,
        title="Hiring Trend by Year",
    )
    c4.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    # Business insights
    top_dept = dept_sales.iloc[0]
    top_perf = filtered.loc[filtered["Performance Rating"].idxmax()]
    st.markdown('<div class="section-title">Business Insights</div>', unsafe_allow_html=True)
    insights = [
        f"<b>Sales leader:</b> {top_dept['Department']} contributes {money_short(top_dept['Total Sales'])} in filtered total sales.",
        f"<b>Top individual rating:</b> {top_perf['Employee Name']} has a performance rating of {top_perf['Performance Rating']:.1f}.",
        f"<b>Average performance:</b> The filtered workforce averages {filtered['Performance Rating'].mean():.2f} out of 5.",
        f"<b>Financial exposure:</b> Filtered loan principal totals {money_short(filtered['Loan Amount (INR)'].sum())}.",
    ]
    for x in insights:
        st.markdown(f'<div class="insight">{x}</div>', unsafe_allow_html=True)


with tab2:
    c1, c2 = st.columns(2)

    perf_counts = (
        filtered["Performance Category"]
        .astype(str)
        .value_counts()
        .rename_axis("Performance Category")
        .reset_index(name="Employees")
    )
    fig = px.pie(
        perf_counts,
        names="Performance Category",
        values="Employees",
        hole=.50,
        title="Performance Category Distribution",
    )
    c1.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    dept_perf = (
        filtered.groupby("Department", as_index=False)["Performance Rating"]
        .mean()
        .sort_values("Performance Rating", ascending=False)
    )
    fig = px.bar(
        dept_perf,
        x="Department",
        y="Performance Rating",
        title="Average Performance Rating by Department",
        text_auto=".2f",
    )
    fig.update_yaxes(range=[0, 5])
    c2.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    c3, c4 = st.columns(2)

    fig = px.scatter(
        filtered,
        x="Salary (INR)",
        y="Performance Rating",
        size="Total Sales",
        color="Department",
        hover_name="Employee Name",
        title="Salary vs Performance",
    )
    fig.update_yaxes(range=[0, 5])
    c3.plotly_chart(polish(fig, 360), use_container_width=True, config=PLOT_CONFIG)

    top = (
        filtered.nlargest(10, "Total Sales")[
            ["Employee Name", "Department", "Total Sales", "Performance Rating"]
        ]
        .sort_values("Total Sales")
    )
    fig = px.bar(
        top,
        x="Total Sales",
        y="Employee Name",
        color="Department",
        orientation="h",
        title="Top 10 Employees by Total Sales",
        text_auto=".2s",
    )
    c4.plotly_chart(polish(fig, 360), use_container_width=True, config=PLOT_CONFIG)

    st.markdown('<div class="section-title">Employee Detail</div>', unsafe_allow_html=True)
    display_cols = [
        "Employee ID", "Employee Name", "Department", "Location",
        "Performance Rating", "Performance Category", "Total Sales",
        "Salary (INR)", "Bonus Amount", "Hire Date"
    ]
    view = filtered[display_cols].copy()
    view["Hire Date"] = view["Hire Date"].dt.strftime("%d-%m-%Y")
    st.dataframe(
        view.sort_values("Total Sales", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


with tab3:
    c1, c2 = st.columns(2)

    fig = px.histogram(
        filtered,
        x="Salary (INR)",
        nbins=25,
        title="Salary Distribution",
    )
    c1.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    dept_comp = (
        filtered.groupby("Department", as_index=False)["Total Compensation"]
        .sum()
        .sort_values("Total Compensation", ascending=False)
    )
    fig = px.bar(
        dept_comp,
        x="Department",
        y="Total Compensation",
        title="Total Compensation by Department",
        text_auto=".2s",
    )
    c2.plotly_chart(polish(fig), use_container_width=True, config=PLOT_CONFIG)

    c3, c4 = st.columns(2)

    fig = px.scatter(
        filtered,
        x="Loan Amount (INR)",
        y="Monthly EMI",
        color="Department",
        size="Salary (INR)",
        hover_name="Employee Name",
        title="Loan Amount vs Monthly EMI",
    )
    c3.plotly_chart(polish(fig, 360), use_container_width=True, config=PLOT_CONFIG)

    loan_dept = (
        filtered.groupby("Department", as_index=False)["Loan Amount (INR)"]
        .sum()
        .sort_values("Loan Amount (INR)", ascending=False)
    )
    fig = px.bar(
        loan_dept,
        x="Department",
        y="Loan Amount (INR)",
        title="Loan Exposure by Department",
        text_auto=".2s",
    )
    c4.plotly_chart(polish(fig, 360), use_container_width=True, config=PLOT_CONFIG)

    summary = pd.DataFrame({
        "Metric": [
            "Total Salary",
            "Total Bonus",
            "Total Compensation",
            "Total Loan Amount",
            "Total Monthly EMI",
            "Average Interest Rate",
        ],
        "Value": [
            money_short(filtered["Salary (INR)"].sum()),
            money_short(filtered["Bonus Amount"].sum()),
            money_short(filtered["Total Compensation"].sum()),
            money_short(filtered["Loan Amount (INR)"].sum()),
            money_short(filtered["Monthly EMI"].sum()),
            f"{filtered['Interest Rate (%)'].mean():.2f}%",
        ],
    })
    st.dataframe(summary, use_container_width=True, hide_index=True)

st.caption(
    f"Showing {len(filtered):,} employees from {len(data):,} source records. "
    "The dashboard recalculates derived metrics from the workbook and respects the active filters."
)
