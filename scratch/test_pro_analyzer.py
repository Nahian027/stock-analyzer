import sys
import os
sys.path.insert(0, os.path.abspath('.'))
import pandas as pd
import numpy as np
from app import fetch_authentic_history, get_comprehensive_stock_analysis

def test_pro_analyzer(sym: str, ltp: float):
    df_h = fetch_authentic_history(sym, days=60)
    analysis = get_comprehensive_stock_analysis(sym, ltp, ltp*1.01, ltp*0.99, 500000, ltp, 0.5, 0.3)
    print(f"Testing {sym} (LTP {ltp})...")
    print(f"Data length: {len(df_h)}")
    return analysis

if __name__ == "__main__":
    test_pro_analyzer("SQURPHARMA", 220.0)
