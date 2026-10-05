"""
Core Single Source of Truth (SSOT) Continuous Scoring & Technical Analysis Engine.
Implements Continuous Normalized Composite Scoring (0-100), Dynamic Volatility RRR,
and Rational Signal Thresholds.
"""

import numpy as np
import pandas as pd
from typing import Optional, Dict, Any


def calculate_rsi(series: pd.Series, period: int = 14) -> float:
    """
    Standard Wilder's / Exponential RSI calculation on Close prices.
    Returns float value between 0.0 and 100.0.
    """
    if series is None or len(series) < 2:
        return 50.0

    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    avg_gain = gain.rolling(window=period, min_periods=min(3, len(series))).mean()
    avg_loss = loss.rolling(window=period, min_periods=min(3, len(series))).mean()

    # Wilder's smoothing if sufficient data
    if len(series) > period:
        for i in range(period, len(series)):
            avg_gain.iloc[i] = (avg_gain.iloc[i - 1] * (period - 1) + gain.iloc[i]) / period
            avg_loss.iloc[i] = (avg_loss.iloc[i - 1] * (period - 1) + loss.iloc[i]) / period

    last_gain = float(avg_gain.iloc[-1]) if pd.notnull(avg_gain.iloc[-1]) else 0.0
    last_loss = float(avg_loss.iloc[-1]) if pd.notnull(avg_loss.iloc[-1]) else 0.0

    if last_loss == 0.0:
        return 100.0 if last_gain > 0 else 50.0
    
    rs = last_gain / last_loss
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return float(np.clip(rsi, 0.0, 100.0))


def get_accurate_next_move(df_daily: pd.DataFrame, ticker: str = "") -> Dict[str, Any]:
    """
    Directional Vector Determination & Accurate Directional Bias.
    Grounded 100% in trend (20 EMA), ATR(14) volatility, RSI(14) momentum, and structural pivots.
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
    
    # 1. ATR(14) calculation
    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift(1)).abs(),
        (df['Low'] - df['Close'].shift(1)).abs()
    ], axis=1).max(axis=1)
    atr_14 = float(tr.rolling(14, min_periods=min(3, len(df))).mean().iloc[-1])
    if pd.isna(atr_14) or atr_14 <= 0:
        atr_14 = max(0.5, close * 0.02)
    
    # 2. RSI(14)
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14, min_periods=min(3, len(df))).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14, min_periods=min(3, len(df))).mean()
    rs = gain / (loss + 1e-9)
    rsi_14 = float((100 - (100 / (1 + rs))).iloc[-1])
    if pd.isna(rsi_14):
        rsi_14 = 50.0
    
    # 3. Direction Decision Rules:
    # Bullish bias: Price above 20 EMA, or RSI bouncing from oversold (<35) with green candle
    prev_close = float(df['Close'].iloc[-2]) if len(df) >= 2 else close
    pct_day = (close - prev_close) / (prev_close + 1e-9)
    
    is_bullish = (close >= ema_20 and rsi_14 >= 45) or (rsi_14 < 35 and pct_day > 0)
    is_bearish = (close < ema_20 and rsi_14 < 45) or (rsi_14 > 72 and pct_day < 0)
    
    # ---------------------------------------------------------
    # 4. Target Calculation based on Direction
    # ---------------------------------------------------------
    tail_highs = df['High'].tail(min(30, len(df)))
    overhead_pivots = tail_highs[tail_highs > close * 1.008]
    if not overhead_pivots.empty:
        res_target = min(float(overhead_pivots.min()), close + (2.0 * atr_14))
        res_target = max(res_target, close + (1.25 * atr_14))
    else:
        res_target = close + (1.75 * atr_14)
    res_target = round(max(res_target, close * 1.015), 2)

    tail_lows = df['Low'].tail(min(30, len(df)))
    downside_pivots = tail_lows[tail_lows < close * 0.992]
    if not downside_pivots.empty:
        sup_target = max(float(downside_pivots.max()), close - (2.0 * atr_14))
        sup_target = min(sup_target, close - (1.0 * atr_14))
    else:
        sup_target = close - (1.5 * atr_14)
    sup_target = round(min(sup_target, close * 0.985), 2)

    if is_bullish:
        direction_text = "উর্ধমুখী (Bullish)"
        icon = "📈"
        color = "#16a34a"  # Institutional Green (BUY)
        target_price = res_target
        delta_pts = round(target_price - close, 2)
        delta_pct_num = round((delta_pts / (close + 1e-9)) * 100, 2)
        delta_pct_str = f"+{abs(delta_pct_num):.1f}%"
        
    elif is_bearish:
        direction_text = "নিম্নমুখী (Bearish)"
        icon = "📉"
        color = "#dc2626"  # Institutional Red (SELL)
        target_price = sup_target
        delta_pts = round(target_price - close, 2)
        delta_pct_num = round((delta_pts / (close + 1e-9)) * 100, 2)
        delta_pct_str = f"-{abs(delta_pct_num):.1f}%"
        
    else:
        direction_text = "কনসলিডেশন (Range)"
        icon = "⚖️"
        color = "#d97706"  # Yellow / Amber (HOLD)
        target_price = res_target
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



def calculate_composite_score(df_daily: pd.DataFrame, df_5m: Optional[pd.DataFrame] = None, rsi_5m_val: float = 50.0, detected_pattern: str = "No Distinct Pattern") -> int:
    """
    Continuous Institutional Scoring Model (0 - 100).
    Rewards both Trend Following and Oversold/Candlestick Reversal Accumulation setups.
    """
    if df_daily is None or len(df_daily) < 2:

        return 50

    col_map = {c: c.capitalize() for c in df_daily.columns}
    df = df_daily.rename(columns=col_map).copy()

    close = float(df['Close'].iloc[-1])
    prev_close = float(df['Close'].iloc[-2]) if len(df) >= 2 else close
    pct_change = float(((close - prev_close) / (prev_close + 1e-9)) * 100)
    score = 0.0

    # 1. Trend & Moving Average Alignment (Max 30 pts)
    ema_20_series = df['Close'].ewm(span=20, adjust=False).mean()
    ema_20 = float(ema_20_series.iloc[-1]) if pd.notnull(ema_20_series.iloc[-1]) else close
    sma_50_series = df['Close'].rolling(50, min_periods=min(10, len(df))).mean()
    sma_50 = float(sma_50_series.iloc[-1]) if pd.notnull(sma_50_series.iloc[-1]) else ema_20

    dist_ema20 = (close - ema_20) / (ema_20 + 1e-9)
    if close >= ema_20:
        score += 20.0
    elif dist_ema20 >= -0.02:  # Within 2% of 20 EMA (testing dynamic support)
        score += 15.0
    elif dist_ema20 >= -0.04:
        score += 8.0

    if ema_20 >= sma_50:
        score += 10.0
    elif (ema_20 - sma_50) / (sma_50 + 1e-9) >= -0.02:
        score += 5.0

    # 2. RSI & Momentum Dynamics (Max 25 pts)
    rsi = calculate_rsi(df['Close'], period=14)
    if 45.0 <= rsi <= 65.0:
        score += 25.0
    elif rsi < 35.0:
        if pct_change > 0:
            score += 22.0  # Prime bottom rebound from oversold!
        else:
            score += 12.0  # Deep oversold watch
    elif 65.0 < rsi <= 75.0:
        score += 18.0
    elif 35.0 <= rsi < 45.0:
        score += 15.0

    # 3. Volume & Liquidity Expansion (Max 20 pts)
    vol_ratio = 1.0
    if 'Volume' in df.columns:
        vol_ma = float(df['Volume'].rolling(20, min_periods=min(3, len(df))).mean().iloc[-1])
        vol_ratio = float(df['Volume'].iloc[-1] / (vol_ma + 1e-9)) if vol_ma > 0 else 1.0

    if vol_ratio >= 1.5:
        score += 20.0
    elif vol_ratio >= 1.0:
        score += 15.0
    elif vol_ratio >= 0.7:
        score += 10.0
    else:
        score += 5.0

    # 4. Day Price Action & Candlestick Catalyst (Max 25 pts)
    if pct_change > 0:
        score += min(10.0, 4.0 + (pct_change * 2.0))
    elif pct_change == 0:
        score += 4.0

    if detected_pattern in ["Bullish Engulfing", "Hammer", "Morning Star", "Double Bottom"]:
        score += 15.0
    elif detected_pattern in ["Inverted Hammer", "Doji Reversal", "Piercing Line"]:
        score += 10.0
    elif detected_pattern == "Bearish Engulfing":
        score -= 10.0

    return int(round(min(100.0, max(0.0, score)), 0))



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
        detected_pattern=pattern
    )

    # 5. Strict Quantitative Signal Thresholds
    # 75 - 100: STRONG BUY
    # 55 - 74:  BUY
    # 40 - 54:  HOLD
    # 20 - 39:  SELL
    # 0  - 19:  STRONG SELL
    if score >= 75:
        signal = "STRONG BUY"
        setup_status = "Bullish Breakout"
    elif score >= 55:
        signal = "BUY"
        setup_status = "Bullish Setup"
    elif score >= 40:
        signal = "HOLD"
        setup_status = "Consolidating / Range"
    elif score >= 20:
        signal = "SELL"
        setup_status = "Bearish Breakdown"
    else:
        signal = "STRONG SELL"
        setup_status = "Severe Breakdown"


    rsi_1d = calculate_rsi(df['Close'], period=14)
    ema_20_val = float(df['Close'].ewm(span=20, adjust=False).mean().iloc[-1])
    
    vol_ratio = 1.0
    if 'Volume' in df.columns:
        vol_ma_val = float(df['Volume'].rolling(20, min_periods=min(3, len(df))).mean().iloc[-1])
        vol_ratio = float(df['Volume'].iloc[-1] / (vol_ma_val + 1e-9)) if vol_ma_val > 0 else 1.0

    next_move = get_accurate_next_move(df_daily=df, ticker=ticker)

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


