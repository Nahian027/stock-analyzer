import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import get_unified_stock_analysis_payload, get_live_market_feeds, WATCHLIST_STOCKS

feed = get_live_market_feeds()
quotes = feed['unified']
print("=" * 70)
print("LIVE WATCHLIST STOCK AUDIT WITH PRO QUANTITATIVE ENGINE")
print("=" * 70)
for item in WATCHLIST_STOCKS:
    sym = item['symbol']
    res = get_unified_stock_analysis_payload(sym, quotes)
    t = res.get('tech', {})
    print(f"[{sym}] LTP: {res.get('ltp')} ({res.get('pct_change')}%) | Score: {res.get('score')}/100 | Signal: {res.get('signal')}")
    print(f"   Trigger: {res.get('trigger_tag')}")
    print(f"   Indicators: 1D RSI={res.get('rsi_1d')} | 5M RSI={res.get('rsi_5m')} | MACD={t.get('macd')} (Sig: {t.get('macd_signal')}) | 20EMA={t.get('ema_20')} | 50SMA={t.get('sma_50')} | 200SMA={t.get('sma_200')}")
    print(f"   Levels: Floor={res.get('floor')} ({res.get('floor_pct')}%) | Target={res.get('target')} (+{res.get('target_pct')}%) | RRR=1:{res.get('rrr')}")
    print("-" * 70)
