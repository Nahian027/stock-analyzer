import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import fetch_authentic_history
from core_engine import calculate_rsi
import pandas as pd
import numpy as np

df = fetch_authentic_history('GP', days=360)
col_map = {c: c.capitalize() for c in df.columns}
df = df.rename(columns=col_map).copy()

close = float(df['Close'].iloc[-1])
prev_close = float(df['Close'].iloc[-2]) if len(df) >= 2 else close
pct_change = float(((close - prev_close) / (prev_close + 1e-9)) * 100)
score = 0.0

print(f"GP: Close={close}, Prev={prev_close}, PctChange={pct_change:.2f}%")

# 1. MA
ema_20_series = df['Close'].ewm(span=20, adjust=False).mean()
ema_20 = float(ema_20_series.iloc[-1])
sma_50_series = df['Close'].rolling(50, min_periods=min(10, len(df))).mean()
sma_50 = float(sma_50_series.iloc[-1])
dist_ema20 = (close - ema_20) / (ema_20 + 1e-9)
print(f"EMA20={ema_20:.2f}, SMA50={sma_50:.2f}, dist_ema20={dist_ema20:.4f}")

ma_score = 0
if close >= ema_20:
    ma_score += 20.0
elif dist_ema20 >= -0.02:
    ma_score += 15.0
elif dist_ema20 >= -0.04:
    ma_score += 8.0

if ema_20 >= sma_50:
    ma_score += 10.0
elif (ema_20 - sma_50) / (sma_50 + 1e-9) >= -0.02:
    ma_score += 5.0

print(f"MA Score: {ma_score}")

# 2. RSI
rsi = calculate_rsi(df['Close'], period=14)
rsi_score = 0
if 45.0 <= rsi <= 65.0:
    rsi_score += 25.0
elif rsi < 35.0:
    if pct_change > 0:
        rsi_score += 22.0
    else:
        rsi_score += 12.0
elif 65.0 < rsi <= 75.0:
    rsi_score += 18.0
elif 35.0 <= rsi < 45.0:
    rsi_score += 15.0
print(f"RSI={rsi:.2f}, RSI Score: {rsi_score}")

# 3. Vol
vol_ratio = 1.0
if 'Volume' in df.columns:
    vol_ma = float(df['Volume'].rolling(20, min_periods=min(3, len(df))).mean().iloc[-1])
    vol_ratio = float(df['Volume'].iloc[-1] / (vol_ma + 1e-9)) if vol_ma > 0 else 1.0
vol_score = 0
if vol_ratio >= 1.5:
    vol_score += 20.0
elif vol_ratio >= 1.0:
    vol_score += 15.0
elif vol_ratio >= 0.7:
    vol_score += 10.0
else:
    vol_score += 5.0
print(f"Vol Ratio={vol_ratio:.2f}, Vol Score: {vol_score}")

# 4. Day price action
pa_score = 0
if pct_change > 0:
    pa_score += min(10.0, 4.0 + (pct_change * 2.0))
elif pct_change == 0:
    pa_score += 4.0
print(f"PA Score: {pa_score}")

total = ma_score + rsi_score + vol_score + pa_score
print(f"Total Score: {total}")
