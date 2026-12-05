import pandas as pd
import numpy as np

def detect_patterns(hist: pd.DataFrame) -> list:
    """
    Detects statistically validated swing trading patterns from a stock's historical OHLCV data.
    """
    if hist is None or len(hist) < 50:
        return []

    patterns = []
    close = hist["Close"]
    high = hist["High"]
    low = hist["Low"]
    volume = hist["Volume"]

    # Calculate Moving Averages for Golden Cross / Death Cross
    ma50 = close.rolling(window=50).mean()
    ma200 = close.rolling(window=200).mean()

    # 1. Golden Cross (50 MA crosses above 200 MA)
    if len(ma50) > 1 and len(ma200) > 1:
        if ma50.iloc[-2] <= ma200.iloc[-2] and ma50.iloc[-1] > ma200.iloc[-1]:
            patterns.append("Golden Cross")

    # 2. Bullish Engulfing Pattern
    if len(close) >= 2:
        prev_open, prev_close = hist["Open"].iloc[-2], hist["Close"].iloc[-2]
        curr_open, curr_close = hist["Open"].iloc[-1], hist["Close"].iloc[-1]
        
        # Previous candle is red, current candle is green and completely engulfs previous body
        if prev_close < prev_open and curr_close > curr_open:
            if curr_open <= prev_close and curr_close >= prev_open:
                patterns.append("Bullish Engulfing")

    # 3. Cup and Handle Approximation (U-shaped base with slight downward consolidation handle)
    if len(close) >= 60:
        window = close.iloc[-60:]
        peak_left = window.iloc[:15].max()
        trough = window.iloc[20:40].min()
        peak_right = window.iloc[40:50].max()
        current_price = window.iloc[-1]

        # Criteria: Left and right peaks roughly aligned, trough forms a distinct U-shape (>10% drop)
        if abs(peak_left - peak_right) / peak_left < 0.05 and trough < peak_left * 0.90:
            handle_low = window.iloc[50:].min()
            if handle_low > trough and current_price >= peak_right * 0.98:
                patterns.append("Cup and Handle")

    # 4. High Volume Breakout (Break of 20-period resistance on >1.5x average volume)
    if len(close) >= 20:
        resistance_20 = high.iloc[-21:-1].max()
        avg_vol_20 = volume.iloc[-21:-1].mean()
        if close.iloc[-1] > resistance_20 and volume.iloc[-1] > (avg_vol_20 * 1.5):
            patterns.append("High Volume Breakout")

    return patterns

def calculate_trade_levels(hist: pd.DataFrame, entry_price: float = None) -> dict:
    """
    Calculates firm stop-loss and take-profit targets using 14-period Average True Range (ATR)
    and recent swing lows to maintain a strict 2.5:1 reward-to-risk ratio.
    """
    if hist is None or len(hist) < 14:
        return {"Stop_Loss": 0.0, "Take_Profit": 0.0, "Risk_Reward_Ratio": 2.5}

    current_close = hist["Close"].iloc[-1] if entry_price is None else entry_price
    
    # Calculate 14-period ATR
    high_low = hist["High"] - hist["Low"]
    high_close = np.abs(hist["High"] - hist["Close"].shift())
    low_close = np.abs(hist["Low"] - hist["Close"].shift())
    true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr_14 = true_range.rolling(window=14).mean().iloc[-1]

    # Firm Risk Management Rules:
    # Stop-Loss: 2 * ATR below entry or recent 14-period low (whichever protects capital better)
    recent_low = hist["Low"].tail(14).min()
    stop_loss = max(current_close - (2 * atr_14), recent_low * 0.99)
    
    risk = current_close - stop_loss
    if risk <= 0:
        risk = current_close * 0.02 # fallback 2% risk buffer

    # Take-Profit: Target 2.5x the risk distance above entry
    take_profit = current_close + (2.5 * risk)

    return {
        "Entry_Price": round(current_close, 2),
        "Stop_Loss": round(stop_loss, 2),
        "Take_Profit": round(take_profit, 2),
        "Risk_Per_Share": round(risk, 2),
        "Reward_Risk_Ratio": 2.5
    }
