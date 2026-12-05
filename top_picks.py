import streamlit as st
import pandas as pd
from datetime import datetime
from grading import get_sp500_tickers, get_russell2000_tickers, batch_score_universe, fetch_and_score_top_crypto

def render_top_picks():
    st.subheader("🏆 NC5 Dynamic Multi-Asset Portfolio (28 Stocks + 2 Cryptos)")
    
    col1, col2 = st.columns([2, 1])
    with col1:
        # Choose Index Universe
        selected_index = st.selectbox("Select Equity Index Universe", ["S&P 500", "Russell 2000"], key="index_selector")
    with col2:
        include_crypto = st.checkbox("Include Top 2 Crypto", value=True)

    # Set appropriate scoring universe key (this automatically switches grading weights in grading.py)
    top30_univ_key = "sp500" if selected_index == "S&P 500" else "russell"

    if "portfolio_history" not in st.session_state:
        st.session_state["portfolio_history"] = {}

    if st.button(f"Generate Fresh Portfolio ({selected_index})", type="primary"):
        with st.spinner(f"Fetching and scoring all tickers in the {selected_index} (this may take a moment)..."):
            
            # 1. Fetch full universe tickers dynamically
            if selected_index == "S&P 500":
                candidates = get_sp500_tickers()
            else:
                candidates = get_russell2000_tickers()

            # Optional: Include stable bond ETFs for fixed income balance if desired
            bond_candidates = ["LQD", "VCIT", "HYG", "ANGL", "SPIB", "USIG", "TLT", "BND"]
            all_candidates = list(set(candidates + bond_candidates))

            # 2. Batch score using multi-threading with the correct weighting profile
            df_equities = batch_score_universe(all_candidates, universe=top30_univ_key, max_workers=15)
            
            if df_equities.empty:
                st.error("Failed to retrieve equity data. Please check your network connection.")
                return

            # Ensure strict sorting by Sector and Grade
            df_equities = df_equities.sort_values(by=["Sector", "NC5_Master_Grade"], ascending=[True, False])

            # 3. Sector Allocation Rule: Top 2 from each sector
            selected_sector_tops = []
            remaining_pool = []

            for sector, group in df_equities.groupby("Sector"):
                top_two = group.head(2)
                selected_sector_tops.append(top_two)
                
                rest = group.iloc[2:]
                if not rest.empty:
                    remaining_pool.append(rest)

            df_top_two = pd.concat(selected_sector_tops)

            # 4. Pick top 6 overall from the remaining sector pool
            if remaining_pool:
                df_pool = pd.concat(remaining_pool).sort_values(by="NC5_Master_Grade", ascending=False)
                df_top_six_extra = df_pool.head(6)
            else:
                df_top_six_extra = pd.DataFrame()

            # Combine to get exactly 28 stocks
            df_stocks_28 = pd.concat([df_top_two, df_top_six_extra]).drop_duplicates(subset=["Ticker"])
            df_stocks_28 = df_stocks_28.sort_values(by="NC5_Master_Grade", ascending=False).head(28)

            # 5. Fetch Top 2 Cryptos
            df_final_crypto = pd.DataFrame()
            if include_crypto:
                df_crypto = fetch_and_score_top_crypto(10)
                if not df_crypto.empty:
                    df_final_crypto = df_crypto.sort_values(by="NC5_Master_Grade", ascending=False).head(2)

            # 6. Merge into Final 30 Portfolio
            df_final_portfolio = pd.concat([df_stocks_28, df_final_crypto], ignore_index=True).sort_values(by="NC5_Master_Grade", ascending=False)
            
            # Save timestamped snapshot into session state history (prevents cheating / lookahead bias)
            timestamp_str = f"{selected_index} - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            st.session_state["portfolio_history"][timestamp_str] = df_final_portfolio
            st.session_state["current_portfolio"] = df_final_portfolio
            st.success(f"Portfolio successfully generated for {selected_index} ({len(df_final_crypto)} cryptos + {len(df_stocks_28)} sector-balanced stocks)!")

    # Display active or historical portfolio archive
    history_keys = list(st.session_state["portfolio_history"].keys())
    if history_keys:
        st.markdown("---")
        selected_history = st.selectbox("📂 View Past Top 30 Runs (Historical Archive - Audit Trail)", options=["Current Active"] + history_keys)
        
        if selected_history == "Current Active":
            active_df = st.session_state.get("current_portfolio", pd.DataFrame())
        else:
            active_df = st.session_state["portfolio_history"][selected_history]

        if not active_df.empty:
            display_cols = ["Ticker", "Universe", "Name", "Sector", "Price", "NC5_Master_Grade", "Triggered_Patterns", "F1_Valuation", "F2_Consensus", "F5_RangePos"]
            st.dataframe(active_df[display_cols], use_container_width=True, hide_index=True)
            
            csv_data = active_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="📥 Download Selected Portfolio (CSV)",
                data=csv_data,
                file_name=f"nc5_portfolio_{selected_history.replace(':', '-').replace(' ', '_')}.csv",
                mime="text/csv"
            )
    else:
        st.info(f"Select an index above and click **'Generate Fresh Portfolio'** to run the full-universe scan.")
