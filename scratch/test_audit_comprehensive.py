import os, sys
sys.path.insert(0, os.path.abspath("."))
import pandas as pd
import numpy as np
from core_engine import generate_deep_bengali_stock_audit, to_bn_num

def run_tests():
    print("Testing generate_deep_bengali_stock_audit...")
    
    # 1. Bearish scenario matching screenshot
    dates = pd.date_range("2026-10-07", periods=6, freq="B")
    bearish_df = pd.DataFrame({
        "open": [245.0, 244.0, 242.0, 241.0, 241.0, 240.0],
        "high": [246.0, 244.5, 242.5, 241.5, 241.0, 240.5],
        "low": [243.0, 241.0, 239.5, 238.0, 238.0, 237.5],
        "close": [245.0, 242.5, 241.0, 239.5, 239.0, 238.6],
        "volume": [40000, 50000, 45000, 55000, 60000, 103154]
    }, index=dates)
    
    setup_bear = {"floor": 231.4, "target": 248.0, "score": 38, "signal": "SELL"}
    res_bear = generate_deep_bengali_stock_audit("TEST_BEAR", bearish_df, setup_info=setup_bear)
    
    assert res_bear["is_bearish"] == True, "Should be detected as bearish"
    assert "না, এটি এই মুহূর্তে খুব একটা ভালো বা পজিটিভ সাইন নয়" in res_bear["headline"]
    assert "টানা দরপতন (Continuous Downtrend)" in res_bear["pillar1"]
    assert "ভলিউমের অস্বাভাবিক বৃদ্ধি" in res_bear["pillar2"]
    assert "সেলারদের আধিপত্য" in res_bear["pillar3"]
    assert "সারসংক্ষেপ" in res_bear["pillar4"]
    assert "table_html" in res_bear and len(res_bear["table_html"]) > 100
    print("✓ Test 1: Bearish Downtrend with Volume Spike passed!")
    
    # 2. Bullish scenario
    bullish_df = pd.DataFrame({
        "open": [100.0, 102.0, 104.0, 106.0, 108.0, 110.0],
        "high": [102.5, 104.5, 106.5, 108.5, 111.0, 115.0],
        "low": [99.5, 101.5, 103.5, 105.5, 107.5, 109.5],
        "close": [102.0, 104.0, 106.0, 108.0, 110.5, 114.5],
        "volume": [50000, 60000, 70000, 80000, 95000, 250000]
    }, index=dates)
    
    setup_bull = {"floor": 105.0, "target": 125.0, "score": 82, "signal": "STRONG BUY"}
    res_bull = generate_deep_bengali_stock_audit("TEST_BULL", bullish_df, setup_info=setup_bull)
    
    assert res_bull["is_good_sign"] == True, "Should be detected as good sign"
    assert "হ্যাঁ, এটি এই মুহূর্তে একটি অত্যন্ত সম্ভাবনাময় ও পজিটিভ সাইন" in res_bull["headline"]
    assert "ধারাবাহিক মূল্যবৃদ্ধি (Continuous Uptrend)" in res_bull["pillar1"]
    assert "ভলিউমের ব্যাপক স্ফীতি সহ মূল্যবৃদ্ধি" in res_bull["pillar2"]
    assert "বায়ারদের আধিপত্য" in res_bull["pillar3"]
    print("✓ Test 2: Bullish Uptrend with Institutional Surge passed!")
    
    # 3. Bengali Numeral Conversion
    assert to_bn_num("103,154") == "১০৩,১৫৪"
    assert to_bn_num("2.47") == "২.৪৭"
    assert to_bn_num("238.60") == "২৩৮.৬০"
    print("✓ Test 3: Bengali Digit Conversion passed!")
    
    print("\nALL DEEP BENGALI AUDIT TESTS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()
