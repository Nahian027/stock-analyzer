import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import get_live_market_feeds, WATCHLIST_STOCKS, fetch_authentic_history, compute_all_indicators
from stocknow_agent import calculate_technical_indicators
from core_engine import evaluate_ticker
import pandas as pd

feed = get_live_market_feeds()
quotes = feed['unified']

print("--- SCANNING WATCHLIST STOCKS RAW METRICS ---")
for item in WATCHLIST_STOCKS:
    sym = item['symbol']
    q = quotes.get(sym, {})
    ltp = float(q.get('ltp', 0))
    chg = float(q.get('change', 0))
    pct = float(q.get('pct_change', 0))
    vol = float(q.get('volume', 0))
    
    df = fetch_authentic_history(sym, days=180)
    if df is None or len(df) < 10:
        print(f"[{sym}] No history available")
        continue
    
    analyzed = compute_all_indicators(df)
    last_row = analyzed.iloc[-1]
    
    sma_20 = float(last_row.get('SMA_20', 0))
    sma_50 = float(last_row.get('SMA_50', 0))
    sma_200 = float(last_row.get('SMA_200', 0))
    ema_20 = float(last_row.get('EMA_20', 0))
    rsi = float(last_row.get('RSI', 50))
    macd = float(last_row.get('MACD', 0))
    macd_sig = float(last_row.get('MACD_Signal', 0))
    macd_hist = float(last_row.get('MACD_Hist', 0))
    vol_sma = float(last_row.get('Vol_SMA_20', 1))
    vol_ratio = vol / (vol_sma + 1e-9) if vol_sma > 0 else 1.0
    
    print(f"[{sym}] LTP={ltp} ({pct:+.2f}%) | 20EMA={ema_20:.1f} | 50SMA={sma_50:.1f} | RSI={rsi:.1f} | MACD={macd:.2f}/{macd_sig:.2f} (H:{macd_hist:+.2f}) | VolRatio={vol_ratio:.1f}x")
