import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def render_interactive_chart():
    st.markdown("### 📈 Interactive Stock Chart & Technical Analysis")
    
    # Control Panel Layout
    col_ctrl1, col_ctrl2, col_ctrl3 = st.columns([2, 2, 1])
    with col_ctrl1:
        chart_ticker = st.text_input("Ticker Symbol", value="AAPL", key="chart_tick").upper().strip()
    with col_ctrl2:
        timeframe = st.selectbox(
            "Chart Timeline",
            options=["1D (5m)", "5D (15m)", "1M (1h)", "6M (1d)", "YTD (1d)", "1Y (1d)", "2Y (1wk)", "5Y (1wk)", "Max (1mo)"],
            index=5,
            key="chart_tf"
        )
    with col_ctrl3:
        chart_style = st.selectbox("Style", ["Candlestick", "Line"], index=0, key="chart_style_select")

    # Optional Overlays Expander to keep the UI clean
    with st.expander("⚙️ Chart Indicators & Settings", expanded=False):
        ind_col1, ind_col2, ind_col3 = st.columns(3)
        with ind_col1:
            show_ma = st.checkbox("Moving Averages (20 & 50 MA)", value=True)
            show_bb = st.checkbox("Bollinger Bands", value=False)
        with ind_col2:
            show_rsi = st.checkbox("RSI Subplot", value=False)
        with ind_col3:
            show_volume = st.checkbox("Volume Bar Chart", value=True)

    tf_map = {
        "1D (5m)": ("1d", "5m"), "5D (15m)": ("5d", "15m"), "1M (1h)": ("1mo", "1h"),
        "6M (1d)": ("6mo", "1d"), "YTD (1d)": ("ytd", "1d"), "1Y (1d)": ("1y", "1d"),
        "2Y (1wk)": ("2y", "1wk"), "5Y (1wk)": ("5y", "1wk"), "Max (1mo)": ("max", "1mo"),
    }
    yf_period, yf_interval = tf_map[timeframe]

    if chart_ticker:
        try:
            with st.spinner(f"Loading data for {chart_ticker}..."):
                tk = yf.Ticker(chart_ticker)
                info = tk.info or {}
                hist = tk.history(period=yf_period, interval=yf_interval)

            if hist.empty:
                st.warning(f"No historical data found for {chart_ticker} using timeframe {timeframe}.")
                return

            curr_price = info.get("currentPrice", hist["Close"].iloc[-1])
            prev_close = info.get("previousClose", hist["Close"].iloc[0])
            diff, pct = curr_price - prev_close, ((curr_price - prev_close) / prev_close) * 100 if prev_close else 0

            div_rate = info.get("dividendRate")
            div_yield = info.get("dividendYield")
            div_pct = (div_rate / curr_price * 100) if (div_rate and curr_price > 0) else (div_yield * 100 if div_yield else 0.0)
            if div_pct > 35.0: 
                div_pct = 0.0

            # Metric Display Header
            st.subheader(f"{info.get('longName', chart_ticker)} ({chart_ticker})")
            m1, m2, m3, m4, m5, m6 = st.columns(6)
            m1.metric("Price", f"${curr_price:,.2f}", f"{diff:+.2f} ({pct:+.2f}%)")
            m2.metric("Market Cap", f"${info.get('marketCap', 0)/1e9:,.1f}B")
            m3.metric("P/E Ratio", f"{info.get('trailingPE', 'N/A')}")
            m4.metric("EPS (TTM)", f"${info.get('trailingEps', 'N/A')}")
            m5.metric("Volume", f"${info.get('volume', hist['Volume'].iloc[-1]):,.0f}")
            m6.metric("Div Yield", f"{div_pct:.2f}%")

            # Calculate Technical Indicators
            if show_ma:
                hist["MA20"] = hist["Close"].rolling(window=20).mean()
                hist["MA50"] = hist["Close"].rolling(window=50).mean()
            
            if show_bb:
                tp = (hist["High"] + hist["Low"] + hist["Close"]) / 3
                sma = tp.rolling(window=20).mean()
                std = tp.rolling(window=20).std()
                hist["BB_UPPER"] = sma + (std * 2)
                hist["BB_LOWER"] = sma - (std * 2)

            if show_rsi:
                delta = hist["Close"].diff()
                gain = delta.where(delta > 0, 0.0)
                loss = -delta.where(delta < 0, 0.0)
                avg_gain = gain.rolling(window=14).mean()
                avg_loss = loss.rolling(window=14).mean()
                rs = avg_gain / avg_loss
                hist["RSI"] = 100 - (100 / (1 + rs))

            # Dynamically configure subplot rows based on selected features
            row_heights = [0.70]
            sub_rows = 1
            if show_volume:
                sub_rows += 1
                row_heights.append(0.15)
            if show_rsi:
                sub_rows += 1
                row_heights.append(0.15)
            
            # Normalize row heights to sum to 1.0
            total_h = sum(row_heights)
            row_heights = [h / total_h for h in row_heights]

            fig = make_subplots(rows=sub_rows, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=row_heights)
            
            current_row = 1
            # Main Price Plot
            if chart_style == "Candlestick":
                fig.add_trace(go.Candlestick(x=hist.index, open=hist["Open"], high=hist["High"], low=hist["Low"], close=hist["Close"], name="Price"), row=current_row, col=1)
            else:
                fig.add_trace(go.Scatter(x=hist.index, y=hist["Close"], mode="lines", name="Close", line=dict(color="blue")), row=current_row, col=1)

            if show_ma:
                fig.add_trace(go.Scatter(x=hist.index, y=hist["MA20"], mode="lines", name="20 MA", line=dict(color="orange", width=1)), row=current_row, col=1)
                fig.add_trace(go.Scatter(x=hist.index, y=hist["MA50"], mode="lines", name="50 MA", line=dict(color="cyan", width=1)), row=current_row, col=1)

            if show_bb:
                fig.add_trace(go.Scatter(x=hist.index, y=hist["BB_UPPER"], mode="lines", name="BB Upper", line=dict(color="gray", width=1, dash="dash")), row=current_row, col=1)
                fig.add_trace(go.Scatter(x=hist.index, y=hist["BB_LOWER"], mode="lines", name="BB Lower", line=dict(color="gray", width=1, dash="dash")), row=current_row, col=1)

            # Volume Plot
            if show_volume:
                current_row += 1
                colors = ["rgba(0,200,0,0.6)" if c >= o else "rgba(200,0,0,0.6)" for c, o in zip(hist["Close"], hist["Open"])]
                fig.add_trace(go.Bar(x=hist.index, y=hist["Volume"], marker_color=colors, name="Volume"), row=current_row, col=1)

            # RSI Plot
            if show_rsi:
                current_row += 1
                fig.add_trace(go.Scatter(x=hist.index, y=hist["RSI"], mode="lines", name="RSI", line=dict(color="purple", width=1)), row=current_row, col=1)
                # Overbought / Oversold reference lines
                fig.add_hline(y=70, line_dash="dot", line_color="red", row=current_row, col=1)
                fig.add_hline(y=30, line_dash="dot", line_color="green", row=current_row, col=1)

            fig.update_layout(
                height=650, 
                xaxis_rangeslider_visible=False, 
                dragmode="zoom", 
                title=f"{chart_ticker} Technical Chart ({timeframe})",
                margin=dict(l=10, r=10, t=30, b=10)
            )
            
            st.plotly_chart(fig, use_container_width=True, config={"editable": True, "modeBarButtonsToAdd": ["drawline", "drawrect", "eraseshape"]})

        except Exception as e:
            st.error(f"Error loading chart for {chart_ticker}: {e}")
