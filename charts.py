import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from patterns import detect_patterns, calculate_trade_levels  # Import your trade level calculator

def render_interactive_chart():
    st.markdown("### 📈 Interactive Stock Chart with Risk Levels")
    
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

    # Toggle to show or hide Stop-Loss and Take-Profit lines
    show_trade_levels = st.checkbox("🛡️ Show Calculated Stop-Loss & Take-Profit Targets", value=True)

    tf_map = {
        "1D (5m)": ("1d", "5m"), "5D (15m)": ("5d", "15m"), "1M (1h)": ("1mo", "1h"),
        "6M (1d)": ("6mo", "1d"), "YTD (1d)": ("ytd", "1d"), "1Y (1d)": ("1y", "1d"),
        "2Y (1wk)": ("2y", "1wk"), "5Y (1wk)": ("5y", "1wk"), "Max (1mo)": ("max", "1mo"),
    }
    yf_period, yf_interval = tf_map[timeframe]

    if chart_ticker:
        try:
            with st.spinner(f"Loading chart and calculating risk levels for {chart_ticker}..."):
                tk = yf.Ticker(chart_ticker)
                info = tk.info or {}
                hist = tk.history(period=yf_period, interval=yf_interval)

            if hist.empty:
                st.warning(f"No historical data found for {chart_ticker}.")
                return

            curr_price = info.get("currentPrice", hist["Close"].iloc[-1])
            prev_close = info.get("previousClose", hist["Close"].iloc[0])
            diff, pct = curr_price - prev_close, ((curr_price - prev_close) / prev_close) * 100 if prev_close else 0

            # Metric Header Display
            st.subheader(f"{info.get('longName', chart_ticker)} ({chart_ticker})")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Price", f"${curr_price:,.2f}", f"{diff:+.2f} ({pct:+.2f}%)")
            m2.metric("Market Cap", f"${info.get('marketCap', 0)/1e9:,.1f}B")
            m3.metric("P/E Ratio", f"{info.get('trailingPE', 'N/A')}")
            m4.metric("Volume", f"${info.get('volume', hist['Volume'].iloc[-1]):,.0f}")

            # Calculate Moving Averages
            hist["MA20"] = hist["Close"].rolling(window=20).mean()
            hist["MA50"] = hist["Close"].rolling(window=50).mean()

            # Build Subplots (Price on Row 1, Volume on Row 2)
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=[0.75, 0.25])
            
            # Price Trace
            if chart_style == "Candlestick":
                fig.add_trace(go.Candlestick(x=hist.index, open=hist["Open"], high=hist["High"], low=hist["Low"], close=hist["Close"], name="Price"), row=1, col=1)
            else:
                fig.add_trace(go.Scatter(x=hist.index, y=hist["Close"], mode="lines", name="Close", line=dict(color="blue")), row=1, col=1)

            # Moving Averages Traces
            fig.add_trace(go.Scatter(x=hist.index, y=hist["MA20"], mode="lines", name="20 MA", line=dict(color="orange", width=1)), row=1, col=1)
            fig.add_trace(go.Scatter(x=hist.index, y=hist["MA50"], mode="lines", name="50 MA", line=dict(color="cyan", width=1)), row=1, col=1)

            # Volume Bar Trace
            colors = ["rgba(0,200,0,0.6)" if c >= o else "rgba(200,0,0,0.6)" for c, o in zip(hist["Close"], hist["Open"])]
            fig.add_trace(go.Bar(x=hist.index, y=hist["Volume"], marker_color=colors, name="Volume"), row=2, col=1)

            # --- ADD STOP-LOSS & TAKE-PROFIT LINES ---
            if show_trade_levels:
                trade_levels = calculate_trade_levels(hist)
                stop_loss = trade_levels["Stop_Loss"]
                take_profit = trade_levels["Take_Profit"]

                # Draw Stop-Loss Line (Red Dashed) on Row 1
                fig.add_hline(
                    y=stop_loss,
                    line_dash="dash",
                    line_color="#FF4B4B",
                    line_width=2,
                    annotation_text=f"Stop-Loss: ${stop_loss:,.2f}",
                    annotation_position="bottom right",
                    annotation_font_color="#FF4B4B",
                    row=1, col=1
                )

                # Draw Take-Profit Line (Green Dashed) on Row 1
                fig.add_hline(
                    y=take_profit,
                    line_dash="dash",
                    line_color="#00CC96",
                    line_width=2,
                    annotation_text=f"Take-Profit: ${take_profit:,.2f}",
                    annotation_position="top right",
                    annotation_font_color="#00CC96",
                    row=1, col=1
                )

                # Optional Info Callout below the chart
                st.info(f"🛡️ **Active Risk Profile:** Entry: ${trade_levels['Entry_Price']} | Stop-Loss: ${stop_loss} | Take-Profit: ${take_profit} (2.5:1 R:R Target)")

            # Layout Configuration
            fig.update_layout(
                height=650, 
                xaxis_rangeslider_visible=False, 
                dragmode="zoom", 
                title=f"{chart_ticker} Technical Chart & Risk Levels ({timeframe})",
                margin=dict(l=10, r=10, t=30, b=10)
            )
            
            st.plotly_chart(fig, use_container_width=True, config={"editable": True, "modeBarButtonsToAdd": ["drawline", "drawrect", "eraseshape"]})

        except Exception as e:
            st.error(f"Error loading chart for {chart_ticker}: {e}")
