import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from app import get_live_market_feeds, WATCHLIST_STOCKS, fetch_authentic_history, compute_all_indicators

def pro_composite_score(df: pd.DataFrame, rsi_5m_val: float = 50.0, pattern: str = "No Distinct Pattern") -> dict:
    if df is None or len(df) < 5:
        return {"score": 50, "reasons": ["Insufficient data"]}

    analyzed = compute_all_indicators(df)
    last = analyzed.iloc[-1]
    prev = analyzed.iloc[-2] if len(analyzed) >= 2 else last

    close = float(last['close'])
    prev_close = float(prev['close'])
    open_p = float(last.get('open', close))
    pct_change = float(((close - prev_close) / (prev_close + 1e-9)) * 100)
    is_green = (close >= prev_close) or (close >= open_p)

    # 1. Moving Averages (30 pts)
    ema_20 = float(last.get('EMA_20', close))
    sma_50 = float(last.get('SMA_50', close))
    sma_200 = float(last.get('SMA_200', close))
    
    ma_score = 0
    if close >= ema_20:
        ma_score += 12
    else:
        if (close - ema_20) / (ema_20 + 1e-9) < -0.025:
            ma_score -= 3
            
    if close >= sma_50:
        ma_score += 8
    else:
        if (close - sma_50) / (sma_50 + 1e-9) < -0.035:
            ma_score -= 2
            
    if close >= sma_200:
        ma_score += 6
        
    if ema_20 >= sma_50:
        ma_score += 4

    # 2. Momentum RSI & MACD (25 pts)
    rsi = float(last.get('RSI', 50.0))
    macd = float(last.get('MACD', 0.0))
    macd_sig = float(last.get('MACD_Signal', 0.0))
    macd_hist = float(last.get('MACD_Hist', 0.0))
    prev_hist = float(prev.get('MACD_Hist', 0.0))

    mom_score = 0
    if 50.0 <= rsi <= 68.0:
        mom_score += 10
    elif 68.0 < rsi <= 76.0:
        mom_score += 7
    elif rsi > 76.0:
        mom_score += 3  # overbought exhaustion risk
    elif rsi < 35.0:
        if is_green and pct_change > 0:
            mom_score += 10  # bottom rebound!
        else:
            mom_score -= 3  # falling knife
    else:  # 35 <= rsi < 50
        mom_score += 3

    if macd > macd_sig:
        mom_score += 8
    if macd_hist > 0 and macd_hist >= prev_hist:
        mom_score += 7
    elif macd_hist > 0:
        mom_score += 4
    elif macd_hist < 0 and macd_hist < prev_hist:
        mom_score -= 2

    # 3. Volume & Liquidity (20 pts)
    vol = float(last.get('volume', 0.0))
    vol_sma = float(last.get('Vol_SMA_20', 1.0))
    vol_ratio = vol / (vol_sma + 1e-9) if vol_sma > 0 else 1.0

    vol_score = 0
    if is_green:
        if vol_ratio >= 1.5:
            vol_score += 20
        elif vol_ratio >= 1.1:
            vol_score += 15
        elif vol_ratio >= 0.8:
            vol_score += 10
        else:
            vol_score += 6
    else:  # Red / Distribution
        if vol_ratio >= 1.8:
            vol_score -= 8  # heavy dump
        elif vol_ratio >= 1.2:
            vol_score -= 4  # distribution
        elif vol_ratio < 0.8:
            vol_score += 6  # low volume pullback
        else:
            vol_score += 2

    # 4. Price Action & Patterns (15 pts)
    pa_score = 0
    if pct_change > 0:
        pa_score += min(7, 3 + int(pct_change * 1.5))
    elif pct_change == 0:
        pa_score += 2
    else:
        pa_score -= 2

    bullish_pats = ["Hammer", "Bullish Engulfing", "Morning Star", "Double Bottom", "Inverted Hammer", "Piercing Line"]
    bearish_pats = ["Bearish Engulfing", "Shooting Star", "Evening Star", "Dark Cloud Cover"]
    if any(bp.lower() in pattern.lower() for bp in bullish_pats):
        pa_score += 8
    elif any(bp.lower() in pattern.lower() for bp in bearish_pats):
        pa_score -= 8

    # 5. Intraday 5M RSI Confluence (10 pts)
    r5m_score = 0
    if rsi_5m_val >= 52.0:
        r5m_score += 10
    elif 42.0 <= rsi_5m_val < 52.0:
        r5m_score += 6
    elif 32.0 <= rsi_5m_val < 42.0:
        r5m_score += 2
    else:
        r5m_score += 0

    raw_score = ma_score + mom_score + vol_score + pa_score + r5m_score
    final_score = int(np.clip(raw_score, 10, 95))
    
    return {
        "score": final_score,
        "ma_score": ma_score,
        "mom_score": mom_score,
        "vol_score": vol_score,
        "pa_score": pa_score,
        "r5m_score": r5m_score,
        "close": close,
        "pct_change": pct_change,
        "rsi": rsi,
        "macd": macd,
        "macd_sig": macd_sig,
        "vol_ratio": vol_ratio,
        "is_green": is_green
    }

feed = get_live_market_feeds()
quotes = feed['unified']

print("=== TESTING PRO COMPOSITE SCORING ON WATCHLIST ===")
for item in WATCHLIST_STOCKS:
    sym = item['symbol']
    df = fetch_authentic_history(sym, days=180)
    if df is None or len(df) < 10:
        continue
    q = quotes.get(sym, {})
    ltp = float(q.get('ltp', 0))
    res = pro_composite_score(df, rsi_5m_val=50.0)
    print(f"[{sym}] LTP={res['close']} ({res['pct_change']:+.2f}%) -> Score: {res['score']}/100 | MA={res['ma_score']}, Mom={res['mom_score']}, Vol={res['vol_score']}, PA={res['pa_score']}, 5M={res['r5m_score']}")
