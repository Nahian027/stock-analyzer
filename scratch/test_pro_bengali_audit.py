import sys
import os
sys.path.insert(0, os.path.abspath('.'))
import pandas as pd
import numpy as np
from core_engine import to_bn_num, BN_MONTHS, format_bn_day_month
from app import fetch_authentic_history, get_comprehensive_stock_analysis

def generate_pro_bengali_stock_audit(
    sym: str,
    df: pd.DataFrame,
    live_quote: dict = None,
    setup_info: dict = None
) -> dict:
    if df is None or len(df) < 5:
        return {"headline": "অপর্যাপ্ত ডাটা", "is_good_sign": False}

    df_sorted = df.copy().sort_index(ascending=True)

    if live_quote and live_quote.get("ltp", 0) > 0:
        latest_idx = df_sorted.index[-1]
        df_sorted.loc[latest_idx, 'close'] = float(live_quote["ltp"])
        if live_quote.get("high", 0) > 0:
            df_sorted.loc[latest_idx, 'high'] = max(df_sorted.loc[latest_idx, 'high'], float(live_quote["high"]))
        if live_quote.get("low", 0) > 0:
            df_sorted.loc[latest_idx, 'low'] = min(df_sorted.loc[latest_idx, 'low'], float(live_quote["low"]))
        if live_quote.get("volume", 0) > 0:
            df_sorted.loc[latest_idx, 'volume'] = float(live_quote["volume"])

    # Recent 6-7 sessions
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

    last_rec = recent_rows[-1]
    last_date_full = last_rec["date_str"]
    last_close = last_rec["close"]
    last_pct = last_rec["pct_change"]
    last_vol = last_rec["volume"]
    last_val_cr = last_rec["value_cr"]

    # 20-Day VMA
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

    # Setup info
    floor_val = float(setup_info.get("floor", round(last_close * 0.97, 2))) if setup_info else round(last_close * 0.97, 2)
    target_val = float(setup_info.get("target", round(last_close * 1.06, 2))) if setup_info else round(last_close * 1.06, 2)
    target_val2 = round(target_val * 1.05, 2)
    score_val = int(setup_info.get("score", 50)) if setup_info else 50
    signal_val = str(setup_info.get("signal", "HOLD")) if setup_info else "HOLD"
    floor_pct = round(((floor_val - last_close) / last_close) * 100.0, 1) if last_close > 0 else -3.0
    target_pct = round(((target_val - last_close) / last_close) * 100.0, 1) if last_close > 0 else 6.0
    target_pct2 = round(((target_val2 - last_close) / last_close) * 100.0, 1) if last_close > 0 else 11.0
    rrr_val = round(abs(target_pct / floor_pct), 1) if abs(floor_pct) > 0 else 2.0

    # ------------------ BREAKOUT MATHEMATICAL CALCULATION ------------------ #
    recent_high = max(r["high"] for r in recent_rows)
    recent_low = min(r["low"] for r in recent_rows)
    high_20 = float(df_sorted['high'].iloc[-20:].max()) if len(df_sorted) >= 20 else recent_high
    low_20 = float(df_sorted['low'].iloc[-20:].min()) if len(df_sorted) >= 20 else recent_low

    res_level = round(max(high_20, recent_high), 2)
    sup_level = round(min(low_20, recent_low), 2)
    range_spread = round(res_level - sup_level, 2)
    range_spread_pct = round((range_spread / sup_level) * 100.0, 2) if sup_level > 0 else 0.0

    dist_to_bo = round(((res_level - last_close) / res_level) * 100.0, 2)
    dist_to_sup = round(((last_close - sup_level) / last_close) * 100.0, 2)
    bo_req_vol = int(avg_vol_20 * 1.25)

    is_breakout_confirmed = (last_close >= res_level) and (vol_ratio >= 1.15)
    is_low_vol_breakout = (last_close >= res_level) and (vol_ratio < 1.15)
    is_testing_breakout = (last_close < res_level) and (dist_to_bo <= 1.5)
    is_breakdown = (last_close <= sup_level) or (consec_neg >= 3 and last_pct < -0.5)
    is_low_vol_rally = (last_pct > 0) and (vol_ratio < 0.85) and not is_breakout_confirmed

    # ------------------ ZERO-CONTRADICTION VERDICT & HEADLINE ------------------ #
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
            f"প্রাইস সাপোর্ট লেভেল {sup_bn} টাকার নিচে নেমে {close_bn} টাকায় ক্লোজ হয়েছে। ডাউনট্রেন্ড এড়াতে কঠোর স্টপ-লস কার্যকর করা জরুরি।"
        )
    else:
        bo_result_text = (
            f"<b>গাণিতিক ব্রেকআউট সিদ্ধান্ত:</b> ⚖️ <b>ব্রেকআউট এখনও ঘটেনি (অপেক্ষমাণ)।</b> "
            f"ব্রেকআউট কার্যকর হতে দামকে আরও {dist_bo_bn} বৃদ্ধি পেয়ে রেজিস্ট্যান্স {res_bn} টাকা পার হতে হবে এবং ভলিউম কমপক্ষে {req_vol_bn} শেয়ারে উন্নীত হতে হবে।"
        )

    pillar1 = (
        f"১. প্রাইস অ্যাকশন ও ব্রেকআউট গাণিতিক বিশ্লেষণ (Price Action & Breakout Math):<br>"
        f"• কনসোলিডেশন রেঞ্জ: সর্বনিম্ন {sup_bn} টাকা – সর্বোচ্চ {res_bn} টাকা (রেঞ্জ বিস্তার: {spread_bn} টাকা বা {spread_pct_bn})।<br>"
        f"• ব্রেকআউট থ্রেশহোল্ড (Key Resistance): <b>{res_bn} টাকা</b> | সাপোর্ট লেভেল: <b>{sup_bn} টাকা</b>।<br>"
        f"• বর্তমান দাম ও অবস্থান: {last_date_full} তারিখে ক্লোজিং হয়েছে <b>{close_bn} টাকায়</b> (রেজিস্ট্যান্স থেকে {dist_bo_bn} নিচে)।<br>"
        f"• {bo_result_text}"
    )

    # ------------------ PILLAR 2: VOLUME PRICE ANALYSIS (VPA) ------------------ #
    val_cr_bn = to_bn_num(f"{last_val_cr:.2f}")
    avg_vol_bn = to_bn_num(f"{int(avg_vol_20):,}")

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
        "res_level": res_level,
        "sup_level": sup_level,
        "dist_to_bo": dist_to_bo,
        "recent_rows": recent_rows
    }

if __name__ == "__main__":
    df_test = fetch_authentic_history("SQURPHARMA")
    res = generate_pro_bengali_stock_audit("SQURPHARMA", df_test, live_quote={"ltp": 220.0, "high": 222.0, "low": 218.0, "volume": 500000})
    print("VERDICT:", res["verdict_badge"])
    print("HEADLINE:", res["headline"])
    print("\nPILLAR 1:\n", res["pillar1"])
    print("\nPILLAR 2:\n", res["pillar2"])
    print("\nPILLAR 3:\n", res["pillar3"])
    print("\nPILLAR 4:\n", res["pillar4"])
