# app.py
import streamlit as st
import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime

st.set_page_config(page_title="Stock Market Dashboard", layout="wide")

st.title("📊 Stock Market Dashboard (Streamlit)")

# ----------------------------
# Helper utilities
# ----------------------------
@st.cache_data(ttl=300)
def fetch_history(ticker: str, period: str = "1y", interval: str = "1d"):
    """Fetch historical price data using yfinance. Returns DataFrame or None."""
    try:
        tk = yf.Ticker(ticker)
        df = tk.history(period=period, interval=interval)
        if df is None or df.empty:
            return None
        df = df.copy()
        # Ensure DatetimeIndex
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        return df
    except Exception:
        return None

@st.cache_data(ttl=300)
def fetch_info(ticker: str):
    """Fetch ticker info (may be partially available)."""
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}
        return info
    except Exception:
        return {}

def human_readable_number(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "N/A"
    try:
        x = float(x)
    except Exception:
        return str(x)
    for unit, div in [("T", 1_000_000_000_000), ("B", 1_000_000_000), ("M", 1_000_000), ("K", 1_000)]:
        if abs(x) >= div:
            return f"{x/div:,.2f}{unit}"
    return f"{x:,.2f}"

# ----------------------------
# User inputs
# ----------------------------
ticker = st.text_input("Enter NSE Stock Symbol (e.g., ITC.NS, TCS.NS, RELIANCE.NS)", "ITC.NS").upper().strip()

period = st.selectbox(
    "Select Time Period",
    ["1mo", "3mo", "6mo", "1y", "2y", "5y", "10y"],
    index=3
)

# Interval - keep daily for simplicity
interval = "1d"

if not ticker:
    st.error("Please enter a ticker symbol.")
    st.stop()

# ----------------------------
# Fetch Data
# ----------------------------
with st.spinner("Fetching data..."):
    data = fetch_history(ticker, period=period, interval=interval)
    info = fetch_info(ticker)

if data is None or data.empty:
    st.error("No historical data found for this ticker. Check the symbol and try again.")
    st.stop()

# ----------------------------
# Basic info / fundamentals
# ----------------------------
st.subheader("Fundamental Snapshot")
company = info.get("longName") or info.get("shortName") or "N/A"
sector = info.get("sector", "N/A")
industry = info.get("industry", "N/A")
market_cap = human_readable_number(info.get("marketCap"))
trailing_pe = info.get("trailingPE", "N/A")
price_to_book = info.get("priceToBook", "N/A")
fifty_two_week_high = info.get("fiftyTwoWeekHigh", "N/A")
fifty_two_week_low = info.get("fiftyTwoWeekLow", "N/A")
website = info.get("website", "N/A")

fund_df = pd.DataFrame({
    "Metric": [
        "Company", "Sector", "Industry", "Market Cap", "Trailing PE", "Price to Book",
        "52-Week High", "52-Week Low", "Website"
    ],
    "Value": [
        company, sector, industry, market_cap, trailing_pe, price_to_book,
        fifty_two_week_high, fifty_two_week_low, website
    ]
})
st.table(fund_df)

# ----------------------------
# Price chart
# ----------------------------
st.subheader("Price Chart")

# Use Streamlit's native line_chart for quick interactive view + matplotlib for MA overlay
st.write(f"Showing close price for {ticker} for period: {period}")

st.line_chart(data["Close"])

# ----------------------------
# Moving averages
# ----------------------------
st.subheader("Moving Averages")

ma_windows = st.multiselect("Select moving averages to display", [20, 50, 100, 200], default=[20, 50, 200])

plot_df = data[["Close"]].copy()
for w in ma_windows:
    plot_df[f"MA{w}"] = plot_df["Close"].rolling(window=w).mean()

fig, ax = plt.subplots(figsize=(12, 5))
ax.plot(plot_df.index, plot_df["Close"], label="Close", linewidth=1.5)
for w in ma_windows:
    col = f"MA{w}"
    if col in plot_df.columns:
        ax.plot(plot_df.index, plot_df[col], label=col, linewidth=1)
ax.set_title(f"{ticker} Close Price & Moving Averages")
ax.set_ylabel("Price")
ax.legend()
ax.grid(alpha=0.2)
st.pyplot(fig)

# ----------------------------
# Returns calculator
# ----------------------------
st.subheader("Returns Calculator")

# Ensure enough history for comparisons
close = data["Close"].dropna()
periods_for_return = {
    "1 Day": 1,
    "5 Days (1 Week approx)": 5,
    "22 Days (1 Month approx)": 22,
    "66 Days (3 Months approx)": 66,
    "252 Days (1 Year approx)": 252
}

returns_out = []
last_idx = len(close) - 1

for label, days in periods_for_return.items():
    if last_idx - days >= 0:
        past_price = close.iloc[last_idx - days]
        latest_price = close.iloc[last_idx]
        ret_pct = (latest_price / past_price - 1) * 100
        returns_out.append((label, f"{ret_pct:.2f}%"))
    else:
        returns_out.append((label, "N/A"))

ret_df = pd.DataFrame(returns_out, columns=["Period", "Return"])
st.table(ret_df)

# ----------------------------
# Volume analysis
# ----------------------------
st.subheader("Volume Trend")
vol_fig, vol_ax = plt.subplots(figsize=(12, 3))
vol_ax.bar(data.index, data["Volume"], width=1)
vol_ax.set_title("Volume Over Time")
vol_ax.set_ylabel("Volume")
vol_ax.grid(alpha=0.2)
st.pyplot(vol_fig)

# ----------------------------
# Top contributors / simple contribution (optional)
# ----------------------------
st.subheader("Simple Contribution to Index (User Input)")
st.caption("This section estimates index impact only if you provide index level and weight of the stock in the index. It's manual input because weights vary and must be sourced externally.")

col1, col2 = st.columns(2)
with col1:
    nifty_level = st.number_input("Enter current NIFTY level (or other index level)", value=20000.0, format="%.2f")
    weight_pct = st.number_input("Enter stock weight in index (in %)", value=0.5, format="%.4f")
with col2:
    point_targets = st.multiselect("Point move targets to evaluate", [50, 100, 200, 250, 500], default=[100, 200])

if nifty_level and weight_pct:
    stk_latest = close.iloc[-1]
    st.write(f"Latest {ticker} close: {stk_latest:.2f}")
    st.write("If this stock moves by X%, approximate index point change = (weight% * stock% change) * index_level / 100")
    table_rows = []
    for p in point_targets:
        # required stock % change to move index by p points (assuming only this stock moves)
        required_stock_pct = (p / nifty_level) * 100 / (weight_pct if weight_pct != 0 else 1e-9)
        table_rows.append((p, f"{required_stock_pct:.2f}%"))
    req_df = pd.DataFrame(table_rows, columns=["Target Index Points", "Required Stock % Move (approx)"])
    st.table(req_df)

# ----------------------------
# Recent OHLC table
# ----------------------------
st.subheader("Recent OHLC / Close")
recent = data[["Open", "High", "Low", "Close", "Volume"]].tail(10).copy()
recent.index = recent.index.strftime("%Y-%m-%d")
st.dataframe(recent)

# ----------------------------
# Footer / last updated
# ----------------------------
st.markdown("---")
st.caption(f"Data fetched via Yahoo Finance (yfinance). Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
