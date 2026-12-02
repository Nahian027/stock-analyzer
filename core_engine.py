"""
Core Single Source of Truth (SSOT) Continuous Scoring & Technical Analysis Engine.
Implements Continuous Normalized Composite Scoring (0-100), Dynamic Volatility RRR,
and Rational Signal Thresholds.
"""

import textwrap
import numpy as np
import pandas as pd
from typing import Optional, Dict, Any


def calculate_rsi(series: pd.Series, period: int = 14) -> float:
    """
    Standard Wilder's / Exponential RSI calculation on Close prices.
    Returns authentic float value between 0.0 and 100.0.
    """
    if series is None or len(series) < 2:
        return 50.0

    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    # Wilder's Exponential Smoothing (alpha = 1 / period)
    avg_gain = gain.ewm(alpha=1/period, min_periods=min(period, len(series)), adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=min(period, len(series)), adjust=False).mean()

    last_gain = float(avg_gain.iloc[-1]) if pd.notnull(avg_gain.iloc[-1]) else 0.0
    last_loss = float(avg_loss.iloc[-1]) if pd.notnull(avg_loss.iloc[-1]) else 0.0

    if last_loss == 0.0:
        return 100.0 if last_gain > 0 else 50.0
    
    rs = last_gain / (last_loss + 1e-9)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return float(np.clip(rsi, 0.0, 100.0))


def get_accurate_next_move(df_daily: pd.DataFrame, ticker: str = "", floor: float = 0.0, target: float = 0.0) -> Dict[str, Any]:
    """
    Directional Vector Determination & Accurate Directional Bias.
    Grounded 100% in trend (20 EMA), ATR(14) volatility, authentic Wilder RSI(14) momentum,
    and structural support/resistance pivots.
    """
    if df_daily is None or len(df_daily) < 2:
        return {
            "direction_text": "কনসলিডেশন (Range)",
            "icon": "⚖️",
            "color": "#d97706",
            "target_price": 0.0,
            "delta_pct": "+0.0%",
            "formatted_html": """<div style="display: flex; justify-content: space-between; align-items: center; font-size: 13.5px; font-weight: 600;">
  <span style="color: #4A5568;">🔮 গতিপথ (Directional Bias):</span>
  <span style="color: #d97706;">
    ⚖️ কনসলিডেশন (Range)
  </span>
</div>"""
        }

    # Normalize column casing
    col_map = {c: c.capitalize() for c in df_daily.columns}
    df = df_daily.rename(columns=col_map).copy()
    
    close = float(df['Close'].iloc[-1])
    ema_20 = float(df['Close'].ewm(span=20, adjust=False).mean().iloc[-1])
    prev_close = float(df['Close'].iloc[-2]) if len(df) >= 2 else close
    open_p = float(df['Open'].iloc[-1]) if 'Open' in df.columns else close
    pct_day = float(((close - prev_close) / (prev_close + 1e-9)) * 100)
    is_green = (close >= prev_close) or (close >= open_p)

    # 1. ATR(14) calculation
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift(1)).abs(),
        (df['Low'] - df['Close'].shift(1)).abs()
    ], axis=1).max(axis=1)
    atr_14 = float(tr.rolling(14, min_periods=min(3, len(df))).mean().iloc[-1])
    if pd.isna(atr_14) or atr_14 <= 0:
        atr_14 = max(0.5, close * 0.02)
    
    # 2. Authentic Wilder RSI(14)
    rsi_14 = calculate_rsi(df['Close'], period=14)
    
    # 3. Structural target calculations
    if target <= close or target == 0.0:
        tail_highs = df['High'].tail(min(30, len(df)))
        overhead_pivots = tail_highs[tail_highs > close * 1.008]
        if not overhead_pivots.empty:
            res_target = min(float(overhead_pivots.min()), close + (2.0 * atr_14))
            res_target = max(res_target, close + (1.25 * atr_14))
        else:
            res_target = close + (1.75 * atr_14)
        target = round(max(res_target, close * 1.015), 2)

    if floor >= close or floor == 0.0:
        tail_lows = df['Low'].tail(min(30, len(df)))
        downside_pivots = tail_lows[tail_lows < close * 0.992]
        if not downside_pivots.empty:
            sup_target = max(float(downside_pivots.max()), close - (2.0 * atr_14))
            sup_target = min(sup_target, close - (1.0 * atr_14))
        else:
            sup_target = close - (1.5 * atr_14)
        floor = round(min(sup_target, close * 0.985), 2)

    # 4. Pro Direction Decision Rules:
    is_near_support = (floor > 0 and (abs(close - floor) / (close + 1e-9) <= 0.025 or close >= floor * 0.99))
    is_broken_floor = (floor > 0 and close < floor * 0.985 and pct_day < 0)

    # Bullish:
    # - In active uptrend (Close >= 20 EMA and RSI >= 45)
    # - Rebounding from oversold (RSI <= 38 and green candle / positive change)
    # - Holding and bouncing off support floor (within 2.5% of floor with green candle or positive change)
    is_bullish = (
        not is_broken_floor
        and (
            (close >= ema_20 and rsi_14 >= 45.0)
            or (rsi_14 <= 38.0 and is_green)
            or (is_near_support and is_green)
        )
    )

    # Bearish:
    # - Broken below key structural support floor
    # - Overbought exhaustion (RSI >= 72 and red candle)
    # - Confirmed downtrend (Close < 20 EMA, RSI < 40, red candle, and NOT holding support)
    is_bearish = (
        is_broken_floor
        or (rsi_14 >= 72.0 and not is_green and pct_day < -0.2)
        or (close < ema_20 and rsi_14 < 40.0 and pct_day < -0.3 and not is_near_support)
    )

    if is_bullish:
        direction_text = "উর্ধমুখী (Bullish)"
        icon = "📈"
        color = "#16a34a"  # Institutional Green (BUY)
        target_price = target
        delta_pts = round(target_price - close, 2)
        delta_pct_num = round((delta_pts / (close + 1e-9)) * 100, 2)
        delta_pct_str = f"+{abs(delta_pct_num):.1f}%"
        
    elif is_bearish:
        direction_text = "নিম্নমুখী (Bearish)"
        icon = "📉"
        color = "#dc2626"  # Institutional Red (SELL)
        target_price = floor
        delta_pts = round(target_price - close, 2)
        delta_pct_num = round((delta_pts / (close + 1e-9)) * 100, 2)
        delta_pct_str = f"-{abs(delta_pct_num):.1f}%"
        
    else:
        direction_text = "কনসলিডেশন (Range)"
        icon = "⚖️"
        color = "#d97706"  # Yellow / Amber (HOLD)
        target_price = target
        delta_pts = round(target_price - close, 2)
        delta_pct_num = round((delta_pts / (close + 1e-9)) * 100, 2)
        delta_pct_str = f"+{abs(delta_pct_num):.1f}%"
        
    formatted_html = f"""<div style="display: flex; justify-content: space-between; align-items: center; font-size: 13.5px; font-weight: 600;">
  <span style="color: #4A5568;">🔮 গতিপথ (Directional Bias):</span>
  <span style="color: {color};">
    {icon} {direction_text}
  </span>
</div>"""

    return {
        "direction_text": direction_text,
        "icon": icon,
        "color": color,
        "target_price": target_price,
        "delta_pct": delta_pct_str,
        "formatted_html": formatted_html
    }


def calculate_composite_score(
    df_daily: pd.DataFrame,
    df_5m: Optional[pd.DataFrame] = None,
    rsi_5m_val: float = 50.0,
    detected_pattern: str = "No Distinct Pattern",
    floor: float = 0.0,
    target: float = 0.0
) -> int:
    """
    Continuous Normalized Institutional Composite Scoring Model (0 - 100).
    Rigorously evaluates:
    1. Trend & Moving Average Regimes (25%)
    2. Momentum: Authentic Wilder RSI(14) & MACD Dynamics (25%)
    3. Volume Accumulation vs Distribution (20%)
    4. Price Action, Support Proximity & Candlestick Catalysts (20%)
    5. Multi-Timeframe 5M RSI Confluence (10%)
    """
    if df_daily is None or len(df_daily) < 2:
        return 50

    col_map = {c: c.capitalize() for c in df_daily.columns}
    df = df_daily.rename(columns=col_map).copy()

    for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    close = float(df['Close'].iloc[-1])
    prev_close = float(df['Close'].iloc[-2]) if len(df) >= 2 else close
    open_p = float(df['Open'].iloc[-1]) if 'Open' in df.columns else close
    pct_change = float(((close - prev_close) / (prev_close + 1e-9)) * 100)
    is_green = (close >= prev_close) or (close >= open_p)

    # 1. Trend & Moving Average Regimes (25%)
    ema_20_series = df['Close'].ewm(span=20, adjust=False).mean()
    ema_20 = float(ema_20_series.iloc[-1]) if pd.notnull(ema_20_series.iloc[-1]) else close
    sma_50_series = df['Close'].rolling(50, min_periods=min(10, len(df))).mean()
    sma_50 = float(sma_50_series.iloc[-1]) if pd.notnull(sma_50_series.iloc[-1]) else ema_20
    sma_200_series = df['Close'].rolling(200, min_periods=min(25, len(df))).mean()
    sma_200 = float(sma_200_series.iloc[-1]) if pd.notnull(sma_200_series.iloc[-1]) else sma_50

    dist_ema20 = (close - ema_20) / (ema_20 + 1e-9)
    if close >= ema_20:
        if ema_20 >= sma_50:
            trend_sub = 95.0 if close >= sma_200 else 85.0
        else:
            trend_sub = 72.0
    else:
        if dist_ema20 >= -0.015:
            trend_sub = 65.0 if close >= sma_50 else 56.0
        elif close >= sma_50:
            trend_sub = 52.0
        elif dist_ema20 >= -0.04:
            trend_sub = 42.0
        else:
            trend_sub = 25.0

    # 2. Momentum: RSI & MACD Dynamics (25%)
    rsi = calculate_rsi(df['Close'], period=14)
    if 55.0 <= rsi <= 68.0:
        mom_sub = 90.0  # Prime institutional bullish momentum
    elif 68.0 < rsi <= 76.0:
        mom_sub = 80.0  # Strong bullish expansion
    elif rsi > 76.0:
        mom_sub = 55.0  # Overbought caution
    elif 45.0 <= rsi < 55.0:
        mom_sub = 60.0  # Healthy neutral accumulation
    elif 35.0 <= rsi < 45.0:
        mom_sub = 65.0 if is_green else 42.0  # Rebound accumulation vs corrective drift
    else:  # rsi < 35.0
        mom_sub = 75.0 if is_green else 25.0  # Prime oversold reversal vs severe breakdown

    # MACD Calculation
    ema_12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema_26 = df['Close'].ewm(span=26, adjust=False).mean()
    macd_line = ema_12 - ema_26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    macd_hist = macd_line - signal_line

    curr_macd = float(macd_line.iloc[-1])
    curr_sig = float(signal_line.iloc[-1])
    curr_hist = float(macd_hist.iloc[-1])
    prev_hist = float(macd_hist.iloc[-2]) if len(macd_hist) >= 2 else curr_hist

    if curr_macd > curr_sig:
        mom_sub += 8.0
    if curr_hist > 0 and curr_hist >= prev_hist:
        mom_sub += 6.0
    elif curr_hist < 0 and curr_hist < prev_hist:
        mom_sub -= 6.0
    mom_sub = float(np.clip(mom_sub, 10.0, 100.0))

    # 3. Volume & Institutional Liquidity Tape (20%)
    vol_ratio = 1.0
    if 'Volume' in df.columns:
        vol_ma = float(df['Volume'].rolling(20, min_periods=min(3, len(df))).mean().iloc[-1])
        vol_ratio = float(df['Volume'].iloc[-1] / (vol_ma + 1e-9)) if vol_ma > 0 else 1.0

    if is_green:
        if vol_ratio >= 1.5:
            vol_sub = 95.0  # Institutional volume accumulation
        elif vol_ratio >= 1.1:
            vol_sub = 80.0  # Above average accumulation
        elif vol_ratio >= 0.8:
            vol_sub = 65.0  # Normal healthy buying
        else:
            vol_sub = 55.0  # Low volume uptick
    else:
        if vol_ratio < 0.7:
            vol_sub = 60.0  # Low volume healthy pullback (supply dryup)
        elif vol_ratio < 1.1:
            vol_sub = 45.0  # Normal volume churn
        elif vol_ratio < 1.5:
            vol_sub = 30.0  # Above average selling
        else:
            vol_sub = 15.0  # Heavy institutional distribution dump

    # 4. Price Action, Support Proximity & Candlestick Patterns (20%)
    is_near_support = (floor > 0 and (abs(close - floor) / (close + 1e-9) <= 0.025 or close >= floor * 0.99))
    if is_near_support:
        if is_green:
            pa_sub = 82.0  # Confirmed support bounce
        else:
            pa_sub = 50.0  # Testing support floor
    else:
        if pct_change > 0:
            pa_sub = min(85.0, 58.0 + (pct_change * 4.0))
        elif pct_change == 0:
            pa_sub = 50.0
        else:
            pa_sub = max(25.0, 45.0 + (pct_change * 3.0))

    pat_lower = str(detected_pattern).lower()
    bullish_pats = ["hammer", "engulfing", "morning star", "double bottom", "inverted hammer", "piercing line"]
    bearish_pats = ["bearish engulfing", "shooting star", "evening star", "dark cloud cover", "hanging man"]

    if any(bp in pat_lower for bp in bullish_pats) and "bearish" not in pat_lower:
        pa_sub = min(100.0, pa_sub + 15.0)
    elif any(bp in pat_lower for bp in bearish_pats):
        pa_sub = max(10.0, pa_sub - 15.0)

    if floor > 0 and close < floor * 0.985:
        pa_sub = min(pa_sub, 20.0)  # Broken support floor

    # 5. Multi-Timeframe Intraday 5M RSI Confluence (10%)
    if rsi_5m_val >= 55.0:
        mtf_sub = 85.0  # Intraday buyers in control
    elif 45.0 <= rsi_5m_val < 55.0:
        mtf_sub = 65.0  # Intraday neutral / stable
    elif 35.0 <= rsi_5m_val < 45.0:
        mtf_sub = 45.0  # Intraday lag
    else:
        mtf_sub = 30.0  # Intraday oversold

    raw_score = 0.25 * trend_sub + 0.25 * mom_sub + 0.20 * vol_sub + 0.20 * pa_sub + 0.10 * mtf_sub
    return int(round(np.clip(raw_score, 10.0, 95.0), 0))


def compute_sr_levels(df: pd.DataFrame, price: float):
    """
    Standard DISPLAY Support / Resistance (user-approved method, shared with
    the Muse DSE Stock Agent app): fractal swing pivots on actual daily
    HIGH / LOW prices over the full available history (~1 year).

    - Swing high: a session whose high is the highest of itself ±3 sessions
      (strictly higher than the 3 sessions before it).
    - Swing low:  a session whose low is the lowest of itself ±3 sessions
      (strictly lower than the 3 sessions before it).
    - Support    = highest swing low  at least 1% BELOW the current price.
    - Resistance = lowest  swing high at least 1% ABOVE the current price.
    A side with no qualifying pivot returns None (UI renders "—").
    These are display levels only; the trade plan's floor/target are separate.
    Returns (support, resistance), each a float rounded to 2dp or None.
    """
    try:
        if df is None or price is None or float(price) <= 0 or len(df) < 7:
            return (None, None)
        col_map = {c: c.capitalize() for c in df.columns}
        d = df.rename(columns=col_map)
        if 'High' not in d.columns or 'Low' not in d.columns:
            return (None, None)
        highs = pd.to_numeric(d['High'], errors='coerce').values
        lows = pd.to_numeric(d['Low'], errors='coerce').values
        n = len(highs)
        price = float(price)
        swing_highs = []
        swing_lows = []
        for i in range(3, n - 3):
            h = highs[i]
            if h == h and h > 0:
                window = highs[i - 3:i + 4]
                if h >= np.nanmax(window) and h > np.nanmax(highs[i - 3:i]):
                    swing_highs.append(float(h))
            l = lows[i]
            if l == l and l > 0:
                window = lows[i - 3:i + 4]
                if l <= np.nanmin(window) and l < np.nanmin(lows[i - 3:i]):
                    swing_lows.append(float(l))
        sup_candidates = [v for v in swing_lows if v <= price * 0.99]
        res_candidates = [v for v in swing_highs if v >= price * 1.01]
        support = round(max(sup_candidates), 2) if sup_candidates else None
        resistance = round(min(res_candidates), 2) if res_candidates else None
        return (support, resistance)
    except Exception:
        return (None, None)


def evaluate_ticker(ticker: str, df_daily: pd.DataFrame, df_5m: Optional[pd.DataFrame] = None, rsi_5m_val: float = 50.0) -> Dict[str, Any]:
    """
    Single unified evaluation engine for any ticker.
    Guarantees Single Source of Truth across Card and Table views.
    
    Parameters:
        ticker: Stock symbol string (e.g. 'SQURPHARMA')
        df_daily: DataFrame containing daily OHLCV bars (minimum 10 bars recommended)
        df_5m: Optional DataFrame with intraday 5-minute bars
        rsi_5m_val: Optional pre-computed 5M RSI float
        
    Returns:
        Unified dictionary with all technical metrics, continuous score, pattern, signal, and setup_status.
    """
    if df_daily is None or len(df_daily) < 2:
        close_fallback = 0.0
        return {
            "ticker": ticker,
            "symbol": ticker,
            "close": close_fallback,
            "prev_close": close_fallback,
            "pct_change": 0.0,
            "pattern": "No Distinct Pattern",
            "pattern_bias": "Neutral",
            "score": 50,
            "signal": "HOLD",
            "setup_status": "Consolidating / Range",
            "target": close_fallback,
            "target_pct": 0.0,
            "floor": close_fallback,
            "floor_pct": 0.0,
            "rrr": 1.5,
            "rsi_1d": 50.0,
            "rsi_5m": round(rsi_5m_val, 1),
            "atr": 0.0,
            "ema_20": 0.0,
            "vol_ratio": 1.0
        }

    # Normalize column casing
    col_map = {c: c.capitalize() for c in df_daily.columns}
    df = df_daily.rename(columns=col_map).copy()

    # 1. Price metrics
    close = round(float(df['Close'].iloc[-1]), 2)
    prev_close = round(float(df['Close'].iloc[-2]), 2)
    pct_change = round(((close - prev_close) / (prev_close + 1e-9)) * 100, 2)
    
    open_p = float(df['Open'].iloc[-1]) if 'Open' in df.columns else close
    high = float(df['High'].iloc[-1]) if 'High' in df.columns else close
    low = float(df['Low'].iloc[-1]) if 'Low' in df.columns else close

    prev_open = float(df['Open'].iloc[-2]) if len(df) >= 2 and 'Open' in df.columns else open_p

    # 2. Candlestick Pattern Engine (Strict, Single Definition)
    body = abs(close - open_p)
    total_range = high - low if high != low else 1e-5
    upper_wick = high - max(open_p, close)
    lower_wick = min(open_p, close) - low
    
    pattern = "No Distinct Pattern"
    pattern_bias = "Neutral"

    # Inverted Hammer: upper shadow >= 2x body and minimal lower shadow
    if upper_wick >= 2.0 * body and lower_wick <= 0.15 * total_range and total_range > 0:
        pattern = "Inverted Hammer"
        pattern_bias = "Bullish"
    # Hammer: lower shadow >= 2x body and minimal upper shadow
    elif lower_wick >= 2.0 * body and upper_wick <= 0.15 * total_range and total_range > 0:
        pattern = "Hammer"
        pattern_bias = "Bullish"
    # Bullish Engulfing
    elif (prev_close < prev_open) and (close > open_p) and (close >= prev_open) and (open_p <= prev_close):
        pattern = "Bullish Engulfing"
        pattern_bias = "Bullish"
    # Bearish Engulfing
    elif (prev_close > prev_open) and (close < open_p) and (close <= prev_open) and (open_p >= prev_close):
        pattern = "Bearish Engulfing"
        pattern_bias = "Bearish"
    # Double Bottom (W-Pattern) in recent 25 bars
    else:
        recent_lows = df['Low'].tail(min(25, len(df))).values
        if len(recent_lows) >= 15:
            split_idx = len(recent_lows) // 2
            min_idx1 = np.argmin(recent_lows[:split_idx])
            min_idx2 = split_idx + np.argmin(recent_lows[split_idx:])
            l1, l2 = recent_lows[min_idx1], recent_lows[min_idx2]
            if abs(l1 - l2) / (l1 + 1e-9) <= 0.015 and close > max(l1, l2) * 1.02:
                pattern = "Double Bottom"
                pattern_bias = "Bullish"

    # 3. Dynamic Volatility ATR & Support / Resistance Room (Non-Static RRR)
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift(1)).abs(),
        (df['Low'] - df['Close'].shift(1)).abs()
    ], axis=1).max(axis=1)
    
    atr_series = tr.rolling(14, min_periods=min(3, len(df))).mean()
    atr = float(atr_series.iloc[-1]) if pd.notnull(atr_series.iloc[-1]) else (close * 0.025)
    if atr <= 0:
        atr = max(0.5, close * 0.02)
    
    # Calculate real structural resistance and support from historical swing peaks/troughs (60 bars)
    high_series = df['High'].tail(min(60, len(df)))
    low_series = df['Low'].tail(min(60, len(df)))
    
    # 1. Structural Resistance: Real swing highs strictly above current close (>= 1.0% above)
    real_overhead_highs = [float(h) for h in high_series.values if float(h) >= close * 1.01]
    if real_overhead_highs:
        nearest_resistance = min(real_overhead_highs)
        # If nearest high is too tight, pick secondary structural resistance
        if nearest_resistance < close * 1.015 and len(real_overhead_highs) > 1:
            higher_pivots = [h for h in real_overhead_highs if h >= close * 1.02]
            if higher_pivots:
                nearest_resistance = min(higher_pivots)
    else:
        # 52-week / multi-month breakout: dynamic upside target
        high_20 = float(high_series.tail(min(20, len(df))).max())
        nearest_resistance = max(high_20 * 1.035, close + (1.5 * atr))

    # 2. Structural Support Floor: Real swing lows strictly below current close (<= 1.0% below)
    real_downside_lows = [float(l) for l in low_series.values if float(l) <= close * 0.99]
    if real_downside_lows:
        nearest_support = max(real_downside_lows)
        # If nearest low is too tight, pick secondary structural support floor
        if nearest_support > close * 0.985 and len(real_downside_lows) > 1:
            lower_pivots = [l for l in real_downside_lows if l <= close * 0.98]
            if lower_pivots:
                nearest_support = max(lower_pivots)
    else:
        ema_20_series = df['Close'].ewm(span=20, adjust=False).mean()
        ema_20_val = float(ema_20_series.iloc[-1]) if pd.notnull(ema_20_series.iloc[-1]) else close * 0.98
        nearest_support = min(ema_20_val, close - (1.0 * atr))

    target = round(nearest_resistance, 2)
    floor = round(nearest_support, 2)

    # Safety bounds (guarantee floor < close < target with healthy margin)
    if floor >= close:
        floor = round(close * 0.965, 2)
    if target <= close:
        target = round(close * 1.045, 2)

    target_pct = round(((target - close) / (close + 1e-9)) * 100, 2)
    floor_pct = round(((floor - close) / (close + 1e-9)) * 100, 2)
    
    risk = max(0.05, close - floor)
    reward = max(0.05, target - close)
    dynamic_rrr = round(reward / risk, 2)

    # 4. Continuous Normalized Composite Score (0 - 100)
    score = calculate_composite_score(
        df_daily=df,
        df_5m=df_5m,
        rsi_5m_val=rsi_5m_val,
        detected_pattern=pattern,
        floor=floor,
        target=target
    )

    # 5. Directional Next Move Vector
    next_move = get_accurate_next_move(df_daily=df, ticker=ticker, floor=floor, target=target)

    # 6. Strict Quantitative Signal Thresholds & Directional Harmonization
    # Guarantees zero contradiction between Next Move (direction) and Signal!
    if next_move["direction_text"] == "উর্ধমুখী (Bullish)":
        if score >= 75:
            signal = "STRONG BUY"
            setup_status = "Bullish Breakout"
        elif score >= 60:
            signal = "BUY"
            setup_status = "Bullish Setup"
        else:
            signal = "HOLD"
            setup_status = "Consolidating / Range"
    elif next_move["direction_text"] == "নিম্নমুখী (Bearish)":
        if score <= 30 or close < floor * 0.985:
            signal = "STRONG SELL"
            setup_status = "Severe Breakdown"
        elif score <= 45:
            signal = "SELL"
            setup_status = "Bearish Breakdown"
        else:
            signal = "HOLD"
            setup_status = "Consolidating / Range"
    else:  # Range / Consolidation
        if score >= 75:
            signal = "STRONG BUY"
            setup_status = "Bullish Breakout"
        elif score >= 60:
            signal = "BUY"
            setup_status = "Bullish Setup"
        elif score >= 35:
            signal = "HOLD"
            setup_status = "Consolidating / Range"
        else:
            signal = "SELL"
            setup_status = "Bearish Breakdown"

    # 6b. Pattern-bias consistency cap: a bearish candlestick reversal detected
    # above (e.g. Bearish Engulfing) must never carry a BUY-side signal, no
    # matter how the score / next-move branches above resolved. The verdict is
    # capped at HOLD until a later bar invalidates the pattern.
    if pattern_bias == "Bearish" and "BUY" in signal:
        signal = "HOLD"
        setup_status = "Consolidating / Range"

    rsi_1d = calculate_rsi(df['Close'], period=14)
    ema_20_val = float(df['Close'].ewm(span=20, adjust=False).mean().iloc[-1])
    
    vol_ratio = 1.0
    if 'Volume' in df.columns:
        vol_ma_val = float(df['Volume'].rolling(20, min_periods=min(3, len(df))).mean().iloc[-1])
        vol_ratio = float(df['Volume'].iloc[-1] / (vol_ma_val + 1e-9)) if vol_ma_val > 0 else 1.0

    return {
        "ticker": ticker,
        "symbol": ticker,
        "close": close,
        "prev_close": prev_close,
        "pct_change": pct_change,
        "pattern": pattern,
        "pattern_bias": pattern_bias,
        "score": score,
        "signal": signal,
        "setup_status": setup_status,
        "target": target,
        "target_pct": target_pct,
        "downside_target": round(floor * 0.98, 2),
        "downside_target2": round(floor * 0.95, 2),
        "floor": floor,
        "floor_pct": floor_pct,
        "rrr": dynamic_rrr,
        "rsi_1d": round(rsi_1d, 1),
        "rsi_5m": round(rsi_5m_val, 1),
        "atr": round(atr, 2),
        "ema_20": round(ema_20_val, 2),
        "vol_ratio": round(vol_ratio, 2),
        "next_move": next_move
    }


# ---------------------------------------------------------------------------
# 6. Comprehensive Multi-Breakout & Investment Horizon Classification Engine
# ---------------------------------------------------------------------------

import requests
import urllib3
import concurrent.futures

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

HTTP_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Referer': 'https://stocknow.com.bd/'
}

def evaluate_stock_breakout_and_horizon(
    sym: str,
    df_daily: pd.DataFrame,
    quote_info: Optional[Dict[str, Any]] = None,
    rsi_5m_val: float = 50.0
) -> Optional[Dict[str, Any]]:
    """
    Evaluates a stock for ALL technical breakouts, moving average regimes,
    volume surges, and classifies investment horizon as Short-Term vs Long-Term.
    Grounded 100% in authentic price action and mathematical indicator signals.
    """
    if df_daily is None or len(df_daily) < 10:
        return None

    # Normalize columns
    col_map = {c: str(c).lower().strip() for c in df_daily.columns}
    df = df_daily.rename(columns=col_map).copy()
    
    for c in ['open', 'high', 'low', 'close', 'volume']:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
            
    df = df[(df['open'] > 0) & (df['high'] > 0) & (df['low'] > 0) & (df['close'] > 0)].sort_index()
    if len(df) < 10:
        return None

    q = quote_info or {}
    sym = sym.upper().strip()
    name = q.get("name") or f"{sym} Limited"
    category = q.get("category") or "A"
    sector = q.get("sector") or "Main Board"

    close_s = df['close']
    high_s = df['high']
    low_s = df['low']
    vol_s = df['volume']

    cur_c = round(float(close_s.iloc[-1]), 2)
    prev_c = round(float(close_s.iloc[-2]), 2) if len(close_s) >= 2 else cur_c
    open_p = float(df['open'].iloc[-1])
    high_p = float(high_s.iloc[-1])
    low_p = float(low_s.iloc[-1])
    cur_vol = float(vol_s.iloc[-1])

    chg_val = round(cur_c - prev_c, 2)
    chg_pct = round((chg_val / (prev_c + 1e-9)) * 100, 2)

    # 1. Moving Averages
    ema20_s = close_s.ewm(span=20, adjust=False).mean()
    ema50_s = close_s.ewm(span=50, adjust=False).mean()
    sma200_s = close_s.rolling(200, min_periods=min(30, len(df))).mean()

    ema20 = float(ema20_s.iloc[-1])
    ema50 = float(ema50_s.iloc[-1]) if len(df) >= 20 else ema20
    sma200 = float(sma200_s.iloc[-1]) if len(df) >= 30 else ema50

    # 2. RSI 14
    delta = close_s.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    loss = (-1 * delta.clip(upper=0)).ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = gain / (loss + 1e-9)
    rsi_s = 100.0 - (100.0 / (1.0 + rs))
    rsi = float(rsi_s.iloc[-1]) if not pd.isna(rsi_s.iloc[-1]) else 50.0
    rsi_prev = float(rsi_s.iloc[-2]) if len(rsi_s) >= 2 and not pd.isna(rsi_s.iloc[-2]) else rsi

    # 3. MACD
    ema12_s = close_s.ewm(span=12, adjust=False).mean()
    ema26_s = close_s.ewm(span=26, adjust=False).mean()
    macd_line_s = ema12_s - ema26_s
    signal_line_s = macd_line_s.ewm(span=9, adjust=False).mean()
    macd_hist_s = macd_line_s - signal_line_s
    macd_cur = float(macd_line_s.iloc[-1])
    sig_cur = float(signal_line_s.iloc[-1])
    hist_cur = float(macd_hist_s.iloc[-1])
    hist_prev = float(macd_hist_s.iloc[-2]) if len(macd_hist_s) >= 2 else hist_cur

    # 4. Volume SMA 20 & Multiplier
    vol_sma20 = float(vol_s.rolling(20, min_periods=min(3, len(vol_s))).mean().iloc[-1])
    vol_ratio = (cur_vol / vol_sma20) if vol_sma20 > 0 else 1.0

    # 5. ATR 14
    tr = pd.concat([high_s - low_s, (high_s - close_s.shift(1)).abs(), (low_s - close_s.shift(1)).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14, min_periods=3).mean().iloc[-1])
    if pd.isna(atr) or atr <= 0:
        atr = max(0.5, cur_c * 0.02)

    # 6. Bollinger Bands & Squeeze Detection
    std20 = float(close_s.rolling(20, min_periods=min(5, len(close_s))).std().iloc[-1]) if len(close_s) >= 5 else (cur_c * 0.02)
    bb_upper = ema20 + (2.0 * std20)
    bb_lower = ema20 - (2.0 * std20)
    bb_width = (bb_upper - bb_lower) / (ema20 + 1e-9)

    # -------------------------------------------------------------
    # 7. Comprehensive Breakout Detection Engine
    # -------------------------------------------------------------
    high_20d = float(high_s.iloc[-21:-1].max()) if len(high_s) >= 21 else float(high_s.max())
    is_breakout_20d = (cur_c >= high_20d * 0.998)

    high_52w = float(high_s.tail(min(240, len(df))).iloc[:-1].max()) if len(df) >= 30 else high_20d
    is_breakout_52w = (cur_c >= high_52w * 0.995)

    is_vol_surge = (vol_ratio >= 1.35 and chg_pct >= 0)
    is_golden_cross = (ema50 > sma200 and cur_c > ema50)
    is_above_emas = (cur_c >= ema20 and ema20 >= ema50)
    is_bb_breakout = (cur_c >= bb_upper * 0.995 and vol_ratio >= 1.2)
    is_macd_crossover = (macd_cur > sig_cur and (hist_cur > 0 or hist_cur > hist_prev))
    is_rsi_momentum = (52.0 <= rsi <= 76.0 and rsi >= rsi_prev)
    is_oversold_bounce = (rsi < 36.0 and chg_pct > 0)

    # Candlestick triggers
    body = abs(cur_c - open_p)
    candle_range = max(high_p - low_p, 1e-5)
    lower_wick = min(open_p, cur_c) - low_p
    upper_wick = high_p - max(open_p, cur_c)
    prev_open = float(df['open'].iloc[-2]) if len(df) >= 2 else open_p

    is_hammer = (lower_wick >= 2.0 * max(body, 0.01 * candle_range)) and (upper_wick <= 0.12 * candle_range)
    is_bullish_engulfing = (prev_c < prev_open) and (cur_c > open_p) and (cur_c >= prev_open) and (open_p <= prev_c)
    
    # Collect All Breakout Indicators
    breakout_triggers = []
    if is_breakout_52w:
        breakout_triggers.append(f"🌟 52W High Breakout (Tk {high_52w:.2f})")
    elif is_breakout_20d:
        breakout_triggers.append(f"🚀 20D Resistance Breakout (Tk {high_20d:.2f})")

    if is_vol_surge:
        breakout_triggers.append(f"📊 Institutional Volume Surge ({vol_ratio:.2f}x Avg)")
    if is_bb_breakout:
        breakout_triggers.append(f"🗜️ Bollinger Band Upper Breakout (Tk {bb_upper:.2f})")
    if is_golden_cross:
        breakout_triggers.append("⚔️ Golden Cross (EMA50 > SMA200)")
    elif is_above_emas:
        breakout_triggers.append("📈 Bullish Structural MA Alignment")
    if is_macd_crossover:
        breakout_triggers.append("🔀 MACD Bullish Golden Crossover")
    if is_rsi_momentum:
        breakout_triggers.append(f"⚡ RSI Momentum Expansion ({rsi:.1f})")
    elif is_oversold_bounce:
        breakout_triggers.append(f"🌊 Oversold Demand Rebound (RSI {rsi:.1f})")
    if is_bullish_engulfing:
        breakout_triggers.append("🕯️ Bullish Engulfing Candle")
    elif is_hammer:
        breakout_triggers.append("🕯️ Hammer Reversal at Support")

    # -------------------------------------------------------------
    # 8. Composite Quantitative Scoring (0 to 100)
    # -------------------------------------------------------------
    score = 35
    if cur_c >= ema20: score += 15
    if ema20 >= ema50: score += 10
    if is_golden_cross: score += 10
    if 50.0 <= rsi <= 68.0: score += 15
    elif is_oversold_bounce: score += 15
    elif 68.0 < rsi <= 76.0: score += 10
    if vol_ratio >= 2.0: score += 15
    elif vol_ratio >= 1.3: score += 10
    elif vol_ratio >= 1.0: score += 5
    if is_breakout_20d: score += 15
    if is_breakout_52w: score += 10
    if is_macd_crossover: score += 10
    if is_bullish_engulfing or is_hammer: score += 10
    if chg_pct > 0: score += min(5, int(chg_pct * 2))

    score = int(min(100, max(10, score)))

    # -------------------------------------------------------------
    # 9. Investment Horizon Classification (Short-Term vs Long-Term)
    # -------------------------------------------------------------
    is_short_term = (
        (vol_ratio >= 1.30 or is_breakout_20d or rsi >= 60.0 or is_bullish_engulfing or is_hammer)
        and not (is_golden_cross and vol_ratio < 1.25 and 45.0 <= rsi <= 56.0 and cur_c < high_20d * 0.98)
    )

    if is_short_term:
        horizon_code = "SHORT_TERM"
        horizon_badge = "⚡ SHORT-TERM (Swing / Momentum: 3–15 Days)"
        horizon_title = "SHORT-TERM SWING"
        horizon_color = "#0284c7"
        horizon_bg = "#eff6ff"
        horizon_border = "#bfdbfe"
        timeframe = "3 – 15 Trading Days"
        
        # Short-term Targets & Tighter ATR Stop Loss
        entry_low = round(cur_c * 0.99, 2)
        entry_high = round(cur_c * 1.01, 2)
        t1 = round(cur_c + max(1.5 * atr, cur_c * 0.045), 2)
        t2 = round(cur_c + max(2.8 * atr, cur_c * 0.095), 2)
        sl = round(max(0.1, cur_c - max(1.2 * atr, cur_c * 0.03)), 2)
        
        t1_pct = round(((t1 - cur_c) / cur_c) * 100, 1)
        t2_pct = round(((t2 - cur_c) / cur_c) * 100, 1)
        sl_pct = round(((sl - cur_c) / cur_c) * 100, 1)
        
        order_cmd = "🟢 EXECUTE SWING BUY ORDER" if score >= 75 else "🟡 ACCUMULATE ON DIP"
        thesis = (
            f"স্বল্পমেয়াদী সুইং ও মোমেন্টাম ব্রেকআউট সেটআপ। শেয়ারটিতে শক্তিশালী ভলিউম প্রেসার ({vol_ratio:.1f}x) "
            f"ও মোমেন্টাম (RSI: {rsi:.1f}) সক্রিয় রয়েছে। আগামী ৩-১৫ দিনের মধ্যে প্রথম টার্গেট {t1:.2f} (+{t1_pct}%) "
            f"এবং দ্বিতীয় টার্গেট {t2:.2f} (+{t2_pct}%)-এ প্রফিট বুকিং লক্ষ্য।"
        )
    else:
        horizon_code = "LONG_TERM"
        horizon_badge = "🏛️ LONG-TERM (Structural Growth: 1–6 Months)"
        horizon_title = "LONG-TERM GROWTH"
        horizon_color = "#7c3aed"
        horizon_bg = "#f5f3ff"
        horizon_border = "#ddd6fe"
        timeframe = "1 – 6 Months"
        
        # Long-term Targets & Structural Support Stop Loss
        entry_low = round(cur_c * 0.985, 2)
        entry_high = round(cur_c * 1.015, 2)
        t1 = round(cur_c + max(2.5 * atr, cur_c * 0.12), 2)
        t2 = round(cur_c + max(5.0 * atr, cur_c * 0.28), 2)
        sl = round(max(0.1, min(ema50 * 0.98, cur_c - max(2.0 * atr, cur_c * 0.065))), 2)
        
        t1_pct = round(((t1 - cur_c) / cur_c) * 100, 1)
        t2_pct = round(((t2 - cur_c) / cur_c) * 100, 1)
        sl_pct = round(((sl - cur_c) / cur_c) * 100, 1)
        
        order_cmd = "🟢 POSITION ACCUMULATION BUY" if score >= 75 else "🟡 STRATEGIC ACCUMULATION"
        thesis = (
            f"দীর্ঘমেয়াদী কাঠামোগত আপট্রেন্ড ও একুমুলেশন সেটআপ (EMA50 > SMA200 গোল্ডেন ক্রস, স্বাস্থ্যকর RSI: {rsi:.1f})। "
            f"কোম্পানিটির শক্তিশালি সাপোর্ট বেস তৈরি হয়েছে। ১-৬ মাসের মেয়াদে বড় লক্ষ্যমাত্রা {t1:.2f} (+{t1_pct}%) থেকে "
            f"{t2:.2f} (+{t2_pct}%) অর্জনের জন্য পজিশনাল হোল্ডিং অনুকূল।"
        )

    risk = max(0.05, cur_c - sl)
    reward = max(0.05, t1 - cur_c)
    rrr = round(reward / risk, 2)

    return {
        "symbol": sym,
        "ticker": sym,
        "name": name,
        "category": category,
        "sector": sector,
        "ltp": cur_c,
        "prev_close": prev_c,
        "change": chg_val,
        "pct_change": chg_pct,
        "volume": cur_vol,
        "vol_sma20": int(vol_sma20),
        "vol_ratio": round(vol_ratio, 2),
        "rsi": round(rsi, 1),
        "rsi_5m": round(rsi_5m_val, 1),
        "ema20": round(ema20, 2),
        "ema50": round(ema50, 2),
        "sma200": round(sma200, 2),
        "atr": round(atr, 2),
        "score": score,
        "order_command": order_cmd,
        "is_breakout": (is_breakout_20d or is_breakout_52w or is_vol_surge or is_bb_breakout or is_golden_cross),
        "is_breakout_20d": is_breakout_20d,
        "is_breakout_52w": is_breakout_52w,
        "is_vol_surge": is_vol_surge,
        "is_golden_cross": is_golden_cross,
        "breakout_triggers": breakout_triggers,
        "breakout_tag": " • ".join(breakout_triggers) if breakout_triggers else "Baseline Technical Support",
        "horizon_code": horizon_code,
        "horizon_badge": horizon_badge,
        "horizon_title": horizon_title,
        "horizon_color": horizon_color,
        "horizon_bg": horizon_bg,
        "horizon_border": horizon_border,
        "timeframe": timeframe,
        "entry_zone": f"{entry_low:.2f} – {entry_high:.2f}",
        "entry_price": cur_c,
        "target1": t1,
        "target1_pct": t1_pct,
        "target2": t2,
        "target2_pct": t2_pct,
        "stop_loss": sl,
        "stop_loss_pct": sl_pct,
        "rrr": rrr,
        "thesis": thesis
    }


def fetch_and_evaluate_single_stock(
    sym: str,
    quotes_dict: Dict[str, Any],
    history_cache: Optional[Dict[str, pd.DataFrame]] = None
) -> Optional[Dict[str, Any]]:
    """
    Worker task: Fetches authentic OHLCV for a single ticker and runs complete breakout & horizon evaluation.
    """
    try:
        q = quotes_dict.get(sym, {})
        ltp = float(q.get("close") or q.get("ltp") or 0.0)
        if ltp <= 0:
            return None

        # Check local cache first
        df = history_cache.get(sym) if history_cache else None
        if df is None or len(df) < 10:
            sym_query = "LHB" if sym in ["LHBL", "LAFSURCEML"] else sym
            url = f"https://stocknow.com.bd/api/v1/instruments/{sym_query}/history?data2=true&resolution=1D"
            res = requests.get(url, headers=HTTP_HEADERS, verify=False, timeout=5)
            if res.status_code == 200:
                data = res.json()
                if isinstance(data, list) and len(data) >= 6 and len(data[0]) >= 10:
                    opens, highs, lows, closes, vols, timestamps = data[0], data[1], data[2], data[3], data[4], data[5]
                    n = len(closes)
                    df = pd.DataFrame({
                        'open': [float(x) for x in opens[:n]],
                        'high': [float(x) for x in highs[:n]],
                        'low': [float(x) for x in lows[:n]],
                        'close': [float(x) for x in closes[:n]],
                        'volume': [float(x) for x in vols[:n]],
                    }, index=pd.to_datetime([int(ts) for ts in timestamps[:n]], unit='s'))
                    df = df[(df['open'] > 0) & (df['high'] > 0) & (df['low'] > 0) & (df['close'] > 0)].sort_index()

        if df is None or len(df) < 10:
            return None

        # Incorporate live price into last bar
        high_val = float(q.get("high") or ltp)
        low_val = float(q.get("low") or ltp)
        vol_val = float(q.get("volume") or 0.0)
        if len(df) > 0 and ltp > 0:
            latest_idx = df.index[-1]
            df.loc[latest_idx, 'high'] = max(float(df.loc[latest_idx, 'high']), high_val, ltp)
            df.loc[latest_idx, 'low'] = min(float(df.loc[latest_idx, 'low']) if float(df.loc[latest_idx, 'low']) > 0 else ltp, low_val, ltp)
            df.loc[latest_idx, 'close'] = ltp
            if vol_val > 0:
                df.loc[latest_idx, 'volume'] = max(float(df.loc[latest_idx, 'volume']), vol_val)

        return evaluate_stock_breakout_and_horizon(sym, df, quote_info=q)
    except Exception:
        return None


def screen_entire_market(
    quotes_dict: Dict[str, Any],
    min_volume: int = 0,
    min_trades: int = 0,
    max_workers: int = 24
) -> Dict[str, Any]:
    """
    Full Universe Market Screener:
    Concurrently scans all actively traded stocks across Dhaka Stock Exchange,
    identifies all technical breakouts, and delivers the Top 15 Cream Items.
    """
    if not quotes_dict:
        return {
            "all_screened": [],
            "cream_15": [],
            "breakout_stocks": [],
            "short_term_picks": [],
            "long_term_picks": [],
            "summary": {"total_screened": 0, "total_breakouts": 0, "short_term_count": 0, "long_term_count": 0}
        }

    # Filter active tickers with valid prices
    candidate_symbols = [
        s for s, q in quotes_dict.items()
        if float(q.get("close") or q.get("ltp") or 0.0) > 0
        and len(s) > 1
        and float(q.get("volume") or 0.0) >= min_volume
        and int(q.get("trades") or 0) >= min_trades
    ]

    all_evaluated = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_sym = {
            executor.submit(fetch_and_evaluate_single_stock, sym, quotes_dict): sym
            for sym in candidate_symbols
        }
        for future in concurrent.futures.as_completed(future_to_sym):
            try:
                res = future.result()
                if res is not None and res.get("ltp", 0) > 0:
                    all_evaluated.append(res)
            except Exception:
                pass

    # Sort all evaluated stocks by Score descending, then by Volume Ratio and Breakout Conviction
    all_evaluated.sort(key=lambda x: (x.get("score", 0), x.get("vol_ratio", 0), len(x.get("breakout_triggers", []))), reverse=True)

    # Separate Breakouts, Short-term, and Long-term sets
    breakout_stocks = [s for s in all_evaluated if s.get("is_breakout")]
    short_term_picks = [s for s in all_evaluated if s.get("horizon_code") == "SHORT_TERM"]
    long_term_picks = [s for s in all_evaluated if s.get("horizon_code") == "LONG_TERM"]

    # Select the 15 Cream Items across the entire market
    cream_15 = all_evaluated[:15]

    return {
        "all_screened": all_evaluated,
        "cream_15": cream_15,
        "breakout_stocks": breakout_stocks,
        "short_term_picks": short_term_picks,
        "long_term_picks": long_term_picks,
        "summary": {
            "total_screened": len(all_evaluated),
            "total_breakouts": len(breakout_stocks),
            "short_term_count": len(short_term_picks),
            "long_term_count": len(long_term_picks)
        }
    }


# ==============================================================================
# DEEP QUANTITATIVE BENGALI AUDIT ENGINE (HUMAN-LIKE TOTAL ANALYSIS)
# ==============================================================================

BN_MONTHS = {
    1: "জানুয়ারি", 2: "ফেব্রুয়ারি", 3: "মার্চ", 4: "এপ্রিল",
    5: "মে", 6: "জুন", 7: "জুলাই", 8: "আগস্ট",
    9: "সেপ্টেম্বর", 10: "অক্টোবর", 11: "নভেম্বর", 12: "ডিসেম্বর"
}

BN_DIGITS = {
    '0': '০', '1': '১', '2': '২', '3': '৩', '4': '৪',
    '5': '৫', '6': '৬', '7': '৭', '8': '৮', '9': '৯'
}

def to_bn_num(val) -> str:
    """Converts English numbers/strings to authentic Bengali numerals."""
    s = str(val)
    for en, bn in BN_DIGITS.items():
        s = s.replace(en, bn)
    return s

def format_bn_day_month(dt_val) -> str:
    """Formats datetime/timestamp to '১৩ অক্টোবর' format."""
    try:
        day_str = to_bn_num(dt_val.day)
        m_str = BN_MONTHS.get(dt_val.month, "")
        return f"{day_str} {m_str}".strip()
    except Exception:
        return str(dt_val)

def generate_deep_bengali_stock_audit(
    sym: str,
    df: pd.DataFrame,
    live_quote: Optional[Dict[str, Any]] = None,
    setup_info: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Institutional Pro-Stock Analyzer & Quantitative Bengali Audit Engine:
    1. Mathematical Breakout Engine: Resistance, Support, Spread, Distance to Breakout (Tk & %), Required VMA Multiple.
    2. Zero-Contradiction Verification: Strict alignment between headline bias and technical price-action state.
    3. Volume Price Analysis (VPA): 20-Day VMA benchmark, institutional accumulation vs. distribution vs. fakeout warning.
    4. Intraday Order Flow & Wick Geometry: Close Location Index (CLI), buyer vs. seller absorption.
    5. Actionable Systematic Trade Setup: Entry zone, strict stop-loss, Target 1, Target 2, and exact RRR.
    """
    if df is None or len(df) < 5:
        return {
            "symbol": sym,
            "is_good_sign": False,
            "is_bearish": True,
            "verdict_badge": "⚪ পর্যালোচনায় অপর্যাপ্ত ডাটা",
            "verdict_color": "#64748b",
            "headline": "পর্যালোচনার জন্য পর্যাপ্ত ঐতিহাসিক লেনদেন ডাটা পাওয়া যায়নি।",
            "pillar1": "তথ্য অপ্রতুল।",
            "pillar2": "তথ্য অপ্রতুল।",
            "pillar3": "তথ্য অপ্রতুল।",
            "pillar4": "তথ্য অপ্রতুল।",
            "recent_rows": [],
            "table_html": "<p style='color:#64748b;'>তথ্য অপ্রতুল</p>",
            "analysis_html": "<p style='color:#64748b;'>তথ্য অপ্রতুল</p>",
            "floor_val": 0.0, "floor_pct": 0.0,
            "target_val": 0.0, "target_pct": 0.0,
            "score_val": 50, "signal_val": "HOLD"
        }

    df_sorted = df.copy().sort_index(ascending=True)

    # Sync live quote to the latest date if provided
    if live_quote and live_quote.get("ltp", 0) > 0:
        latest_idx = df_sorted.index[-1]
        df_sorted.loc[latest_idx, 'close'] = float(live_quote["ltp"])
        if live_quote.get("high", 0) > 0:
            df_sorted.loc[latest_idx, 'high'] = max(df_sorted.loc[latest_idx, 'high'], float(live_quote["high"]))
        if live_quote.get("low", 0) > 0:
            df_sorted.loc[latest_idx, 'low'] = min(df_sorted.loc[latest_idx, 'low'], float(live_quote["low"]))
        if live_quote.get("volume", 0) > 0:
            df_sorted.loc[latest_idx, 'volume'] = float(live_quote["volume"])

    # Slice recent 6-7 sessions
    recent_len = min(7, len(df_sorted))
    recent_slice = df_sorted.tail(recent_len).copy()

    recent_rows = []
    closes = recent_slice['close'].tolist()
    volumes = recent_slice['volume'].tolist()
    opens = recent_slice['open'].tolist()
    highs = recent_slice['high'].tolist()
    lows = recent_slice['low'].tolist()
    dates = recent_slice.index.tolist()

    for i in range(1, len(recent_slice)):
        prev_c = closes[i-1]
        curr_c = closes[i]
        curr_vol = volumes[i]
        curr_open = opens[i]
        curr_h = highs[i]
        curr_l = lows[i]
        chg = curr_c - prev_c
        pct = (chg / prev_c) * 100.0 if prev_c > 0 else 0.0
        val_cr = (curr_c * curr_vol) / 10000000.0
        dt_obj = dates[i]
        
        recent_rows.append({
            "date_obj": dt_obj,
            "date_str": format_bn_day_month(dt_obj),
            "day_bn": to_bn_num(dt_obj.day),
            "month_bn": BN_MONTHS.get(dt_obj.month, ""),
            "open": curr_open,
            "high": curr_h,
            "low": curr_l,
            "close": curr_c,
            "change": chg,
            "pct_change": pct,
            "volume": int(curr_vol),
            "value_cr": val_cr
        })

    if not recent_rows:
        return {"symbol": sym, "is_good_sign": False, "headline": "ডাটা পর্যাপ্ত নয়"}

    last_rec = recent_rows[-1]
    last_date_full = last_rec["date_str"]
    last_close = last_rec["close"]
    last_pct = last_rec["pct_change"]
    last_vol = last_rec["volume"]
    last_val_cr = last_rec["value_cr"]

    # 20-Day VMA Benchmark
    vol_history = df_sorted['volume'].iloc[-22:-1] if len(df_sorted) >= 22 else df_sorted['volume'].iloc[:-1]
    avg_vol_20 = float(vol_history.mean()) if len(vol_history) > 0 else float(last_vol)
    vol_ratio = last_vol / max(1.0, avg_vol_20)

    # Streak detection
    consec_neg = 0
    consec_pos = 0
    streak_dates = []
    for r in reversed(recent_rows):
        if r["pct_change"] < -0.05:
            if consec_pos == 0:
                consec_neg += 1
                streak_dates.insert(0, r)
            else:
                break
        elif r["pct_change"] > 0.05:
            if consec_neg == 0:
                consec_pos += 1
                streak_dates.insert(0, r)
            else:
                break
        else:
            break

    # Setup targets and floors — SSOT: when a unified payload (setup_info) is
    # supplied, EVERY displayed trade level comes from it, including Target 2
    # and the RRR. The old local shortcuts (Target 2 = Target 1 x 1.05 and
    # RRR = |target_pct / floor_pct|) produced a second, conflicting set of
    # numbers vs the board card (e.g. board Target 2 Tk 72.32 vs audit 73.40).
    floor_val = float(setup_info.get("floor", round(last_close * 0.97, 2))) if setup_info else round(last_close * 0.97, 2)
    target_val = float(setup_info.get("target", round(last_close * 1.06, 2))) if setup_info else round(last_close * 1.06, 2)
    if setup_info and setup_info.get("target2"):
        target_val2 = float(setup_info["target2"])
    else:
        target_val2 = round(target_val * 1.05, 2)
    score_val = int(setup_info.get("score", 50)) if setup_info else 50
    signal_val = str(setup_info.get("signal", "HOLD")) if setup_info else "HOLD"
    floor_pct = round(((floor_val - last_close) / last_close) * 100.0, 1) if last_close > 0 else -3.0
    target_pct = round(((target_val - last_close) / last_close) * 100.0, 1) if last_close > 0 else 6.0
    target_pct2 = round(((target_val2 - last_close) / last_close) * 100.0, 1) if last_close > 0 else 11.0
    if setup_info and setup_info.get("rrr"):
        rrr_val = round(float(setup_info["rrr"]), 1)
    elif setup_info and setup_info.get("rr1"):
        rrr_val = round(float(setup_info["rr1"]), 1)
    else:
        rrr_val = round(abs(target_pct / floor_pct), 1) if abs(floor_pct) > 0 else 2.0

    # ------------------ BREAKOUT MATHEMATICAL ENGINE ------------------ #
    recent_high = max(r["high"] for r in recent_rows)
    recent_low = min(r["low"] for r in recent_rows)
    high_20 = float(df_sorted['high'].iloc[-20:].max()) if len(df_sorted) >= 20 else recent_high
    low_20 = float(df_sorted['low'].iloc[-20:].min()) if len(df_sorted) >= 20 else recent_low

    res_level = round(max(high_20, recent_high), 2)
    sup_level = round(min(low_20, recent_low), 2)
    range_spread = round(res_level - sup_level, 2)
    range_spread_pct = round((range_spread / sup_level) * 100.0, 2) if sup_level > 0 else 0.0

    dist_to_bo = round(((res_level - last_close) / res_level) * 100.0, 2)
    dist_to_sup = round(((last_close - sup_level) / last_close) * 100.0, 2) if last_close > 0 else 0.0
    bo_req_vol = int(avg_vol_20 * 1.25)

    is_breakout_confirmed = (last_close >= res_level) and (vol_ratio >= 1.15)
    is_low_vol_breakout = (last_close >= res_level) and (vol_ratio < 1.15)
    is_testing_breakout = (last_close < res_level) and (dist_to_bo <= 1.5)
    is_breakdown = (last_close <= sup_level) or (consec_neg >= 3 and last_pct < -0.5)
    is_low_vol_rally = (last_pct > 0) and (vol_ratio < 0.85) and not is_breakout_confirmed

    # ------------------ 100% MATHEMATICALLY COHERENT VERDICT & HEADLINE ------------------ #
    if is_breakout_confirmed:
        verdict_badge = "🚀 নিশ্চিত ব্রেকআউট (Confirmed Breakout)"
        verdict_color = "#16a34a"
        headline = f"🚀 সফল ভলিউম ব্রেকআউট নিশ্চিত! চার্ট ও লিকুইডিটি ক্যালকুলেশন অনুযায়ী {sym} সফলভাবে রেজিস্ট্যান্স ভেঙে উচ্চতর আপট্রেন্ডে প্রবেশ করেছে:"
        is_bullish = True; is_bearish = False
    elif is_testing_breakout:
        verdict_badge = "⚡ ব্রেকআউট টেস্ট (Testing Breakout)"
        verdict_color = "#0284c7"
        headline = f"⚡ ব্রেকআউটের দ্বারপ্রান্তে অবস্থান করছে! {sym} কি-রেজিস্ট্যান্সের অতি সন্নিকটে পৌঁছেছে, তবে টেকসই ব্রেকআউট নিশ্চিত হতে ভলিউম কনফার্মেশন প্রয়োজন:"
        is_bullish = True; is_bearish = False
    elif is_low_vol_breakout:
        verdict_badge = "⚠️ লো-ভলিউম ফেকআউট সতর্কতা (Fakeout Warning)"
        verdict_color = "#d97706"
        headline = f"⚠️ লো-ভলিউম সতর্কবার্তা: {sym}-এর প্রাইস রেজিস্ট্যান্স স্পর্শ বা অতিক্রম করলেও ভলিউম আশানুরূপ ছিল না, ফলে সাময়িক ফেকআউটের ঝুঁকি থাকায় অতিরিক্ত মূল্যে চেজ করা অনুচিত:"
        is_bullish = False; is_bearish = False
    elif is_breakdown or (consec_neg >= 2 and last_pct < 0):
        verdict_badge = "🚨 বিক্রির চাপ ও ডাউনট্রেন্ড (Bearish Trend)"
        verdict_color = "#dc2626"
        headline = f"🚨 ডাউনট্রেন্ড ও বিক্রির চাপ বজায় রয়েছে! চার্ট ও ভলিউম ডেটায় বিক্রেতাদের আগ্রাসন ও লিকুইডিটি ড্রেনেজের স্পষ্ট লক্ষণ ধরা পড়ছে:"
        is_bullish = False; is_bearish = True
    elif consec_pos >= 2 and last_pct > 0 and vol_ratio >= 0.9:
        verdict_badge = "📈 সুস্থ ধারাবাহিক আপট্রেন্ড (Bullish Momentum)"
        verdict_color = "#16a34a"
        headline = f"📈 সুস্থ ও ধারাবাহিক আপট্রেন্ড গতিশীল রয়েছে! বায়ারদের সক্রিয় সমর্থনে প্রতিটি সেশনে উচ্চতর ভ্যালু তৈরি হচ্ছে:"
        is_bullish = True; is_bearish = False
    elif is_low_vol_rally:
        verdict_badge = "⚠️ লো-ভলিউম রিবাউন্ড (Low Volume Rally)"
        verdict_color = "#d97706"
        headline = f"⚠️ লো-ভলিউম সতর্কবার্তা: সাম্প্রতিক সেশনে {sym}-এর দাম সামান্য বাড়লেও প্রাতিষ্ঠানিক ভলিউমের ব্যাপক ঘাটতি রয়েছে, যা টেকসই না-ও হতে পারে:"
        is_bullish = False; is_bearish = False
    else:
        verdict_badge = "⚖️ রেঞ্জবাউন্ড কনসলিডেশন (Rangebound Consolidation)"
        verdict_color = "#475569"
        headline = f"⚖️ {sym} বর্তমানে একটি সুনির্দিষ্ট রেঞ্জে কনসলিডেশন করছে। স্পষ্ট কোনো একপাক্ষিক ব্রেকআউট না হওয়া পর্যন্ত তাড়াহুড়ো না করে সতর্ক পর্যবেক্ষণ প্রয়োজন:"
        is_bullish = False; is_bearish = False

    # ------------------ PILLAR 1: BREAKOUT MATHEMATICS & PRICE ACTION ------------------ #
    res_bn = to_bn_num(f"{res_level:.2f}")
    sup_bn = to_bn_num(f"{sup_level:.2f}")
    spread_bn = to_bn_num(f"{range_spread:.2f}")
    spread_pct_bn = to_bn_num(f"{range_spread_pct:.1f}%")
    close_bn = to_bn_num(f"{last_close:.2f}")
    dist_bo_bn = to_bn_num(f"{abs(dist_to_bo):.2f}%")
    req_vol_bn = to_bn_num(f"{bo_req_vol:,}")
    act_vol_bn = to_bn_num(f"{last_vol:,}")
    vol_ratio_bn = to_bn_num(f"{vol_ratio:.2f}")

    if is_breakout_confirmed:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> ✅ <b>সফল প্রাতিষ্ঠানিক ব্রেকআউট নিশ্চিত!</b> "
            f"প্রাইস রেজিস্ট্যান্স {res_bn} টাকা অতিক্রম করে {close_bn} টাকায় ক্লোজ হয়েছে (+{dist_bo_bn} ব্রেকআউট মার্জিন)। "
            f"একই সাথে আজকের ভলিউম ({act_vol_bn} শেয়ার) ২০-দিনের গড়ের {vol_ratio_bn} গুণ, যা ন্যূনতম প্রয়োজনীয় ১.১৫ গুণ থ্রেশহোল্ড পূরণ করেছে।"
        )
    elif is_low_vol_breakout:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> ⚠️ <b>লো-ভলিউম ফেকআউট ঝুঁকি!</b> "
            f"প্রাইস রেজিস্ট্যান্স {res_bn} টাকা স্পর্শ বা পার করলেও ভলিউম ({act_vol_bn} শেয়ার) গড়ের মাত্র {vol_ratio_bn}x। "
            f"ব্রেকআউট সফল হতে কমপক্ষে {req_vol_bn} শেয়ার লেনদেন আবশ্যক ছিল, যা অর্জিত হয়নি।"
        )
    elif is_testing_breakout:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> ⏳ <b>ব্রেকআউট দ্বারপ্রান্তে (টেস্ট চলছে)!</b> "
            f"বর্তমান ক্লোজ {close_bn} টাকা, যা ব্রেকআউট লেভেল {res_bn} টাকা থেকে মাত্র {dist_bo_bn} (বা {to_bn_num(f'{res_level - last_close:.2f}')} টাকা) নিচে। "
            f"ব্রেকআউট সম্পন্ন হতে দামকে {res_bn} টাকার উপরে ক্যান্ডেল ক্লোজ দিতে হবে এবং ভলিউম কমপক্ষে {req_vol_bn} শেয়ার স্পর্শ করতে হবে।"
        )
    elif is_breakdown:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> 🚨 <b>সাপোর্ট ব্রেকডাউন সতর্কতা!</b> "
            f"প্রাইস ২০-দিনের রেঞ্জ সাপোর্ট {sup_bn} টাকার নিচে নেমে {close_bn} টাকায় ক্লোজ হয়েছে। ডাউনট্রেন্ড এড়াতে কঠোর স্টপ-লস কার্যকর করা জরুরি।"
        )
    else:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> ⚖️ <b>ব্রেকআউট এখনও ঘটেনি (অপেক্ষমাণ)।</b> "
            f"ব্রেকআউট কার্যকর হতে দামকে আরও {dist_bo_bn} বৃদ্ধি পেয়ে রেজিস্ট্যান্স {res_bn} টাকা পার হতে হবে এবং ভলিউম কমপক্ষে {req_vol_bn} শেয়ারে উন্নীত হতে হবে।"
        )

    pillar1 = (
        f"১. প্রাইস অ্যাকশন ও ব্রেকআউট গাণিতিক বিশ্লেষণ (Price Action & Breakout Math):<br>"
        f"• কনসোলিডেশন রেঞ্জ: সর্বনিম্ন {sup_bn} টাকা – সর্বোচ্চ {res_bn} টাকা (রেঞ্জ বিস্তার: {spread_bn} টাকা বা {spread_pct_bn})।<br>"
        f"• ব্রেকআউট থ্রেশহোল্ড (২০-দিনের রেঞ্জ রেজিস্ট্যান্স): <b>{res_bn} টাকা</b> | ২০-দিনের রেঞ্জ সাপোর্ট (Deep Range Support): <b>{sup_bn} টাকা</b> — এগুলো ২০-দিনের রেঞ্জ লেভেল; ট্রেড-প্ল্যানের স্টপ-লস ও টার্গেটের জন্য নিচের ৪নং অংশের একীভূত লেভেল দেখুন।<br>"
        f"• বর্তমান দাম ও অবস্থান: {last_date_full} তারিখে ক্লোজিং হয়েছে <b>{close_bn} টাকায়</b> (রেজিস্ট্যান্স থেকে {dist_bo_bn} নিচে)।<br>"
        f"• {bo_result_text}"
    )

    # ------------------ PILLAR 2: VOLUME PRICE ANALYSIS (VPA) ------------------ #
    val_cr_bn = to_bn_num(f"{last_val_cr:.2f}")

    if last_pct < 0 and vol_ratio >= 1.2:
        pillar2 = (
            f"২. ভলিউম প্রাইস অ্যানালাইসিস (Volume Price Analysis - VPA): {last_date_full} তারিখে লেনদেনের পরিমাণ ব্যাপক বৃদ্ধি পেয়েছে "
            f"({act_vol_bn} শেয়ার এবং {val_cr_bn} কোটি টাকা, যা ২০-দিনের গড়ের <b>{vol_ratio_bn} গুণ</b>)। "
            f"দরপতনের দিনে উচ্চ ভলিউম নির্দেশ করে যে বাজারে প্রাতিষ্ঠানিক ডিস্ট্রিবিউশন বা প্যানিক সেলিং সক্রিয় ছিল।"
        )
    elif last_pct < 0 and vol_ratio < 0.85:
        pillar2 = (
            f"২. ভলিউম প্রাইস অ্যানালাইসিস (Volume Price Analysis - VPA): {last_date_full} তারিখে দাম কমলেও লেনদেনের পরিমাণ উল্লেখযোগ্যভাবে হ্রাস পেয়েছে "
            f"({act_vol_bn} শেয়ার এবং {val_cr_bn} কোটি টাকা, গড়ের মাত্র <b>{vol_ratio_bn}x</b>)। "
            f"দরপতনের সময় ভলিউম শুকিয়ে যাওয়া (Volume Dry-up) নির্দেশ করে বড় প্রাতিষ্ঠানিক ফান্ড শেয়ার ছাড়ছে না; এটি মূলত রিটেইল সাপ্লাই ড্রাই-আপ।"
        )
    elif last_pct > 0 and vol_ratio >= 1.2:
        pillar2 = (
            f"২. ভলিউম প্রাইস অ্যানালাইসিস (Volume Price Analysis - VPA): {last_date_full} তারিখে মূল্যবৃদ্ধির সাথে ভলিউমের শক্তিশালী স্ফীতি ঘটেছে "
            f"({act_vol_bn} শেয়ার এবং {val_cr_bn} কোটি টাকা, যা ২০-দিনের গড়ের <b>{vol_ratio_bn} গুণ</b>)। "
            f"উচ্চ ভলিউমে মূল্যবৃদ্ধি নির্দেশ করে যে বড় প্রাতিষ্ঠানিক ফান্ড ও স্মার্ট মানি আগ্রাসীভাবে বাই করছে (Institutional Accumulation)।"
        )
    elif last_pct > 0 and vol_ratio < 0.85:
        pillar2 = (
            f"২. ভলিউম প্রাইস অ্যানালাইসিস (Volume Price Analysis - VPA): {last_date_full} তারিখে দাম বাড়লেও ভলিউম আশানুরূপ ছিল না "
            f"({act_vol_bn} শেয়ার এবং {val_cr_bn} কোটি টাকা, যা ২০-দিনের গড়ের মাত্র <b>{vol_ratio_bn}x</b>)। "
            f"বড় প্রাতিষ্ঠানিক ভলিউমের সমর্থন ছাড়া মূল্যবৃদ্ধি টেকসই না হওয়ার বা সাময়িক ফেকআউট হওয়ার উচ্চ ঝুঁকি থাকে।"
        )
    else:
        pillar2 = (
            f"২. ভলিউম প্রাইস অ্যানালাইসিস (Volume Price Analysis - VPA): {last_date_full} তারিখে লেনদেনের পরিমাণ স্বাভাবিক সীমার মধ্যে "
            f"({act_vol_bn} শেয়ার এবং {val_cr_bn} কোটি টাকা, গড়ের {vol_ratio_bn} গুণ) বজায় ছিল। বাজারে কোনো অস্বাভাবিক অস্থিরতা তৈরি হয়নি।"
        )

    # ------------------ PILLAR 3: INTRADAY ORDER FLOW & WICK DISTRIBUTION ------------------ #
    candle_range = max(0.01, last_rec["high"] - last_rec["low"])
    cli = ((last_close - last_rec["low"]) / candle_range) * 100.0
    cli_bn = to_bn_num(f"{cli:.1f}%")
    day_hi_bn = to_bn_num(f"{last_rec['high']:.2f}")
    day_lo_bn = to_bn_num(f"{last_rec['low']:.2f}")

    if cli >= 75.0:
        pillar3 = (
            f"৩. ইন্ট্রাডে বায়ার-সেলার কন্ট্রোল ও অর্ডার ফ্লো (Order Flow): দিনের রেঞ্জ ছিল {day_lo_bn} – {day_hi_bn} টাকা এবং ক্লোজিং হয়েছে "
            f"ডে'জ হাই-এর সন্নিকটে (ক্লোজিং লোকেশন ইনডেক্স: <b>{cli_bn}</b>)। "
            f"দিনের নিচের স্তর থেকে বায়াররা দ্রুত শেয়ার কিনে দাম শীর্ষে টেনে তুলেছে, যা ক্রেতাদের একচ্ছত্র নিয়ন্ত্রণ প্রমাণ করে।"
        )
    elif cli <= 35.0:
        pillar3 = (
            f"৩. ইন্ট্রাডে বায়ার-সেলার কন্ট্রোল ও অর্ডার ফ্লো (Order Flow): দিনের রেঞ্জ ছিল {day_lo_bn} – {day_hi_bn} টাকা এবং ক্লোজিং হয়েছে "
            f"ডে'জ লো-এর সন্নিকটে (ক্লোজিং লোকেশন ইনডেক্স: <b>{cli_bn}</b>)। "
            f"ওপরের স্তরে বিক্রেতাদের তীব্র সেল প্রেশার ছিল এবং বায়াররা দাম ধরে রাখতে ব্যর্থ হয়েছে।"
        )
    else:
        pillar3 = (
            f"৩. ইন্ট্রাডে বায়ার-সেলার কন্ট্রোল ও অর্ডার ফ্লো (Order Flow): দিনের রেঞ্জ ছিল {day_lo_bn} – {day_hi_bn} টাকা এবং ক্লোজিং হয়েছে "
            f"মিড-রেঞ্জে (ক্লোজিং লোকেশন ইনডেক্স: <b>{cli_bn}</b>)। "
            f"ক্রেতা ও বিক্রেতার শক্তি প্রায় সমান থাকায় শেয়ারটি বর্তমানে পরবর্তী মূল ডিরেকশনাল ট্রিগারের অপেক্ষায় রয়েছে।"
        )

    # ------------------ PILLAR 4: SYSTEMATIC TRADE SETUP & RRR ------------------ #
    # Entry zone also comes from the unified payload when supplied (its own
    # +/-1% shortcut here disagreed with the payload's ATR-based entry zone).
    if setup_info and setup_info.get("entry_zone"):
        entry_bn = to_bn_num(str(setup_info["entry_zone"]))
    else:
        entry_low = round(last_close * 0.99, 2)
        entry_high = round(last_close * 1.01, 2)
        entry_bn = f"{to_bn_num(f'{entry_low:.2f}')} – {to_bn_num(f'{entry_high:.2f}')}"
    floor_bn = to_bn_num(f"{floor_val:.2f}")
    target_bn = to_bn_num(f"{target_val:.2f}")
    target2_bn = to_bn_num(f"{target_val2:.2f}")
    rrr_bn = to_bn_num(f"{rrr_val:.1f}")

    if is_breakout_confirmed:
        action_text = (
            f"সফল ব্রেকআউট কার্যকর হওয়ায় বর্তমান স্তর থেকে প্রথম টার্গেট {target_bn} টাকা (+{to_bn_num(f'{target_pct:.1f}%')}) "
            f"এবং দ্বিতীয় টার্গেট {target2_bn} টাকা (+{to_bn_num(f'{target_pct2:.1f}%')}) লক্ষ্য করে ট্রেইলিং স্টপ-লস {floor_bn} টাকায় বজায় রেখে পজিশন উপভোগ করা শ্রেয়।"
        )
    elif is_testing_breakout or is_low_vol_rally:
        action_text = (
            f"রেজিস্ট্যান্স {res_bn} টাকা ব্রেকআউট নিশ্চিত না হওয়া পর্যন্ত বাড়তি মূল্যে বাই না নিয়ে সতর্কতা অবলম্বন করুন। "
            f"ব্রেকআউট সফল হলে বা সাপোর্ট {floor_bn} টাকায় রিবাউন্ড কনফার্মেশন পেলে তবেই ১ : {rrr_bn} রিস্ক-রিওয়ার্ডে নতুন পজিশন বিবেচনা করা যেতে পারে।"
        )
    elif is_breakdown or (consec_neg >= 2 and last_pct < 0):
        action_text = (
            f"সেল প্রেশার বজায় থাকায় নতুন এন্ট্রি সম্পূর্ণ পরিহার করুন। "
            f"যাদের কাছে শেয়ারটি রয়েছে, তারা কঠোর স্টপ-লস {floor_bn} টাকা অনুসরণ করে মূলধন সুরক্ষিত রাখুন।"
        )
    else:
        action_text = (
            f"শেয়ারটি রেঞ্জবাউন্ড থাকায় ব্রেকআউট লেভেল {res_bn} টাকা অতিক্রম অথবা সাপোর্ট {floor_bn} টাকায় স্থিতিশীলতা নিশ্চিত হওয়ার পূর্বে "
            f"মধ্যবর্তী কোনো স্তরে ঝুঁকি নেওয়া অনুচিত। স্টপ-লস {floor_bn} টাকায় কঠোরভাবে নির্ধারণ করে টার্গেট {target_bn} টাকার জন্য অপেক্ষা করুন।"
        )

    pillar4 = (
        f"<b>💡 সারসংক্ষেপ ও সিস্টেমেটিক ট্রেড প্ল্যান (Systematic Trade Setup & RRR):</b><br>"
        f"• আদর্শ এন্ট্রি জোন: <b>{entry_bn} টাকা</b><br>"
        f"• কঠোর স্টপ-লস (Support Floor): <b>{floor_bn} টাকা</b> (ঝুঁকি: {to_bn_num(f'{floor_pct:+.1f}%')})<br>"
        f"• প্রথম প্রফিট টার্গেট (Target 1): <b>{target_bn} টাকা</b> (সম্ভাব্য লাভ: +{to_bn_num(f'{target_pct:.1f}%')})<br>"
        f"• দ্বিতীয় প্রফিট টার্গেট (Target 2): <b>{target2_bn} টাকা</b> (সম্ভাব্য লাভ: +{to_bn_num(f'{target_pct2:.1f}%')})<br>"
        f"• রিস্ক-রিওয়ার্ড অনুপাত (Risk to Reward Ratio): <b>১ : {rrr_bn}</b><br>"
        f"• <b>চূড়ান্ত অ্যাকশন পরামর্শ:</b> {action_text}"
    )

    # ------------------ GENERATE HTML TABLE ------------------ #
    table_rows_html = []
    for r in recent_rows:
        pct_v = r["pct_change"]
        chg_v = r["change"]
        row_fg = "#dc2626" if pct_v < 0 else ("#16a34a" if pct_v > 0 else "#64748b")
        row_bg = "#fef2f2" if pct_v < 0 else ("#f0fdf4" if pct_v > 0 else "#ffffff")
        sign_str = "+" if chg_v > 0 else ""

        table_rows_html.append(
            f'<tr style="background: {row_bg}; border-bottom: 1px solid #e2e8f0;">'
            f'<td style="padding: 6px 10px; text-align: left; font-weight: 700; color: #1e293b;">{r["date_str"]}</td>'
            f'<td style="padding: 6px 10px; text-align: right; font-weight: 800; color: #0f172a;">{r["close"]:.2f}</td>'
            f'<td style="padding: 6px 10px; text-align: right; font-weight: 700; color: {row_fg};">{sign_str}{chg_v:.2f}</td>'
            f'<td style="padding: 6px 10px; text-align: right; font-weight: 800; color: {row_fg};">{sign_str}{pct_v:.2f}%</td>'
            f'<td style="padding: 6px 10px; text-align: right; font-weight: 700; color: #334155;">{r["value_cr"]:.2f} cr</td>'
            f'<td style="padding: 6px 10px; text-align: right; font-weight: 600; color: #475569;">{r["volume"]:,}</td>'
            f'</tr>'
        )

    import textwrap
    table_html = textwrap.dedent(f"""<div style="overflow-x: auto; margin-bottom: 12px; border-radius: 8px; border: 1px solid #e2e8f0; background: #ffffff;">
<table style="width: 100%; border-collapse: collapse; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; font-size: 12px;">
<thead>
<tr style="background: #f8fafc; border-bottom: 2px solid #cbd5e1; color: #475569; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px;">
<th style="padding: 8px 10px; text-align: left;">তারিখ (Date)</th>
<th style="padding: 8px 10px; text-align: right;">দর (Close)</th>
<th style="padding: 8px 10px; text-align: right;">Change</th>
<th style="padding: 8px 10px; text-align: right;">Ch (%)</th>
<th style="padding: 8px 10px; text-align: right;">Value (Cr)</th>
<th style="padding: 8px 10px; text-align: right;">Volume (Shares)</th>
</tr>
</thead>
<tbody>
{''.join(table_rows_html)}
</tbody>
</table>
</div>""").strip()

    analysis_html = textwrap.dedent(f"""<div style="background: #090d16; color: #f8fafc; border: 1px solid #1e293b; border-radius: 12px; padding: 20px 24px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans Bengali', sans-serif; font-size: 14.5px; line-height: 1.8; box-shadow: 0 4px 16px rgba(0,0,0,0.3);">
<div style="font-size: 15.5px; font-weight: 700; color: #f1f5f9; margin-bottom: 16px; border-left: 4px solid {verdict_color}; padding-left: 12px;">
{headline}
</div>
<div style="margin-bottom: 14px; color: #e2e8f0;">
{pillar1}
</div>
<div style="margin-bottom: 14px; color: #e2e8f0;">
{pillar2}
</div>
<div style="margin-bottom: 14px; color: #e2e8f0;">
{pillar3}
</div>
<div style="background: #111827; border: 1px solid #374151; border-left: 4px solid {verdict_color}; padding: 14px 18px; border-radius: 8px; margin-top: 18px; color: #f3f4f6; font-weight: 600;">
{pillar4}
</div>
</div>""").strip()

    # Evaluate 3 Core Pattern Trading Rules (Breakout, Stop Loss, Target Execution)
    pattern_rule_res = evaluate_stock_pattern_rules(sym, last_close, df_sorted, [], setup_info or {}, setup_info or {})
    pattern_rules_html = pattern_rule_res.get("html_card", "")

    return {
        "symbol": sym,
        "is_good_sign": is_bullish,
        "is_bearish": is_bearish,
        "verdict_badge": verdict_badge,
        "verdict_color": verdict_color,
        "headline": headline,
        "pillar1": pillar1,
        "pillar2": pillar2,
        "pillar3": pillar3,
        "pillar4": pillar4,
        "recent_rows": recent_rows,
        "table_html": table_html,
        "analysis_html": analysis_html,
        "pattern_rules": pattern_rule_res,
        "pattern_rules_html": pattern_rules_html,
        "last_rec": last_rec,
        "floor_val": floor_val,
        "floor_pct": floor_pct,
        "target_val": target_val,
        "target_pct": target_pct,
        "target_val2": target_val2,
        "target_pct2": target_pct2,
        "rrr_val": rrr_val,
        "res_level": res_level,
        "sup_level": sup_level,
        "dist_to_bo": dist_to_bo,
        "range_spread": range_spread,
        "bo_req_vol": bo_req_vol,
        "score_val": score_val,
        "signal_val": signal_val
    }


def evaluate_stock_pattern_rules(selected_stock: str, ltp_sel: float, analyzed_df: pd.DataFrame, detected_chart_patterns: list, stock_setup: dict, stock_analysis: dict) -> dict:
    """
    Evaluates a stock against the 3 core pattern trading rules:
    1. Breakout & Volume Confirmation (Neckline / 20-Day High + 20-Day VMA surge)
    2. Strict Stop Loss (Safety buffer vs dynamic support / pattern floor)
    3. Target Execution (Distance to Target 1 & Profit Locking advice)
    Returns complete metrics, badges, colors, and an overarching actionable executive verdict.
    """
    ltp = float(ltp_sel) if ltp_sel and ltp_sel > 0 else (float(analyzed_df['close'].iloc[-1]) if 'close' in analyzed_df.columns and len(analyzed_df) > 0 else 1.0)
    
    # 20-Day VMA and current volume
    if 'Vol_SMA_20' in analyzed_df.columns and not pd.isna(analyzed_df['Vol_SMA_20'].iloc[-1]):
        vol_sma_20 = float(analyzed_df['Vol_SMA_20'].iloc[-1])
    elif 'volume' in analyzed_df.columns and len(analyzed_df) >= 20:
        vol_sma_20 = float(analyzed_df['volume'].iloc[-20:].mean())
    elif 'volume' in analyzed_df.columns and len(analyzed_df) > 0:
        vol_sma_20 = float(analyzed_df['volume'].mean())
    else:
        vol_sma_20 = 1.0
    vol_sma_20 = max(vol_sma_20, 1.0)
    
    curr_vol = float(analyzed_df['volume'].iloc[-1]) if 'volume' in analyzed_df.columns and len(analyzed_df) > 0 else 0.0
    vol_ratio = curr_vol / vol_sma_20

    # Rule 1: Breakout & Volume
    best_cp = detected_chart_patterns[0] if detected_chart_patterns else {}
    neckline = float(best_cp.get('neckline', 0.0))
    is_pattern_neckline = (neckline > 0)
    
    if not is_pattern_neckline:
        high_20 = float(analyzed_df['high'].iloc[-20:].max()) if 'high' in analyzed_df.columns and len(analyzed_df) >= 20 else (float(analyzed_df['high'].max()) if 'high' in analyzed_df.columns and len(analyzed_df) > 0 else ltp)
        neckline = round(high_20, 2)
        level_label = "২০-দিনের সর্বোচ্চ রেজিস্ট্যান্স"
    else:
        level_label = f"{best_cp.get('name', 'প্যাটার্ন')} নেকলাইন"

    # Strictly calculate mathematical distance and breakout state (ZERO fudge factor)
    dist_to_neckline = round(((neckline - ltp) / neckline) * 100.0, 2) if neckline > 0 else 0.0
    has_breakout = (ltp >= neckline)  # STRICT MATHEMATICAL BREAKOUT
    near_breakout = (ltp < neckline) and (dist_to_neckline <= 2.0)
    vol_confirmed = (vol_ratio >= 1.0)
    
    if has_breakout and vol_confirmed:
        r1_badge = "✅ ব্রেকআউট নিশ্চিত ও ভলিউম সমর্থিত"
        r1_bg = "#dcfce7"; r1_fg = "#15803d"; r1_border = "#86efac"
        breakout_margin = round(((ltp - neckline) / neckline) * 100.0, 2)
        r1_eval = f"প্রাইস (Tk {ltp:.2f}) সফলভাবে {level_label} (Tk {neckline:.2f}) অতিক্রম করেছে (+{breakout_margin:.2f}% মার্জিন) এবং ভলিউম ২০-দিনের গড়ের {vol_ratio:.2f}x। এটি নিয়ম অনুযায়ী শক্তিশালী এন্ট্রি ও আপট্রেন্ড রাইডের সংকেত।"
    elif has_breakout and not vol_confirmed:
        r1_badge = "⚠️ লো-ভলিউম ব্রেকআউট (সতর্কতা)"
        r1_bg = "#fef3c7"; r1_fg = "#b45309"; r1_border = "#fde68a"
        breakout_margin = round(((ltp - neckline) / neckline) * 100.0, 2)
        r1_eval = f"প্রাইস {level_label} (Tk {neckline:.2f}) অতিক্রম করলেও (+{breakout_margin:.2f}%), ভলিউম ২০-দিনের গড়ের চেয়ে কম ({vol_ratio:.2f}x VMA)। ফেক ব্রেকআউটের ঝুঁকি থাকায় ভলিউম বৃদ্ধির অপেক্ষা করুন।"
    elif near_breakout:
        r1_badge = "⏳ ব্রেকআউট দ্বারপ্রান্তে (টেস্ট চলছে)"
        r1_bg = "#eff6ff"; r1_fg = "#1d4ed8"; r1_border = "#bfdbfe"
        shortfall = round(neckline - ltp, 2)
        r1_eval = f"প্রাইস (Tk {ltp:.2f}) বর্তমানে {level_label} (Tk {neckline:.2f}) এর নিচে অবস্থান করছে (ব্রেকআউট সম্পন্ন হতে আরও মাত্র {dist_to_neckline:.2f}% বা Tk {shortfall:.2f} বৃদ্ধি প্রয়োজন)। ভলিউম ২০-দিনের গড়ের {vol_ratio:.2f}x সমর্থিত হলেও ব্রেকআউট নিশ্চিত হতে রেজিস্ট্যান্সের উপরে ক্যান্ডেল ক্লোজিং আবশ্যক।"
    else:
        r1_badge = "⚪ রেঞ্জবাউন্ড / ব্রেকআউটের নিচে"
        r1_bg = "#f1f5f9"; r1_fg = "#475569"; r1_border = "#cbd5e1"
        r1_eval = f"প্রাইস (Tk {ltp:.2f}) বর্তমানে {level_label} (Tk {neckline:.2f}) এর নিচে কনসোলিডেশন রেঞ্জে অবস্থান করছে (দূরত্ব {dist_to_neckline:.2f}%)। নতুন কেনাকাটার পূর্বে কি-লেভেল ব্রেকআউটের অপেক্ষা করা নিরাপদ।"

    # Rule 2: Strict Stop Loss — SSOT: the trade-plan stop is the unified
    # floor (unified payload / evaluate_ticker setup). A detected pattern's
    # own stop_loss is a pattern-invalidation level, NOT the plan stop; using
    # it here made this card disagree with the board card for the same stock
    # (e.g. rule card Tk 65.58 vs board Stop Tk 67.90). The pattern stop is
    # only a last-resort fallback when no unified floor exists at all.
    sl_val = float(stock_setup.get('floor', 0.0) or 0.0)
    if sl_val <= 0:
        sl_val = float(stock_analysis.get('floor', 0.0) or 0.0)
    if sl_val <= 0:
        sl_val = float(best_cp.get('stop_loss', 0.0))
    if sl_val <= 0:
        sl_val = float(stock_analysis.get('stop_loss', ltp * 0.95))
    sl_val = round(sl_val, 2)
    buffer_pct = ((ltp - sl_val) / ltp) * 100 if ltp > 0 else 0.0

    if ltp <= sl_val:
        r2_badge = "🚨 স্টপ লস ট্রিগার্ড (অবিলম্বে এক্সিট)"
        r2_bg = "#fee2e2"; r2_fg = "#b91c1c"; r2_border = "#fca5a5"
        r2_eval = f"প্রাইস (Tk {ltp:.2f}) স্টপ লস সীমা (Tk {sl_val:.2f}) ভেদ করেছে ({buffer_pct:.1f}%)। মূলধন সুরক্ষায় চার্টের লাল ড্যাশড লাইন নিয়ম অনুযায়ী অবিলম্বে পজিশন ক্লোজ করে এক্সিট নেওয়া আবশ্যক।"
    elif buffer_pct < 2.0:
        r2_badge = f"⚠️ ঝুঁকিপূর্ণ জোন (বাফার মাত্র {buffer_pct:.1f}%)"
        r2_bg = "#ffedd5"; r2_fg = "#c2410c"; r2_border = "#fed7aa"
        r2_eval = f"প্রাইস স্টপ লসের বিপজ্জনক সীমানায় (Tk {sl_val:.2f}, দূরত্ব মাত্র {buffer_pct:.1f}%) অবস্থান করছে। সাপোর্ট ধরে রাখতে ব্যর্থ হলে অবিলম্বে স্টপ লস কার্যকর করে মূলধন রক্ষা করুন।"
    else:
        r2_badge = f"🛡️ নিরাপদ জোন ({buffer_pct:+.1f}% বাফার)"
        r2_bg = "#dcfce7"; r2_fg = "#15803d"; r2_border = "#86efac"
        r2_eval = f"স্টপ লস (Tk {sl_val:.2f}) থেকে প্রাইস {buffer_pct:+.1f}% উঁচুতে সম্পূর্ণ নিরাপদ অবস্থানে ট্রেড হচ্ছে। মূলধনের ঝুঁকি বর্তমানে নিয়ন্ত্রণে রয়েছে।"

    # Rule 3: Target Execution & Profit Booking — SSOT: same precedence as
    # Rule 2. The unified Target 1 wins; the pattern's measured-move target
    # (shown, distinctly labelled, in the pattern card) is only a fallback.
    target_val = float(stock_setup.get('target', 0.0) or 0.0)
    if target_val <= 0:
        target_val = float(stock_analysis.get('target_price', 0.0) or 0.0)
    if target_val <= 0:
        target_val = float(best_cp.get('target', 0.0))
    if target_val <= 0:
        target_val = ltp * 1.08
    target_val = round(target_val, 2)
    target_dist_pct = ((target_val - ltp) / ltp) * 100 if ltp > 0 else 0.0

    if ltp >= target_val:
        r3_badge = "🎯 টার্গেট অর্জিত — ৫০%-৭০% প্রফিট লক করুন"
        r3_bg = "#dcfce7"; r3_fg = "#15803d"; r3_border = "#86efac"
        r3_eval = f"সবুজ ড্যাশড লাইন টার্গেট (Tk {target_val:.2f}) সফলভাবে অর্জিত হয়েছে! নিয়ম অনুযায়ী অবিলম্বে ৫০%-৭০% প্রফিট লক করুন এবং অবশিষ্ট শেয়ারের জন্য ট্রেইলিং স্টপ লস ব্যবহার করুন।"
    elif target_dist_pct <= 2.5:
        r3_badge = f"⚡ টার্গেটের সন্নিকটে (বাকি {target_dist_pct:.1f}%)"
        r3_bg = "#ccfbf1"; r3_fg = "#0f766e"; r3_border = "#99f6e4"
        r3_eval = f"প্রাইস কাঙ্ক্ষিত টার্গেট (Tk {target_val:.2f}) এর একদম কাছে পৌঁছেছে (দূরত্ব মাত্র {target_dist_pct:.1f}%)। প্রফিট বুকিংয়ের জন্য সতর্ক থাকুন, রেজিস্ট্যান্সে সেল প্রেসার দেখলে প্রফিট লক করুন।"
    else:
        r3_badge = f"📈 টার্গেটের পথে (বাকি {target_dist_pct:+.1f}%)"
        r3_bg = "#eff6ff"; r3_fg = "#1d4ed8"; r3_border = "#bfdbfe"
        r3_eval = f"লক্ষ্যমাত্রা (Tk {target_val:.2f}) অর্জন করতে আরও {target_dist_pct:+.1f}% বৃদ্ধি প্রয়োজন। প্রফিট বুকিং লেভেলে পৌঁছানো পর্যন্ত স্টপ লস ট্রেইল করে শেয়ার ধরে রাখুন।"

    # Executive Verdict
    if ltp <= sl_val:
        exec_title = "🛑 মূলধন সুরক্ষা সতর্কবার্তা (Capital Protection Triggered)"
        exec_color = "#b91c1c"; exec_bg = "#fef2f2"; exec_border = "#f87171"
        exec_action = f"স্টপ লস Tk {sl_val:.2f} ভেঙে যাওয়ায় নতুন ক্রয় সম্পূর্ণ পরিহার করুন এবং বিদ্যমান পজিশন থেকে এক্সিট নিয়ে ক্যাপিটাল সুরক্ষিত রাখুন।"
    elif ltp >= target_val:
        exec_title = "💰 ৫০%-৭০% প্রফিট লকিং ও ট্রেইলিং ফেজ (Lock Profits Now)"
        exec_color = "#15803d"; exec_bg = "#f0fdf4"; exec_border = "#86efac"
        exec_action = f"টার্গেট Tk {target_val:.2f} স্পর্শ করেছে। নিয়মানুযায়ী সিংহভাগ প্রফিট বুক করুন এবং বাকি অংশ ব্রেক-ইভেন বা ট্রেইলিং স্টপ লস দিয়ে রাইড করুন।"
    elif has_breakout and vol_confirmed:
        exec_title = "🚀 ব্রেকআউট নিশ্চিত ও ট্রেন্ড রাইড (Confirmed Bullish Trend)"
        exec_color = "#15803d"; exec_bg = "#f0fdf4"; exec_border = "#86efac"
        exec_action = f"শেয়ারটি ভলিউম ও ব্রেকআউট উভয় নিয়ম পূরণ করেছে। টার্গেট Tk {target_val:.2f} এর উদ্দেশ্যে স্টপ লস Tk {sl_val:.2f} রেখে পজিশন উপভোগ করুন।"
    elif near_breakout:
        exec_title = "⚡ রেজিস্ট্যান্স টেস্ট ও ব্রেকআউট পর্যবেক্ষণ (Testing Resistance)"
        exec_color = "#0284c7"; exec_bg = "#eff6ff"; exec_border = "#93c5fd"
        exec_action = f"প্রাইস (Tk {ltp:.2f}) রেজিস্ট্যান্স Tk {neckline:.2f}-এর দ্বারপ্রান্তে রয়েছে (মাত্র {dist_to_neckline:.2f}% নিচে)। সম্পূর্ণ ব্রেকআউট নিশ্চিত (রেজিস্ট্যান্সের উপরে ক্লোজিং) হওয়ার পূর্বে অতিরিক্ত মূল্যে বাই না করে ব্রেকআউট কনফার্মেশন অথবা পুলব্যাকে সাপোর্ট Tk {sl_val:.2f}-এ এন্ট্রি নেওয়া শ্রেয়।"
    elif buffer_pct < 2.0:
        exec_title = "⚠️ সাপোর্ট টেস্ট ও সতর্ক পর্যবেক্ষণ (Testing Floor - High Caution)"
        exec_color = "#c2410c"; exec_bg = "#fff7ed"; exec_border = "#fdba74"
        exec_action = f"স্টপ লসের কাছাকাছি থাকায় নতুন ক্রয় ঝুঁকিপূর্ণ। সাপোর্ট ধরে রেখে রিবাউন্ড করলে তবেই বিবেচনা করুন, অন্যথায় এক্সিটের প্রস্তুতি রাখুন।"
    else:
        exec_title = "⚖️ কনসোলিডেশন ও গঠনমূলক পর্যায় (Consolidation - Hold with SL)"
        exec_color = "#1e40af"; exec_bg = "#eff6ff"; exec_border = "#93c5fd"
        exec_action = f"শেয়ারটি নির্ধারিত রেঞ্জে ট্রেড হচ্ছে। স্টপ লস Tk {sl_val:.2f} অক্ষুণ্ণ রেখে টার্গেট Tk {target_val:.2f} এর জন্য ধৈর্য সহকারে অপেক্ষা করুন।"

    html_card = textwrap.dedent(f"""<div style="background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 14px; padding: 18px 20px; margin-top: 14px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.03);">
<div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; border-bottom: 1px solid #f1f5f9; padding-bottom: 14px;">
<div>
<div style="font-size: 16px; font-weight: 900; color: #0f172a; display: flex; align-items: center; gap: 8px;">
💡 <span>প্যাটার্ন ট্রেডিং গাইডলাইন অনুযায়ী <b>{selected_stock}</b>-এর বর্তমান মূল্যায়ন (Live Rule Analysis)</span>
</div>
<div style="font-size: 12px; color: #64748b; margin-top: 2px;">
চার্টের ৩টি মূল টেকনিক্যাল নিয়ম (ব্রেকআউট ও ভলিউম, স্টপ লস এবং টার্গেট এক্সিকিউশন) এর ভিত্তিতে তাৎক্ষণিক ট্রেডিং অবস্থা
</div>
</div>
<div>
<span style="background: {exec_bg}; color: {exec_color}; border: 1.5px solid {exec_border}; padding: 6px 14px; border-radius: 999px; font-size: 13px; font-weight: 800; display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
{exec_title}
</span>
</div>
</div>
<div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-bottom: 16px;">
<div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
<div>
<div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
<b style="font-size: 13.5px; color: #1e293b;">১. ব্রেকআউট নিশ্চিতকরণ</b>
<span style="background: {r1_bg}; color: {r1_fg}; border: 1px solid {r1_border}; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 6px;">
{r1_badge}
</span>
</div>
<div style="font-size: 11.5px; color: #64748b; line-height: 1.4; margin-bottom: 10px; background: #ffffff; padding: 6px 8px; border-radius: 6px; border-left: 3px solid #3b82f6;">
📖 <i>গাইডলাইন: বুলিশ প্যাটার্নের ক্ষেত্রে নেকলাইনের উপরে ক্যান্ডেল ক্লোজ এবং গড় ভলিউম (20-Day VMA) এর চেয়ে বেশি ভলিউম থাকলে এন্ট্রি নেওয়া নিশ্চিত ফলপ্রসূ হয়।</i>
</div>
<div style="font-size: 12px; color: #334155; line-height: 1.5; margin-bottom: 8px;">
{r1_eval}
</div>
</div>
<div style="font-size: 11px; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 8px; color: #475569; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px;">
<span>{level_label}: <b>Tk {neckline:.2f}</b></span>
<span>ভলিউম স্পাইক: <b>{vol_ratio:.2f}x</b></span>
</div>
</div>
<div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
<div>
<div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
<b style="font-size: 13.5px; color: #1e293b;">২. স্টপ লস রক্ষণাবেক্ষণ</b>
<span style="background: {r2_bg}; color: {r2_fg}; border: 1px solid {r2_border}; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 6px;">
{r2_badge}
</span>
</div>
<div style="font-size: 11.5px; color: #64748b; line-height: 1.4; margin-bottom: 10px; background: #ffffff; padding: 6px 8px; border-radius: 6px; border-left: 3px solid #ef4444;">
📖 <i>গাইডলাইন: চার্টে চিহ্নিত লাল ড্যাশড লাইন (Stop Loss) এর নিচে প্রাইস নেমে গেলে অবিলম্বে পজিশন ক্লোজ করে মূলধন সুরক্ষিত রাখুন।</i>
</div>
<div style="font-size: 12px; color: #334155; line-height: 1.5; margin-bottom: 8px;">
{r2_eval}
</div>
</div>
<div style="font-size: 11px; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 8px; color: #475569; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px;">
<span>স্টপ লস ফ্লোর: <b>Tk {sl_val:.2f}</b></span>
<span style="color: {'#15803d' if buffer_pct >= 2.0 else '#b91c1c'}; font-weight: 700;">বাফার মার্জিন: <b>{buffer_pct:+.1f}%</b></span>
</div>
</div>
<div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; display: flex; flex-direction: column; justify-content: space-between;">
<div>
<div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
<b style="font-size: 13.5px; color: #1e293b;">৩. টার্গেট বুকিং</b>
<span style="background: {r3_bg}; color: {r3_fg}; border: 1px solid {r3_border}; font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 6px;">
{r3_badge}
</span>
</div>
<div style="font-size: 11.5px; color: #64748b; line-height: 1.4; margin-bottom: 10px; background: #ffffff; padding: 6px 8px; border-radius: 6px; border-left: 3px solid #10b981;">
📖 <i>গাইডলাইন: সবুজ ড্যাশড লাইনে (Target Price) পৌঁছালে ৫০%-৭০% প্রফিট লক করে ট্রেইলিং স্টপ লস ব্যবহার করা শ্রেয়।</i>
</div>
<div style="font-size: 12px; color: #334155; line-height: 1.5; margin-bottom: 8px;">
{r3_eval}
</div>
</div>
<div style="font-size: 11px; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 8px; color: #475569; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 4px;">
<span>টার্গেট প্রাইস: <b>Tk {target_val:.2f}</b></span>
<span style="color: #0f766e; font-weight: 700;">টার্গেট ব্যবধান: <b>{target_dist_pct:+.1f}%</b></span>
</div>
</div>
</div>
<div style="background: {exec_bg}; border: 1.5px solid {exec_border}; border-radius: 10px; padding: 12px 16px; display: flex; align-items: center; gap: 12px;">
<span style="font-size: 24px;">💡</span>
<div>
<div style="font-size: 13px; font-weight: 800; color: {exec_color};">
এখন করণীয় সিদ্ধান্ত ({selected_stock}-এর জন্য অ্যাকশনেবল পরামর্শ):
</div>
<div style="font-size: 12px; color: #334155; margin-top: 2px; line-height: 1.4;">
{exec_action}
</div>
</div>
</div>
</div>""").strip()

    return {
        "ltp": ltp,
        "neckline": neckline,
        "level_label": level_label,
        "curr_vol": curr_vol,
        "vol_sma_20": vol_sma_20,
        "vol_ratio": vol_ratio,
        "sl_val": sl_val,
        "buffer_pct": buffer_pct,
        "target_val": target_val,
        "target_dist_pct": target_dist_pct,
        "r1_badge": r1_badge, "r1_bg": r1_bg, "r1_fg": r1_fg, "r1_border": r1_border, "r1_eval": r1_eval,
        "r2_badge": r2_badge, "r2_bg": r2_bg, "r2_fg": r2_fg, "r2_border": r2_border, "r2_eval": r2_eval,
        "r3_badge": r3_badge, "r3_bg": r3_bg, "r3_fg": r3_fg, "r3_border": r3_border, "r3_eval": r3_eval,
        "exec_title": exec_title, "exec_color": exec_color, "exec_bg": exec_bg, "exec_border": exec_border, "exec_action": exec_action,
        "html_card": html_card
    }




