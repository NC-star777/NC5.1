import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from patterns import detect_patterns

def render_backtester():
    st.subheader("📅 NC5 Institutional Monthly-Stepped Backtester with Friction & Drawdown")
    st.markdown("Test your systems month-by-month with realistic **slippage**, **transaction costs**, and **maximum drawdown** tracking.")

    backtest_system = st.radio(
        "Select Backtest System", 
        ["Regular Multi-Asset Rotational System", "1-Week Swing Trade Pattern System"], 
        horizontal=True,
        key="bt_sys_choice"
    )
    
    col_c1, col_c2, col_c3, col_c4 = st.columns(4)
    with col_c1:
        bt_capital = st.number_input("Starting Capital ($)", value=100000.0, step=10000.0, key="bt_cap")
    with col_c2:
        top_n = st.slider("Top Active Picks", min_value=3, max_value=15, value=6, key="bt_topn")
    with col_c3:
        slippage_pct = st.number_input("Slippage (%)", value=0.05, step=0.01, format="%.2f", key="bt_slip") / 100.0
    with col_c4:
        comm_fee = st.number_input("Commission per Trade ($)", value=1.00, step=0.50, key="bt_comm")

    # Initialize Session State for Month-by-Month Iteration
    if "bt_history" not in st.session_state:
        st.session_state["bt_history"] = []
    if "bt_current_month_idx" not in st.session_state:
        st.session_state["bt_current_month_idx"] = 0
    if "bt_running" not in st.session_state:
        st.session_state["bt_running"] = False

    universe_all = [
        "AAPL", "MSFT", "NVDA", "JPM", "BAC", "UNH", "JNJ", "AMZN", "TSLA", "PG",
        "COST", "XOM", "CVX", "HON", "UPS", "LIN", "NEE", "GOOGL", "META", "AMT",
        "LQD", "VCIT", "HYG", "SPY"
    ]

    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("🔄 Reset & Initialize 12-Month Test", type="secondary"):
            st.session_state["bt_history"] = []
            st.session_state["bt_current_month_idx"] = 0
            with st.spinner("Fetching historical baseline data..."):
                raw_data = yf.download(universe_all, period="1y", interval="1wk", progress=False)
                if not raw_data.empty:
                    if isinstance(raw_data.columns, pd.MultiIndex):
                        data = raw_data['Close'] if 'Close' in raw_data.columns.levels[0] else raw_data.xs('Close', level=0, axis=1, drop_level=True)
                    else:
                        data = raw_data
                    st.session_state["bt_data"] = data.dropna(how="all")
                    st.success("Initialized 1-year weekly data successfully! Ready to simulate month-by-month.")
                else:
                    st.error("Failed to fetch historical data.")

    with col_btn2:
        step_forward = st.button("▶️ Simulate Next Month", type="primary")

    # Handle Step-by-Step Simulation (1 Month at a time to avoid crashes/timeouts)
    if step_forward and "bt_data" in st.session_state:
        data = st.session_state["bt_data"]
        spy_prices = data["SPY"]
        asset_prices = data.drop(columns=["SPY"], errors="ignore")
        weekly_returns = asset_prices.pct_change().shift(-1)

        # Break timeline into 4-week chunks (Months 1 to 12)
        total_weeks = len(asset_prices)
        weeks_per_month = max(1, total_weeks // 12)
        current_m = st.session_state["bt_current_month_idx"]

        if current_m < 12:
            start_w = current_m * weeks_per_month
            end_w = min(total_weeks - 1, (current_m + 1) * weeks_per_month)

            # Determine starting capital for this month
            if len(st.session_state["bt_history"]) == 0:
                month_start_cap = bt_capital
            else:
                month_start_cap = st.session_state["bt_history"][-1]["ending_capital"]

            curr_cap = month_start_cap
            month_peak = curr_cap
            month_trough_val = curr_cap

            # Simulate weeks within this specific month
            for w in range(start_w, end_w):
                date_curr = asset_prices.index[w]
                window_slice = asset_prices.iloc[:w+1]

                if backtest_system == "Regular Multi-Asset Rotational System":
                    past_perf = window_slice.tail(4).pct_change().sum()
                    valid_perf = past_perf.dropna()
                    if len(valid_perf) >= top_n:
                        top_picks = valid_perf.nlargest(top_n).index.tolist()
                        if date_curr in weekly_returns.index:
                            next_week_ret = weekly_returns.loc[date_curr, top_picks].mean()
                            if not pd.isna(next_week_ret):
                                # Apply slippage & transaction costs per pick rebalanced
                                friction_cost = (curr_cap / top_n * slippage_pct + comm_fee) * top_n
                                curr_cap = max(0, curr_cap - friction_cost)
                                curr_cap *= (1 + next_week_ret)
                else:
                    qualified_picks = []
                    for col in asset_prices.columns:
                        asset_series = window_slice[col].dropna()
                        if len(asset_series) >= 20:
                            temp_df = pd.DataFrame({
                                "Open": asset_series, "High": asset_series * 1.01,
                                "Low": asset_series * 0.99, "Close": asset_series, "Volume": 1000000
                            }, index=asset_series.index)
                            p_setups = detect_patterns(temp_df)
                            if p_setups:
                                qualified_picks.append(col)
                    
                    if qualified_picks and date_curr in weekly_returns.index:
                        valid_picks = [p for p in qualified_picks if p in weekly_returns.columns]
                        if valid_picks:
                            n_picks = len(valid_picks)
                            friction_cost = (curr_cap / n_picks * slippage_pct + comm_fee) * n_picks
                            curr_cap = max(0, curr_cap - friction_cost)
                            next_week_ret = weekly_returns.loc[date_curr, valid_picks].mean()
                            if not pd.isna(next_week_ret):
                                curr_cap *= (1 + next_week_ret)

                if curr_cap > month_peak:
                    month_peak = curr_cap
                if curr_cap < month_trough_val:
                    month_trough_val = curr_cap

            month_return_pct = ((curr_cap - month_start_cap) / month_start_cap) * 100
            month_drawdown = ((month_peak - month_trough_val) / month_peak) * 100 if month_peak > 0 else 0

            # Save results for this month
            st.session_state["bt_history"].append({
                "month": current_m + 1,
                "start_capital": month_start_cap,
                "ending_capital": curr_cap,
                "monthly_return_pct": month_return_pct,
                "max_drawdown_pct": month_drawdown
            })
            st.session_state["bt_current_month_idx"] += 1
            st.rerun()
        else:
            st.warning("All 12 months have already been simulated! Click 'Reset' to restart.")

    # Display Accumulated Results Table & Annual Summary
    if st.session_state["bt_history"]:
        st.markdown("---")
        st.subheader("📊 Month-by-Month Performance Audit Trail")
        df_history = pd.DataFrame(st.session_state["bt_history"])
        st.dataframe(df_history.style.format({
            "start_capital": "${:,.2f}",
            "ending_capital": "${:,.2f}",
            "monthly_return_pct": "{:+.2f}%",
            "max_drawdown_pct": "{:.2f}%"
        }), use_container_width=True, hide_index=True)

        # Once all 12 months are completed, present the full annual aggregated performance
        if len(st.session_state["bt_history"]) >= 12:
            st.success("🎉 Full 12-Month Simulation Complete! Aggregated Annual Performance:")
            final_year_cap = df_history["ending_capital"].iloc[-1]
            total_net_pct = ((final_year_cap - bt_capital) / bt_capital) * 100
            max_dd = df_history["max_drawdown_pct"].max()

            m1, m2, m3 = st.columns(3)
            m1.metric("Final Year Portfolio Value", f"${final_year_cap:,.2f}", f"{total_net_pct:+.2f}%")
            m2.metric("Worst Monthly Drawdown", f"-{max_dd:.2f}%")
            m3.metric("Months Completed", f"{len(df_history)} / 12")
        else:
            completed_count = len(st.session_state["bt_history"])
            st.info(f"Progress: {completed_count} of 12 months simulated. Click **'Simulate Next Month'** to continue building the annual performance.")
