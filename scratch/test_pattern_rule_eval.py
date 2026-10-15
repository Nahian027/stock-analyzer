import sys
import os
sys.path.insert(0, os.path.abspath('.'))
import pandas as pd
import numpy as np
from app import fetch_authentic_history, get_comprehensive_stock_analysis

def evaluate_stock_pattern_rules(selected_stock: str, ltp_sel: float, analyzed_df: pd.DataFrame, detected_chart_patterns: list, stock_setup: dict, stock_analysis: dict) -> dict:
    ltp = float(ltp_sel)
    
    # 20-Day VMA and current volume
    if 'Vol_SMA_20' in analyzed_df.columns and not pd.isna(analyzed_df['Vol_SMA_20'].iloc[-1]):
        vol_sma_20 = float(analyzed_df['Vol_SMA_20'].iloc[-1])
    elif len(analyzed_df) >= 20:
        vol_sma_20 = float(analyzed_df['volume'].iloc[-20:].mean())
    else:
        vol_sma_20 = float(analyzed_df['volume'].mean()) if len(analyzed_df) > 0 else 1.0
    vol_sma_20 = max(vol_sma_20, 1.0)
    
    curr_vol = float(analyzed_df['volume'].iloc[-1]) if 'volume' in analyzed_df.columns and len(analyzed_df) > 0 else 0.0
    vol_ratio = curr_vol / vol_sma_20

    # Rule 1: Breakout & Volume
    best_cp = detected_chart_patterns[0] if detected_chart_patterns else {}
    neckline = float(best_cp.get('neckline', 0.0))
    is_pattern_neckline = (neckline > 0)
    
    if not is_pattern_neckline:
        high_20 = float(analyzed_df['high'].iloc[-20:].max()) if len(analyzed_df) >= 20 else float(analyzed_df['high'].max())
        ema_20 = float(analyzed_df['EMA_20'].iloc[-1]) if 'EMA_20' in analyzed_df.columns and not pd.isna(analyzed_df['EMA_20'].iloc[-1]) else ltp
        neckline = round(high_20, 2)
        breakout_diff_pct = ((ltp - high_20) / high_20) * 100 if high_20 > 0 else 0.0
        has_breakout = (ltp >= high_20 * 0.995)
        near_breakout = (abs(breakout_diff_pct) <= 2.0)
        level_label = "২০-দিনের সর্বোচ্চ রেজিস্ট্যান্স"
    else:
        breakout_diff_pct = ((ltp - neckline) / neckline) * 100 if neckline > 0 else 0.0
        has_breakout = (ltp >= neckline)
        near_breakout = (abs(breakout_diff_pct) <= 2.0)
        level_label = f"{best_cp.get('name', 'প্যাটার্ন')} নেকলাইন"

    vol_confirmed = (vol_ratio >= 1.0)
    
    if has_breakout and vol_confirmed:
        r1_badge = "✅ ব্রেকআউট নিশ্চিত ও ভলিউম সমর্থিত"
        r1_bg = "#dcfce7"; r1_fg = "#15803d"; r1_border = "#86efac"
        r1_eval = f"প্রাইস (Tk {ltp:.2f}) {level_label} (Tk {neckline:.2f}) এর উপরে অবস্থান করছে এবং ভলিউম ২০-দিনের গড়ের {vol_ratio:.2f}x। এটি নিয়ম অনুযায়ী শক্তিশালী এন্ট্রি ও আপট্রেন্ড রাইডের সংকেত।"
    elif has_breakout and not vol_confirmed:
        r1_badge = "⚠️ লো-ভলিউম ব্রেকআউট (সতর্কতা)"
        r1_bg = "#fef3c7"; r1_fg = "#b45309"; r1_border = "#fde68a"
        r1_eval = f"প্রাইস {level_label} (Tk {neckline:.2f}) অতিক্রম করেছে, তবে ভলিউম ২০-দিনের গড়ের চেয়ে কম ({vol_ratio:.2f}x VMA)। ফেক ব্রেকআউটের ঝুঁকি থাকায় ভলিউম বৃদ্ধির অপেক্ষা করুন।"
    elif near_breakout:
        r1_badge = "⏳ ব্রেকআউট দ্বারপ্রান্তে (টেস্ট চলছে)"
        r1_bg = "#eff6ff"; r1_fg = "#1d4ed8"; r1_border = "#bfdbfe"
        r1_eval = f"প্রাইস {level_label} (Tk {neckline:.2f}) স্পর্শ করার চেষ্টা করছে (দূরত্ব {abs(breakout_diff_pct):.1f}%)। ভলিউমসহ এই লেভেলের উপরে ক্লোজ হলে নিশ্চিত ব্রেকআউট ঘটবে।"
    else:
        r1_badge = "⚪ রেঞ্জবাউন্ড / ব্রেকআউটের নিচে"
        r1_bg = "#f1f5f9"; r1_fg = "#475569"; r1_border = "#cbd5e1"
        r1_eval = f"প্রাইস বর্তমানে {level_label} (Tk {neckline:.2f}) এর নিচে কনসোলিডেশন রেঞ্জে অবস্থান করছে। নতুন কেনাকাটার পূর্বে কি-লেভেল ব্রেকআউটের অপেক্ষা করা নিরাপদ।"

    # Rule 2: Strict Stop Loss
    sl_val = float(best_cp.get('stop_loss', 0.0))
    if sl_val <= 0:
        sl_val = float(stock_setup.get('floor', stock_analysis.get('stop_loss', ltp * 0.95)))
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

    # Rule 3: Target Execution & Profit Booking
    target_val = float(best_cp.get('target', 0.0))
    if target_val <= 0:
        target_val = float(stock_setup.get('target', stock_analysis.get('target_price', ltp * 1.08)))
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
    elif buffer_pct < 2.0:
        exec_title = "⚠️ সাপোর্ট টেস্ট ও সতর্ক পর্যবেক্ষণ (Testing Floor - High Caution)"
        exec_color = "#c2410c"; exec_bg = "#fff7ed"; exec_border = "#fdba74"
        exec_action = f"স্টপ লসের কাছাকাছি থাকায় নতুন ক্রয় ঝুঁকিপূর্ণ। সাপোর্ট ধরে রেখে রিবাউন্ড করলে তবেই বিবেচনা করুন, অন্যথায় এক্সিটের প্রস্তুতি রাখুন।"
    else:
        exec_title = "⚖️ কনসোলিডেশন ও গঠনমূলক পর্যায় (Consolidation - Hold with SL)"
        exec_color = "#1e40af"; exec_bg = "#eff6ff"; exec_border = "#93c5fd"
        exec_action = f"শেয়ারটি নির্ধারিত রেঞ্জে ট্রেড হচ্ছে। স্টপ লস Tk {sl_val:.2f} অক্ষুণ্ণ রেখে টার্গেট Tk {target_val:.2f} এর জন্য ধৈর্য সহকারে অপেক্ষা করুন।"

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
        "exec_title": exec_title, "exec_color": exec_color, "exec_bg": exec_bg, "exec_border": exec_border, "exec_action": exec_action
    }

if __name__ == "__main__":
    for sym in ["SQURPHARMA", "BEXIMCO", "GP"]:
        analysis = get_comprehensive_stock_analysis(sym, 220, 222, 218, 500000, 219, 1, 0.45)
        res = evaluate_stock_pattern_rules(sym, 220, analysis["df_indicators"], analysis["patterns"], analysis["stock_setup"], analysis)
        print(f"=== {sym} ===")
        print("R1:", res["r1_badge"], "->", res["r1_eval"][:60])
        print("R2:", res["r2_badge"], "->", res["r2_eval"][:60])
        print("R3:", res["r3_badge"], "->", res["r3_eval"][:60])
        print("EXEC:", res["exec_title"], "->", res["exec_action"][:60])
