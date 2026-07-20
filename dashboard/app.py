import streamlit as st
import boto3
import pandas as pd
import time
import plotly.graph_objects as go

st.set_page_config(page_title="Economic Indicators Dashboard", layout="wide", page_icon="📊")

AWS_REGION = "us-east-1"
DATABASE = "econ_data_pipeline_ramk_db"
TABLE = "fred_observations"
OUTPUT_LOCATION = "s3://econ-data-pipeline-ramk-silver-dev/athena-results/"

# ---------- Custom styling ----------
st.markdown("""
    <style>
    .main { padding-top: 0.5rem; }
    .block-container { padding-top: 1rem; padding-bottom: 0.5rem; max-width: 1400px; }
    h1 { font-size: 1.5rem !important; margin-bottom: 0 !important; }
    .subtitle { color: #6b7280; font-size: 0.85rem; margin-bottom: 0.75rem; }
    div[data-testid="stMetricValue"] { font-size: 1.3rem; }
    div[data-testid="stMetric"] {
        background-color: #f8f9fb;
        border: 1px solid #e5e7eb;
        border-radius: 10px;
        padding: 8px 14px;
    }
    .chart-card {
        background-color: white;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 6px 14px 0px 14px;
        margin-bottom: 0.5rem;
    }
    </style>
""", unsafe_allow_html=True)

def hex_to_rgba(hex_color, alpha=0.1):
    hex_color = hex_color.lstrip("#")
    r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"

@st.cache_resource
def get_athena_client():
    return boto3.client(
        "athena",
        region_name=AWS_REGION,
        aws_access_key_id=st.secrets["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=st.secrets["AWS_SECRET_ACCESS_KEY"],
    )

@st.cache_data(ttl=3600)
def run_athena_query(query: str) -> pd.DataFrame:
    client = get_athena_client()
    response = client.start_query_execution(
        QueryString=query,
        QueryExecutionContext={"Database": DATABASE},
        ResultConfiguration={"OutputLocation": OUTPUT_LOCATION},
    )
    query_id = response["QueryExecutionId"]

    while True:
        status = client.get_query_execution(QueryExecutionId=query_id)
        state = status["QueryExecution"]["Status"]["State"]
        if state in ("SUCCEEDED", "FAILED", "CANCELLED"):
            break
        time.sleep(1)

    if state != "SUCCEEDED":
        reason = status["QueryExecution"]["Status"].get("StateChangeReason", "Unknown error")
        raise Exception(f"Athena query failed: {reason}")

    results = client.get_query_results(QueryExecutionId=query_id)
    columns = [col["Label"] for col in results["ResultSet"]["ResultSetMetadata"]["ColumnInfo"]]
    rows = []
    for row in results["ResultSet"]["Rows"][1:]:
        rows.append([field.get("VarCharValue", None) for field in row["Data"]])

    return pd.DataFrame(rows, columns=columns)

# ---------- Header ----------
st.title("📊 US Economic Indicators Dashboard")
st.markdown(
    '<div class="subtitle">Live pipeline: FRED API → Lambda → S3 → Glue (Spark) → Athena → Streamlit</div>',
    unsafe_allow_html=True
)

# ---------- Data ----------
with st.spinner("Querying Athena..."):
    query = f"""
        SELECT series_label, obs_date, value
        FROM {TABLE}
        WHERE value IS NOT NULL
        ORDER BY series_label, obs_date
    """
    df = run_athena_query(query)

df["obs_date"] = pd.to_datetime(df["obs_date"])
df["value"] = pd.to_numeric(df["value"])

series_config = {
    "GDP":             {"name": "Gross Domestic Product", "color": "#2563eb", "suffix": "B", "format": ",.0f"},
    "CPI":             {"name": "Consumer Price Index",    "color": "#dc2626", "suffix": "",  "format": ",.2f"},
    "UNEMPLOYMENT":    {"name": "Unemployment Rate",       "color": "#059669", "suffix": "%", "format": ",.2f"},
    "FED_FUNDS_RATE":  {"name": "Federal Funds Rate",      "color": "#7c3aed", "suffix": "%", "format": ",.2f"},
}

# ---------- KPI summary row ----------
kpi_cols = st.columns(4)
for i, (key, cfg) in enumerate(series_config.items()):
    subset = df[df["series_label"] == key]
    if not subset.empty:
        latest = subset.iloc[-1]["value"]
        delta = latest - subset.iloc[-2]["value"] if len(subset) > 1 else None
        with kpi_cols[i]:
            st.metric(
                label=cfg["name"],
                value=f"{latest:{cfg['format']}}{cfg['suffix']}",
                delta=f"{delta:{cfg['format']}}{cfg['suffix']}" if delta is not None else None,
            )

st.markdown("<div style='margin-top:0.5rem'></div>", unsafe_allow_html=True)

# ---------- Charts (2x2 grid) ----------
def make_chart(subset, cfg):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=subset["obs_date"], y=subset["value"],
        mode="lines",
        line=dict(color=cfg["color"], width=2.5),
        fill="tozeroy",
        fillcolor=hex_to_rgba(cfg["color"], 0.1),
    ))
    fig.update_layout(
        height=210,
     margin=dict(l=5, r=5, t=5, b=5),
        plot_bgcolor="white",
        paper_bgcolor="white",
        xaxis=dict(showgrid=False, showline=True, linecolor="#e5e7eb"),
        yaxis=dict(showgrid=True, gridcolor="#f3f4f6", zeroline=False),
        showlegend=False,
    )
    return fig

row1 = st.columns(2)
row2 = st.columns(2)
chart_slots = row1 + row2

for i, (key, cfg) in enumerate(series_config.items()):
    subset = df[df["series_label"] == key]
    with chart_slots[i]:
        st.markdown(f'<div class="chart-card"><b>{cfg["name"]}</b>', unsafe_allow_html=True)
        if subset.empty:
            st.warning(f"No data for {key}")
        else:
            st.plotly_chart(make_chart(subset, cfg), use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

st.caption(f"{len(df)} total observations across {df['series_label'].nunique()} series · Refreshes hourly (cached)")