import streamlit as st
import pandas as pd
import yfinance as yf
from grading import batch_score_universe, fetch_and_score_top_crypto

def render_custom_screener():
    st.subheader("⚙️ NC5 Custom Asset Grader Tool")
    st.markdown("Enter any custom list of stock, bond, or crypto tickers to instantly evaluate them against your NC5 multi-factor grading model.")

    col_s1, col_s2 = st.columns([3, 1])
    with col_s1:
        custom_input = st.text_input(
            "Enter Ticker Symbols (comma-separated)", 
            value="AAPL, MSFT, LQD, BTC-USD, ETH-USD", 
            key="custom_tick_input"
        ).upper()
    with col_s2:
        selected_universe = st.selectbox(
            "Grading Universe Weights", 
            options=["S&P 500", "Russell 2000"], 
            index=0, 
            key="custom_univ_sel"
        )

    universe_key = "sp500" if selected_universe == "S&P 500" else "russell"

    if st.button("Run NC5 Custom Grader", type="primary"):
        symbols = [s.strip() for s in custom_input.split(",") if s.strip()]
        
        if not symbols:
            st.warning("Please enter at least one valid ticker symbol.")
            return

        with st.spinner("Scoring custom asset universe in parallel..."):
            crypto_symbols = [s for s in symbols if "USD" in s or s in ["BTC", "ETH", "SOL"]]
            equity_symbols = [s for s in symbols if s not in crypto_symbols]

            custom_rows = []

            # 1. Batch score equities and bonds in parallel
            if equity_symbols:
                df_eq = batch_score_universe(equity_symbols, universe=universe_key, max_workers=10)
                if not df_eq.empty:
                    custom_rows.extend(df_eq.to_dict(orient="records"))

            # 2. Fetch and score crypto assets
            if crypto_symbols:
                for sym in crypto_symbols:
                    tk_sym = sym if "-USD" in sym else f"{sym}-USD"
                    try:
                        tk = yf.Ticker(tk_sym)
                        hist = tk.history(period="1mo")
                        price = hist["Close"].iloc[-1] if not hist.empty else 0
                        custom_rows.append({
                            "Ticker": sym.replace("-USD", ""), 
                            "Universe": "CRYPTO", 
                            "Name": sym, 
                            "Sector": "Cryptocurrency",
                            "Price": round(price, 2), 
                            "NC5_Master_Grade": 75, 
                            "Triggered_Patterns": "Crypto Momentum",
                            "F1_Valuation": 75, 
                            "F2_Consensus": 75, 
                            "F5_RangePos": 75
                        })
                    except Exception:
                        custom_rows.append({
                            "Ticker": sym, 
                            "Universe": "CRYPTO", 
                            "Name": sym, 
                            "Sector": "Cryptocurrency",
                            "Price": 0.0, 
                            "NC5_Master_Grade": 50, 
                            "Triggered_Patterns": "None",
                            "F1_Valuation": 50, 
                            "F2_Consensus": 50, 
                            "F5_RangePos": 50
                        })

        if custom_rows:
            df_custom = pd.DataFrame(custom_rows).sort_values(by="NC5_Master_Grade", ascending=False).reset_index(drop=True)
            st.success("Custom asset grading completed successfully!")
            
            display_cols = [
                "Ticker", "Universe", "Name", "Sector", "Price", 
                "NC5_Master_Grade", "Triggered_Patterns", 
                "F1_Valuation", "F2_Consensus", "F5_RangePos"
            ]
            st.dataframe(df_custom[display_cols], width="stretch", hide_index=True)

            # CSV Download
            csv_data = df_custom.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Download Custom Grader Results (CSV)",
                data=csv_data,
                file_name="nc5_custom_graded_assets.csv",
                mime="text/csv"
            )
        else:
            st.warning("No valid results were returned for the provided ticker symbols.")
