import pandas as pd
import numpy as np
import datetime as dt

BN_MONTHS = {
    1: "জানুয়ারি", 2: "ফেব্রুয়ারি", 3: "মার্চ", 4: "এপ্রিল",
    5: "মে", 6: "জুন", 7: "জুলাই", 8: "আগস্ট",
    9: "সেপ্টেম্বর", 10: "অক্টোবর", 11: "নভেম্বর", 12: "ডিসেম্বর"
}

def format_bn_date(d) -> str:
    if isinstance(d, (pd.Timestamp, dt.datetime, dt.date)):
        return f"{d.day} {BN_MONTHS.get(d.month, '')}"
    return str(d)

def generate_deep_bengali_stock_audit(sym: str, df: pd.DataFrame, live_quote: dict = None, setup_info: dict = None) -> dict:
    if df is None or len(df) < 5:
        return {
            "is_good_sign": False,
            "headline": "পর্যাপ্ত ডাটা পাওয়া যায়নি",
            "recent_table": pd.DataFrame(),
            "analysis_text": "পর্যালোচনার জন্য পর্যাপ্ত ঐতিহাসিক লেনদেন ডাটা পাওয়া যায়নি।"
        }
    
    # Sort chronologically
    df_sorted = df.copy().sort_index(ascending=True)
    
    # If live quote available, sync last row
    if live_quote and live_quote.get("ltp", 0) > 0:
        latest_idx = df_sorted.index[-1]
        df_sorted.loc[latest_idx, 'close'] = float(live_quote["ltp"])
        if live_quote.get("high", 0) > 0:
            df_sorted.loc[latest_idx, 'high'] = max(df_sorted.loc[latest_idx, 'high'], float(live_quote["high"]))
        if live_quote.get("low", 0) > 0:
            df_sorted.loc[latest_idx, 'low'] = min(df_sorted.loc[latest_idx, 'low'], float(live_quote["low"]))
        if live_quote.get("volume", 0) > 0:
            df_sorted.loc[latest_idx, 'volume'] = float(live_quote["volume"])
            
    # Take last 6 trading sessions
    recent_df = df_sorted.tail(6).copy()
    
    # Calculate daily changes
    recent_rows = []
    closes = recent_df['close'].tolist()
    volumes = recent_df['volume'].tolist()
    opens = recent_df['open'].tolist()
    highs = recent_df['high'].tolist()
    lows = recent_df['low'].tolist()
    dates = recent_df.index.tolist()
    
    for i in range(1, len(recent_df)):
        prev_c = closes[i-1]
        curr_c = closes[i]
        curr_vol = volumes[i]
        curr_open = opens[i]
        curr_h = highs[i]
        curr_l = lows[i]
        chg = curr_c - prev_c
        pct = (chg / prev_c) * 100 if prev_c > 0 else 0.0
        val_cr = (curr_c * curr_vol) / 10000000.0
        d_label = format_bn_date(dates[i])
        
        recent_rows.append({
            "date": d_label,
            "date_raw": dates[i],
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
        return {}

    # Latest session details
    last_rec = recent_rows[-1]
    last_date = last_rec["date"]
    last_close = last_rec["close"]
    last_chg = last_rec["change"]
    last_pct = last_rec["pct_change"]
    last_vol = last_rec["volume"]
    last_val_cr = last_rec["value_cr"]
    
    # 20-day benchmark volume
    vol_hist = df_sorted['volume'].iloc[-22:-1] if len(df_sorted) >= 22 else df_sorted['volume'].iloc[:-1]
    avg_vol_20 = float(vol_hist.mean()) if len(vol_hist) > 0 else float(last_vol)
    vol_ratio = last_vol / max(1.0, avg_vol_20)
    
    # Count consecutive negative / positive days
    consec_neg = 0
    consec_pos = 0
    neg_dates = []
    pos_dates = []
    for r in reversed(recent_rows):
        if r["pct_change"] < 0:
            if consec_pos == 0:
                consec_neg += 1
                neg_dates.insert(0, r["date"])
            else:
                break
        elif r["pct_change"] > 0:
            if consec_neg == 0:
                consec_pos += 1
                pos_dates.insert(0, r["date"])
            else:
                break
        else:
            break
            
    # Technical setup params if passed
    floor_val = setup_info.get("floor", round(last_close * 0.97, 2)) if setup_info else round(last_close * 0.97, 2)
    target_val = setup_info.get("target", round(last_close * 1.06, 2)) if setup_info else round(last_close * 1.06, 2)
    score_val = setup_info.get("score", 50) if setup_info else 50
    signal_val = setup_info.get("signal", "HOLD") if setup_info else "HOLD"
    rsi_1d = setup_info.get("rsi_1d", 50.0) if setup_info else 50.0
    rsi_5m = setup_info.get("rsi_5m", 50.0) if setup_info else 50.0
    
    # Classify overall sentiment: Is this a good sign?
    is_bearish = (consec_neg >= 2 and last_pct < 0) or (last_pct < -1.0 and vol_ratio > 1.1) or (score_val < 45 and last_pct < 0) or ("SELL" in signal_val.upper())
    is_bullish = (consec_pos >= 2 and last_pct > 0) or (last_pct > 1.0 and vol_ratio > 1.1) or (score_val >= 60 and last_pct >= 0) or ("BUY" in signal_val.upper())
    
    if is_bearish:
        verdict_badge = "❌ নেতিবাচক সংকেত (Bearish Caution)"
        verdict_color = "#dc2626"
        headline = "না, এটি এই মুহূর্তে খুব একটা ভালো বা পজিটিভ সাইন নয়। চার্টে দেওয়া স্টক ডাটা ও ভলিউমের ট্রেন্ড বিশ্লেষণ করলে কয়েকটি নেতিবাচক দিক স্পষ্ট হয়ে ওঠে:"
    elif is_bullish:
        verdict_badge = "✅ পজিটিভ সংকেত (Bullish Momentum)"
        verdict_color = "#16a34a"
        headline = "হ্যাঁ, এটি এই মুহূর্তে একটি অত্যন্ত সম্ভাবনাময় ও পজিটিভ সাইন! চার্টে দেওয়া স্টক ডাটা ও ভলিউমের ট্রেন্ড বিশ্লেষণ করলে কয়েকটি জোরালো ইতিবাচক দিক স্পষ্ট হয়ে ওঠে:"
    else:
        verdict_badge = "⚖️ নিরপেক্ষ / কনসলিডেশন (Neutral Range)"
        verdict_color = "#d97706"
        headline = "এটি এই মুহূর্তে খুব ভালো বা খারাপ কোনো স্পষ্ট একপাক্ষিক সাইন নয়, বরং একটি নিরপেক্ষ বা কনসলিডেশন সংকেত। চার্টের ডাটা ও ভলিউমের ট্রেন্ড বিশ্লেষণ করলে নিচের বিষয়গুলো লক্ষণীয়:"
        
    # Pillar 1: Trend Dynamics
    if consec_neg >= 2:
        start_up_date = recent_rows[-(consec_neg+1)]["date"] if len(recent_rows) > consec_neg else "পূর্ববর্তী সেশনের"
        dates_str = ", ".join(neg_dates[:-1]) + f" এবং {neg_dates[-1]}" if len(neg_dates) > 1 else neg_dates[0]
        pillar1 = (
            f"১. টানা দরপতন (Continuous Downtrend): {start_up_date}-এর পর থেকে গত {consec_neg}টি কার্যদিবসে "
            f"({dates_str}) শেয়ারটির দাম নিয়মিত কমেছে এবং প্রতিটি ক্লোজিং লাল ঘরে বা নেতিবাচক ধারায় শেষ হয়েছে। "
            f"{last_date} তারিখে দাম আরও {abs(last_pct):.2f}% কমে {last_close:.2f}-এ নেমে এসেছে।"
        )
    elif consec_pos >= 2:
        start_down_date = recent_rows[-(consec_pos+1)]["date"] if len(recent_rows) > consec_pos else "পূর্ববর্তী সেশনের"
        dates_str = ", ".join(pos_dates[:-1]) + f" এবং {pos_dates[-1]}" if len(pos_dates) > 1 else pos_dates[0]
        pillar1 = (
            f"১. ধারাবাহিক মূল্যবৃদ্ধি (Continuous Uptrend): {start_down_date}-এর পর থেকে গত {consec_pos}টি কার্যদিবসে "
            f"({dates_str}) শেয়ারটির দাম নিয়মিত বেড়েছে এবং প্রতিটি ক্লোজিং সবুজ ঘরে বা ঊর্ধ্বমুখী ধারায় শেষ হয়েছে। "
            f"{last_date} তারিখে দাম আরও +{abs(last_pct):.2f}% বেড়ে {last_close:.2f}-এ উন্নীত হয়েছে।"
        )
    else:
        min_p = min(r["low"] for r in recent_rows)
        max_p = max(r["high"] for r in recent_rows)
        pillar1 = (
            f"১. রেঞ্জবাউন্ড ওঠানামা (Range-bound Consolidation): সাম্প্রতিক {len(recent_rows)}টি কার্যদিবসে শেয়ারটির দাম "
            f"একটি নির্দিষ্ট রেঞ্জে (Tk {min_p:.2f} – Tk {max_p:.2f}) ওঠা-নামা করছে। {last_date} তারিখে দাম "
            f"{last_pct:+.2f}% পরিবর্তিত হয়ে {last_close:.2f} টাকায় ক্লোজ হয়েছে, যা স্পষ্ট একমুখী ট্রেন্ডের অভাব নির্দেশ করে।"
        )
        
    # Pillar 2: Volume Dynamics
    if last_pct < 0 and vol_ratio >= 1.2:
        pillar2 = (
            f"২. ভলিউমের অস্বাভাবিক বৃদ্ধি (Volume Spike with Price Drop): {last_date} লক্ষ্য করলে দেখবেন, "
            f"আগের দিনগুলোর তুলনায় ভলিউম বা লেনদেনের পরিমাণ অনেক বেড়ে গেছে ({last_vol:,} শেয়ার এবং {last_val_cr:.2f} কোটি টাকার লেনদেন, "
            f"যা ২০-দিনের গড় ভলিউমের {vol_ratio:.1f} গুণ)। দাম কমার দিনে যখন ভলিউম হঠাৎ করে এত বেড়ে যায়, তার মানে হলো বাজারে বড় ধরনের "
            f"প্যানিক সেলিং (Panic Selling) বা প্রফিট টেকিং বা হেভি সেল প্রেশার কাজ করছে। অর্থাৎ, বিক্রেতারা কম দামে হলেও শেয়ার ছাড়তে চাচ্ছেন।"
        )
    elif last_pct < 0 and vol_ratio < 0.85:
        pillar2 = (
            f"২. ভলিউম হ্রাস ও সেলিং ড্রাই-আপ (Volume Dry-up on Pullback): {last_date} লক্ষ্য করলে দেখবেন, "
            f"দাম কিছুটা কমলেও ভলিউম উল্লেখযোগ্যভাবে শুকিয়ে গেছে ({last_vol:,} শেয়ার এবং {last_val_cr:.2f} কোটি টাকার লেনদেন, "
            f"যা গড়ের চেয়ে কম)। দাম কমার সময় ভলিউম হ্রাস পাওয়া নির্দেশ করে যে বাজারে বড় কোনো প্রাতিষ্ঠানিক প্যানিক সেলিং নেই, এটি কেবল একটি "
            f"সাধারণ রিটেইল পুলব্যাক বা বিক্রেতাদের ক্লান্তির লক্ষণ (Seller Exhaustion)।"
        )
    elif last_pct > 0 and vol_ratio >= 1.2:
        pillar2 = (
            f"২. ভলিউমের ব্যাপক বৃদ্ধি সহ মূল্যবৃদ্ধি (Volume Spike with Price Surge): {last_date} লক্ষ্য করলে দেখবেন, "
            f"আগের দিনগুলোর তুলনায় ভলিউম বা লেনদেনের পরিমাণ ব্যাপক বেড়ে গেছে ({last_vol:,} শেয়ার এবং {last_val_cr:.2f} কোটি টাকার লেনদেন, "
            f"যা ২০-দিনের গড় ভলিউমের {vol_ratio:.1f} গুণ)। দাম বাড়ার সাথে সাথে ভলিউমের এই শক্তিশালী উত্থান নিশ্চিত করে যে বড় প্রাতিষ্ঠানিক "
            f"ফান্ড বা স্মার্ট মানি শেয়ারটিতে সক্রিয়ভাবে বাই করছে (Institutional Accumulation)।"
        )
    elif last_pct > 0 and vol_ratio < 0.85:
        pillar2 = (
            f"২. কম ভলিউমে মূল্যবৃদ্ধি (Low Volume Rally Warning): {last_date} তারিখে দাম বাড়লেও ভলিউম তুলনামূলক কম ছিল "
            f"({last_vol:,} শেয়ার এবং {last_val_cr:.2f} কোটি টাকার লেনদেন)। বড় ভলিউমের সমর্থন ছাড়া মূল্যবৃদ্ধি অনেক সময় দীর্ঘস্থায়ী "
            f"হয় না, তাই রেজিস্ট্যান্সের কাছাকাছি অতিরিক্ত দামে নতুন বাই করার ক্ষেত্রে সতর্কতা বাঞ্ছনীয়।"
        )
    else:
        pillar2 = (
            f"২. ভলিউমের স্বাভাবিক লেনদেন (Balanced Volume Activity): {last_date} তারিখে {last_vol:,} শেয়ার এবং {last_val_cr:.2f} কোটি টাকার "
            f"লেনদেন হয়েছে, যা ২০-দিনের গড় ভলিউমের স্বাভাবিক সীমার মধ্যে অবস্থান করছে। বাজারে চরম কোনো অস্বাভাবিক সেল বা বাই প্রেশার দৃশ্যমান নয়।"
        )
        
    # Pillar 3: Buyer vs Seller Dominance & Candle Action
    candle_body = abs(last_close - last_rec["open"])
    candle_range = max(0.01, last_rec["high"] - last_rec["low"])
    close_pos = (last_close - last_rec["low"]) / candle_range
    upper_wick = last_rec["high"] - max(last_rec["open"], last_close)
    lower_wick = min(last_rec["open"], last_close) - last_rec["low"]
    
    if close_pos < 0.35 or (upper_wick > candle_body and last_pct <= 0):
        pillar3 = (
            f"৩. সেলারদের আধিপত্য (Seller Dominance): প্রতিটি দিনই ওপেনিং প্রাইস থেকে ক্লোজিং প্রাইস বা লো প্রাইসের দিকে চাপ বেশি "
            f"দেখা যাচ্ছে (ক্লোজিং হয়েছে ডে'জ লো Tk {last_rec['low']:.2f}-এর কাছাকাছি)। বড় আপার উইক দেখাচ্ছে যে দিনের মাঝে দাম বাড়ার চেষ্টা হলেও "
            f"বিক্রেতাদের তীব্র চাপে তা টিকতে পারেনি, যা শর্ট-টার্মে বুলস বা ক্রেতাদের দুর্বলতা এবং বেয়ারস বা বিক্রেতাদের শক্তিশালী অবস্থান নির্দেশ করে।"
        )
    elif close_pos > 0.65 or (lower_wick > candle_body and last_pct >= 0):
        pillar3 = (
            f"৩. বায়ারদের আধিপত্য (Buyer Dominance): কার্যদিবসে বায়ারদের শক্তিশালী আগ্রাসন বজায় ছিল (ক্লোজিং হয়েছে ডে'জ হাই Tk {last_rec['high']:.2f}-এর সন্নিকটে)। "
            f"দিনের নিচের স্তর থেকে বায়াররা দ্রুত শেয়ার কিনে দাম ওপরে টেনে তুলেছে, যা শর্ট-টার্মে ক্রেতাদের একচ্ছত্র নিয়ন্ত্রণ এবং বিক্রেতাদের পিছু হটার স্পষ্ট প্রমাণ।"
        )
    else:
        pillar3 = (
            f"৩. বায়ার ও সেলারদের ভারসাম্য (Market Indecision): ক্যান্ডেলটির ক্লোজিং ডে'জ রেঞ্জের মাঝামাঝি অবস্থানে সম্পন্ন হয়েছে। "
            f"ক্রেতা ও বিক্রেতা উভয় পক্ষের মধ্যেই সমান টানাপোড়েন বিদ্যমান থাকায় বাজারে এই মুহূর্তে কোনো একপক্ষ স্পষ্ট আধিপত্য বিস্তার করতে পারেনি।"
        )
        
    # Pillar 4: Technical Summary & Actionable Advice
    if is_bearish:
        pillar4 = (
            f"সারসংক্ষেপ ও করণীয়: এই মুহূর্তে স্টকটি সেল প্রেশার বা বিক্রির চাপের মধ্যে রয়েছে। সুতরাং, নতুন করে কেনার ক্ষেত্রে "
            f"আরও কিছুদিন অপেক্ষা করা এবং ট্রেন্ড রিভার্সাল বা ঘুরে দাঁড়ানোর নিশ্চিত সিগন্যাল (যেমন- ভলিউমসহ সবুজ ক্যান্ডেল বা "
            f"টার্নঅ্যারাউন্ড সাপোর্ট লেভেল Tk {floor_val:.2f}-এ স্থিতিশীলতা ও সেল প্রেশার হ্রাস) না দেখা পর্যন্ত সতর্কতা অবলম্বন করা উচিত। "
            f"যাদের কাছে শেয়ারটি রয়েছে, তারা সাপোর্ট ব্রেকআউটের ক্ষেত্রে রিস্ক ম্যানেজমেন্ট নিশ্চিত করুন।"
        )
    elif is_bullish:
        pillar4 = (
            f"সারসংক্ষেপ ও করণীয়: শেয়ারটি বর্তমানে একটি স্বাস্থ্যকর বুলিশ মোমেন্টামে রয়েছে। ভলিউম ও প্রাইস অ্যাকশন ইতিবাচক। "
            f"যাঁরা নতুন পজিশন নিতে আগ্রহী, তাঁরা সাপোর্ট Tk {floor_val:.2f}-এ কঠোর স্টপ-লস বজায় রেখে কারেন্ট লেভেল বা সামান্য পুলে "
            f"টার্গেট Tk {target_val:.2f} লক্ষ্য করে সুইং বা মোমেন্টাম ট্রেড বিবেচনা করতে পারেন।"
        )
    else:
        pillar4 = (
            f"সারসংক্ষেপ ও করণীয়: শেয়ারটি বর্তমানে কনসলিডেশন জোনে অবস্থান করছে। এই অবস্থায় তাড়াহুড়ো করে নতুন ট্রেডে না জড়িয়ে "
            f"টার্গেট/রেজিস্ট্যান্স Tk {target_val:.2f} ব্রেকআউট অথবা সাপোর্ট Tk {floor_val:.2f}-এ সফল রিভার্সালের কনফার্মেশনের জন্য অপেক্ষা করা বুদ্ধিমানের কাজ হবে।"
        )
        
    return {
        "is_good_sign": not is_bearish,
        "verdict_badge": verdict_badge,
        "verdict_color": verdict_color,
        "headline": headline,
        "pillar1": pillar1,
        "pillar2": pillar2,
        "pillar3": pillar3,
        "pillar4": pillar4,
        "recent_rows": recent_rows,
        "last_rec": last_rec,
        "floor_val": floor_val,
        "target_val": target_val,
        "score_val": score_val,
        "rsi_1d": rsi_1d,
        "rsi_5m": rsi_5m
    }

if __name__ == "__main__":
    # Test with dummy data mimicking the screenshot
    dates = pd.date_range("2026-10-07", periods=5, freq="B")
    test_df = pd.DataFrame({
        "open": [245.0, 244.0, 242.0, 241.0, 241.0],
        "high": [246.0, 244.5, 242.5, 241.5, 241.0],
        "low": [243.0, 241.0, 239.5, 238.0, 238.0],
        "close": [244.5, 241.5, 240.2, 239.0, 238.6],
        "volume": [45000, 52000, 48000, 60000, 103154]
    }, index=dates)
    
    res = generate_deep_bengali_stock_audit("TEST_STOCK", test_df)
    print("Headline:\n", res["headline"])
    print("\nPillar 1:\n", res["pillar1"])
    print("\nPillar 2:\n", res["pillar2"])
    print("\nPillar 3:\n", res["pillar3"])
    print("\nPillar 4:\n", res["pillar4"])
