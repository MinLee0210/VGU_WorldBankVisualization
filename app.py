"""
World Bank Data Dashboard – Streamlit app.

Loads pre-processed country JSON files from the `mnt/` directory and presents
an interactive multi-section dashboard covering Population, Economy,
Employment, and Energy indicators for 7 countries across 1960-2025.
"""

import io
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Make src/ importable
sys.path.insert(0, str(Path(__file__).parent / "src"))
from data_loader import WorldBankDataLoader  # noqa: E402

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="World Bank Data Dashboard",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    /* ── Global ── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    /* ── Metric cards ── */
    [data-testid="metric-container"] {
        background: linear-gradient(135deg, #1e2a3a 0%, #243447 100%);
        border: 1px solid #2e4060;
        border-radius: 12px;
        padding: 16px !important;
    }
    [data-testid="metric-container"] label {
        color: #8fa8c8 !important;
        font-size: 0.78rem !important;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    [data-testid="metric-container"] [data-testid="stMetricValue"] {
        color: #e8f4ff !important;
        font-size: 1.5rem !important;
        font-weight: 700 !important;
    }

    /* ── Section headings ── */
    .section-header {
        padding: 10px 0 4px 0;
        border-bottom: 2px solid #2e5090;
        margin-bottom: 20px;
    }
    .section-header h2 {
        margin: 0;
        color: #7fb3ff;
        font-size: 1.25rem;
        font-weight: 600;
    }

    /* ── Sidebar ── */
    section[data-testid="stSidebar"] {
        background: #0f1924;
        border-right: 1px solid #1e3050;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).parent / "mnt"


@st.cache_data
def load_all_data() -> pd.DataFrame:
    frames = []
    for json_file in sorted(DATA_DIR.glob("*.json")):
        with open(json_file, "r") as f:
            df = pd.DataFrame(json.load(f))
        frames.append(df)
    combined = pd.concat(frames, ignore_index=True)
    combined["Year"] = pd.to_numeric(combined["Year"], errors="coerce")
    # Ensure numeric columns are float
    non_numeric = {"Country"}
    for col in combined.columns:
        if col not in non_numeric:
            combined[col] = pd.to_numeric(combined[col], errors="coerce")
    return combined.sort_values(["Country", "Year"]).reset_index(drop=True)


df = load_all_data()
ALL_COUNTRIES = sorted(df["Country"].unique().tolist())
MIN_YEAR = int(df["Year"].min())
MAX_YEAR = int(df["Year"].max())

COUNTRY_COLORS = px.colors.qualitative.Bold

# ---------------------------------------------------------------------------
# Sidebar controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🌍 World Bank Explorer")
    st.markdown("---")

    selected_countries = st.multiselect(
        "**Countries**",
        options=ALL_COUNTRIES,
        default=ALL_COUNTRIES,
        help="Select one or more countries to display.",
    )

    year_range = st.slider(
        "**Year Range**",
        min_value=MIN_YEAR,
        max_value=MAX_YEAR,
        value=(2000, MAX_YEAR),
        step=1,
    )

    st.markdown("---")

    # ── Download fresh data from World Bank API ──────────────────────────
    st.markdown("**🔄 Refresh Data**")
    if st.button("Download fresh data", use_container_width=True):
        with st.spinner("Fetching data from World Bank API… this may take a minute."):
            try:
                loader = WorldBankDataLoader()
                dfs = loader.fetch_all()
                for country_code, country_df in dfs.items():
                    if country_df.empty:
                        continue
                    country_name = loader.countries[country_code]
                    out_path = DATA_DIR / f"{country_name}.json"
                    country_df.to_json(out_path, orient="records", indent=2)
                st.success("✅ Data updated! Reload the page to see changes.")
                st.cache_data.clear()
            except Exception as exc:
                st.error(f"❌ Failed to fetch data: {exc}")

    # ── Download displayed data as CSV ───────────────────────────────────
    st.markdown("---")
    st.caption("Data source: World Bank Open Data API")
    st.caption(f"Countries: {', '.join(ALL_COUNTRIES)}")
    st.caption(f"Full range: {MIN_YEAR} – {MAX_YEAR}")

if not selected_countries:
    st.warning("⚠️ Please select at least one country from the sidebar.")
    st.stop()

# CSV export (placed after filter so dff is available)
with st.sidebar:
    csv_buf = io.StringIO()
    # We'll fill this after dff is defined below
    _csv_placeholder = st.empty()

# Filter
mask = df["Country"].isin(selected_countries) & df["Year"].between(
    year_range[0], year_range[1]
)
dff = df[mask].copy()

# Populate the CSV download button now that dff exists
with _csv_placeholder.container():
    st.download_button(
        label="📥 Download as CSV",
        data=dff.to_csv(index=False).encode("utf-8"),
        file_name="worldbank_data.csv",
        mime="text/csv",
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown(
    "<h1 style='margin-bottom:4px;'>🌍 World Bank Data Dashboard</h1>"
    "<p style='color:#8fa8c8;margin-top:0;'>Explore socioeconomic indicators across major economies · "
    f"{year_range[0]} – {year_range[1]}</p>",
    unsafe_allow_html=True,
)
st.markdown("---")

# ---------------------------------------------------------------------------
# KPI cards – latest year per country
# ---------------------------------------------------------------------------
latest = dff.sort_values("Year").groupby("Country").last().reset_index()

st.markdown(
    "<div class='section-header'><h2>📌 Key Metrics (most recent year)</h2></div>",
    unsafe_allow_html=True,
)

cols = st.columns(len(selected_countries))
for i, country in enumerate(sorted(selected_countries)):
    row = latest[latest["Country"] == country]
    if row.empty:
        continue
    row = row.iloc[0]
    gdp_b = row["GDP in USD"] / 1e9
    pop_m = row["Total Population"] / 1e6
    unemp = row["Unemployment(%)"]
    yr = int(row["Year"])
    with cols[i]:
        st.metric(f"🏳️ {country}", f"{yr}")
        st.metric("Population", f"{pop_m:.1f} M")
        st.metric("GDP", f"${gdp_b:,.0f} B")
        st.metric("Unemployment", f"{unemp:.1f} %")

st.markdown("<br>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helper to build line chart
# ---------------------------------------------------------------------------
def line_chart(
    data: pd.DataFrame,
    y_col: str,
    title: str,
    y_label: str,
    countries: list,
    tickformat: str = "",
    log_y: bool = False,
) -> go.Figure:
    fig = px.line(
        data[data["Country"].isin(countries)],
        x="Year",
        y=y_col,
        color="Country",
        title=title,
        labels={"Year": "Year", y_col: y_label},
        color_discrete_sequence=COUNTRY_COLORS,
        log_y=log_y,
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,24,38,0.8)",
        legend=dict(orientation="h", y=-0.2),
        margin=dict(t=50, b=60, l=60, r=20),
        hovermode="x unified",
        title_font_size=14,
    )
    if tickformat:
        fig.update_yaxes(tickformat=tickformat)
    return fig


def bar_chart(
    data: pd.DataFrame,
    y_col: str,
    title: str,
    y_label: str,
    countries: list,
) -> go.Figure:
    # Use the last available data point per country in the filtered range
    latest_filtered = (
        data[data["Country"].isin(countries)]
        .sort_values("Year")
        .groupby("Country")
        .last()
        .reset_index()
    )
    fig = px.bar(
        latest_filtered,
        x="Country",
        y=y_col,
        color="Country",
        title=title,
        labels={"Country": "Country", y_col: y_label},
        color_discrete_sequence=COUNTRY_COLORS,
        text_auto=".2s",
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,24,38,0.8)",
        showlegend=False,
        margin=dict(t=50, b=40, l=60, r=20),
        title_font_size=14,
    )
    return fig


# ---------------------------------------------------------------------------
# Section 1 – Population
# ---------------------------------------------------------------------------
st.markdown(
    "<div class='section-header'><h2>👥 Population</h2></div>",
    unsafe_allow_html=True,
)

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(
        line_chart(
            dff,
            "Total Population",
            "Total Population Over Time",
            "People",
            selected_countries,
            tickformat=".2s",
        ),
        use_container_width=True,
    )
with c2:
    # Gender breakdown: stacked bar for latest year
    latest_pop = (
        dff[dff["Country"].isin(selected_countries)]
        .sort_values("Year")
        .groupby("Country")
        .last()
        .reset_index()[["Country", "Female Population", "Male Population"]]
    )
    fig_pop = go.Figure()
    for i, country in enumerate(sorted(selected_countries)):
        row = latest_pop[latest_pop["Country"] == country]
        if row.empty:
            continue
        color = COUNTRY_COLORS[i % len(COUNTRY_COLORS)]
        fig_pop.add_trace(
            go.Bar(
                name=f"{country} ♀",
                x=[country],
                y=[row["Female Population"].values[0]],
                marker_color=color,
                opacity=0.9,
            )
        )
        fig_pop.add_trace(
            go.Bar(
                name=f"{country} ♂",
                x=[country],
                y=[row["Male Population"].values[0]],
                marker_color=color,
                opacity=0.5,
            )
        )
    fig_pop.update_layout(
        barmode="group",
        title="Gender Breakdown (most recent year)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,24,38,0.8)",
        legend=dict(orientation="h", y=-0.25, font_size=10),
        margin=dict(t=50, b=80, l=60, r=20),
        yaxis_tickformat=".2s",
        title_font_size=14,
    )
    st.plotly_chart(fig_pop, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    st.plotly_chart(
        line_chart(
            dff,
            "Birth Rate",
            "Birth Rate (per 1,000 people)",
            "Birth Rate",
            selected_countries,
        ),
        use_container_width=True,
    )
with c4:
    st.plotly_chart(
        line_chart(
            dff,
            "Death Rate",
            "Death Rate (per 1,000 people)",
            "Death Rate",
            selected_countries,
        ),
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# Section 2 – Economy
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
st.markdown(
    "<div class='section-header'><h2>💰 Economy</h2></div>",
    unsafe_allow_html=True,
)

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(
        line_chart(
            dff,
            "GDP in USD",
            "GDP Over Time (USD)",
            "GDP (USD)",
            selected_countries,
            tickformat=".2s",
            log_y=True,
        ),
        use_container_width=True,
    )
with c2:
    st.plotly_chart(
        line_chart(
            dff,
            "National Income per Capita",
            "National Income per Capita Growth (%)",
            "Growth (%)",
            selected_countries,
        ),
        use_container_width=True,
    )

c3, c4 = st.columns(2)
with c3:
    st.plotly_chart(
        line_chart(
            dff,
            "Agriculture value added(in USD)",
            "Agriculture Value Added (USD)",
            "Value (USD)",
            selected_countries,
            tickformat=".2s",
        ),
        use_container_width=True,
    )
with c4:
    st.plotly_chart(
        line_chart(
            dff,
            "Net income from Abroad",
            "Net Income from Abroad (USD)",
            "Value (USD)",
            selected_countries,
            tickformat=".2s",
        ),
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# Section 3 – Employment
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
st.markdown(
    "<div class='section-header'><h2>💼 Employment</h2></div>",
    unsafe_allow_html=True,
)

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(
        line_chart(
            dff,
            "Unemployment(%)",
            "Unemployment Rate (%)",
            "Unemployment (%)",
            selected_countries,
        ),
        use_container_width=True,
    )
with c2:
    st.plotly_chart(
        line_chart(
            dff,
            "Employment in Industry(%)",
            "Employment in Industry (%)",
            "Share (%)",
            selected_countries,
        ),
        use_container_width=True,
    )

c3, c4 = st.columns(2)
with c3:
    st.plotly_chart(
        line_chart(
            dff,
            "Employment in Agriculture(%)",
            "Employment in Agriculture (%)",
            "Share (%)",
            selected_countries,
        ),
        use_container_width=True,
    )
with c4:
    # Side-by-side female vs total employment in agriculture (latest year)
    latest_emp = (
        dff[dff["Country"].isin(selected_countries)]
        .sort_values("Year")
        .groupby("Country")
        .last()
        .reset_index()
    )
    fig_emp = go.Figure()
    for i, country in enumerate(sorted(selected_countries)):
        row = latest_emp[latest_emp["Country"] == country]
        if row.empty:
            continue
        color = COUNTRY_COLORS[i % len(COUNTRY_COLORS)]
        fig_emp.add_trace(
            go.Bar(
                name=f"{country} (All)",
                x=[country],
                y=[row["Employment in Agriculture(%)"].values[0]],
                marker_color=color,
                opacity=0.9,
            )
        )
        fig_emp.add_trace(
            go.Bar(
                name=f"{country} (Female)",
                x=[country],
                y=[row["Female Employment in Agriculture(%)"].values[0]],
                marker_color=color,
                opacity=0.5,
                marker_pattern_shape="/",
            )
        )
    fig_emp.update_layout(
        barmode="group",
        title="Agriculture Employment – All vs Female (latest year)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(14,24,38,0.8)",
        legend=dict(orientation="h", y=-0.3, font_size=9),
        margin=dict(t=50, b=100, l=60, r=20),
        title_font_size=14,
        yaxis_title="Share (%)",
    )
    st.plotly_chart(fig_emp, use_container_width=True)

# Education duration
st.plotly_chart(
    bar_chart(
        dff,
        "Compulsory Education Dur.",
        "Compulsory Education Duration (years, latest data)",
        "Years",
        selected_countries,
    ),
    use_container_width=True,
)

# ---------------------------------------------------------------------------
# Section 4 – Energy
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
st.markdown(
    "<div class='section-header'><h2>⚡ Energy</h2></div>",
    unsafe_allow_html=True,
)

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(
        line_chart(
            dff,
            "Electric Power Consumption(kWH per capita)",
            "Electric Power Consumption (kWh per capita)",
            "kWh / capita",
            selected_countries,
        ),
        use_container_width=True,
    )
with c2:
    st.plotly_chart(
        line_chart(
            dff,
            "Renewable Energy Consumption (%)",
            "Renewable Energy Consumption (%)",
            "Share (%)",
            selected_countries,
        ),
        use_container_width=True,
    )

st.plotly_chart(
    line_chart(
        dff,
        "Fossil Fuel Consumption (%)",
        "Fossil Fuel Consumption (%)",
        "Share (%)",
        selected_countries,
    ),
    use_container_width=True,
)

# Energy-mix pie charts (latest year, one per country)
st.markdown("**Energy Mix – latest year (Renewable vs Fossil vs Other)**")
latest_energy = (
    dff[dff["Country"].isin(selected_countries)]
    .sort_values("Year")
    .groupby("Country")
    .last()
    .reset_index()
)
pie_cols = st.columns(min(len(selected_countries), 4))
for i, country in enumerate(sorted(selected_countries)):
    row = latest_energy[latest_energy["Country"] == country]
    if row.empty:
        continue
    renew = row["Renewable Energy Consumption (%)"].values[0]
    fossil = row["Fossil Fuel Consumption (%)"].values[0]
    other = max(0, 100 - renew - fossil)
    fig_pie = go.Figure(
        go.Pie(
            labels=["Renewable", "Fossil Fuel", "Other"],
            values=[renew, fossil, other],
            hole=0.45,
            marker_colors=["#2ecc71", "#e74c3c", "#95a5a6"],
            textinfo="percent",
            hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
        )
    )
    fig_pie.update_layout(
        title=dict(text=country, font_size=13),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend=dict(orientation="h", y=-0.15, font_size=9),
        margin=dict(t=40, b=40, l=10, r=10),
        height=280,
    )
    with pie_cols[i % 4]:
        st.plotly_chart(fig_pie, use_container_width=True)

# ---------------------------------------------------------------------------
# Section 5 – Country Comparisons (pie / donut)
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
st.markdown(
    "<div class='section-header'><h2>🥧 Country Comparisons</h2></div>",
    unsafe_allow_html=True,
)

# — GDP share donut ——————————————————————————————————————————————————————
latest_gdp = (
    dff[dff["Country"].isin(selected_countries)]
    .sort_values("Year")
    .groupby("Country")
    .last()
    .reset_index()[
        [
            "Country",
            "GDP in USD",
            "Unemployment(%)",
            "Employment in Industry(%)",
            "Employment in Agriculture(%)",
        ]
    ]
)

c1, c2 = st.columns(2)
with c1:
    fig_gdp_pie = go.Figure(
        go.Pie(
            labels=latest_gdp["Country"],
            values=latest_gdp["GDP in USD"],
            hole=0.45,
            marker_colors=COUNTRY_COLORS,
            textinfo="label+percent",
            hovertemplate="%{label}<br>GDP: $%{value:.2s}<extra></extra>",
        )
    )
    fig_gdp_pie.update_layout(
        title="GDP Share Among Selected Countries (latest year)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        margin=dict(t=50, b=20, l=20, r=20),
        title_font_size=14,
        height=380,
    )
    st.plotly_chart(fig_gdp_pie, use_container_width=True)

with c2:
    # Population share donut
    latest_pop2 = (
        dff[dff["Country"].isin(selected_countries)]
        .sort_values("Year")
        .groupby("Country")
        .last()
        .reset_index()[["Country", "Total Population"]]
    )
    fig_pop_pie = go.Figure(
        go.Pie(
            labels=latest_pop2["Country"],
            values=latest_pop2["Total Population"],
            hole=0.45,
            marker_colors=COUNTRY_COLORS,
            textinfo="label+percent",
            hovertemplate="%{label}<br>Population: %{value:.2s}<extra></extra>",
        )
    )
    fig_pop_pie.update_layout(
        title="Population Share Among Selected Countries (latest year)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        margin=dict(t=50, b=20, l=20, r=20),
        title_font_size=14,
        height=380,
    )
    st.plotly_chart(fig_pop_pie, use_container_width=True)

# — Employment sector breakdown ——————————————————————————————————————————
st.markdown("**Employment Sector Breakdown – latest year (per country)**")
emp_cols = st.columns(min(len(selected_countries), 4))
for i, country in enumerate(sorted(selected_countries)):
    row = latest_gdp[latest_gdp["Country"] == country]
    if row.empty:
        continue
    industry = row["Employment in Industry(%)"].values[0]
    agri = row["Employment in Agriculture(%)"].values[0]
    services = max(0, 100 - industry - agri)
    fig_esec = go.Figure(
        go.Pie(
            labels=["Industry", "Agriculture", "Services & Other"],
            values=[industry, agri, services],
            hole=0.4,
            marker_colors=["#3498db", "#27ae60", "#f39c12"],
            textinfo="percent",
            hovertemplate="%{label}: %{value:.1f}%<extra></extra>",
        )
    )
    fig_esec.update_layout(
        title=dict(text=country, font_size=13),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend=dict(orientation="h", y=-0.15, font_size=8),
        margin=dict(t=40, b=50, l=10, r=10),
        height=300,
    )
    with emp_cols[i % 4]:
        st.plotly_chart(fig_esec, use_container_width=True)

# — Birth vs Death scatter (bubble = population) —————————————————————————
st.markdown("<br>", unsafe_allow_html=True)
latest_all = (
    dff[dff["Country"].isin(selected_countries)]
    .sort_values("Year")
    .groupby("Country")
    .last()
    .reset_index()
)
fig_scatter = px.scatter(
    latest_all,
    x="Birth Rate",
    y="Death Rate",
    size="Total Population",
    color="Country",
    text="Country",
    title="Birth Rate vs Death Rate (bubble size = total population, latest year)",
    labels={
        "Birth Rate": "Birth Rate (per 1,000)",
        "Death Rate": "Death Rate (per 1,000)",
    },
    color_discrete_sequence=COUNTRY_COLORS,
    size_max=80,
)
fig_scatter.update_traces(textposition="top center")
fig_scatter.update_layout(
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(14,24,38,0.8)",
    showlegend=False,
    margin=dict(t=50, b=40, l=60, r=20),
    title_font_size=14,
)
st.plotly_chart(fig_scatter, use_container_width=True)


st.markdown(
    "<div class='section-header'><h2>🔍 Data Explorer</h2></div>",
    unsafe_allow_html=True,
)

with st.expander("Show / hide raw data table"):
    display_cols = [c for c in dff.columns if c not in {"index"}]
    st.dataframe(
        dff[display_cols].sort_values(["Country", "Year"], ascending=[True, False]),
        use_container_width=True,
        hide_index=True,
    )

st.markdown(
    "<br><p style='text-align:center;color:#4a6a8a;font-size:0.8rem;'>"
    "Data: World Bank Open Data API · Dashboard built with Streamlit & Plotly"
    "</p>",
    unsafe_allow_html=True,
)
