import datetime
import time
import pytz
import pandas as pd
import yfinance as yf

# ==============================================================================
# 100% मुफ्त पेपर ट्रेडिंग (Nifty Options - दिन भर में अधिकतम 10 ट्रेड)
# ==============================================================================
MAX_DAILY_LOSS = 1500.0        # सुरक्षा लॉक: दिन का कुल लॉस ₹1,500 होते ही बंद
MAX_TRADE_PER_DAY = 10         # दिन भर में अधिकतम 10 ट्रेड करेगा
LOT_SIZE = 75                  # Nifty 1 लॉट
OPT_SL_POINTS = 15.0           # छोटा SL: 15 पॉइंट (₹1,125)
# ==============================================================================

ist = pytz.timezone("Asia/Kolkata")
in_position = False
opt_type = ""
strike = 0
spot_entry = 0.0
opt_entry = 95.0
opt_sl = 0.0
opt_high = 0.0

total_day_pnl = 0.0
trades_today = 0

print("🚀 GITHUB CLOUD ALGO (10-ट्रेड वर्जन) चालू हो गया है!", flush=True)

def get_nifty_signal():
    try:
        # 1-मिनट और 5-मिनट मोमेंटम मिलाकर तेज़ सिग्नल ताकि दिन भर में 10 मौके मिल सकें
        df = yf.Ticker("^NSEI").history(period="1d", interval="1m")
        if len(df) < 15:
            return "WAIT", 0.0

        df["EMA9"] = df["Close"].ewm(span=9, adjust=False).mean()
        df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()

        ltp = round(float(df["Close"].iloc[-1]), 2)
        prev_ltp = round(float(df["Close"].iloc[-2]), 2)
        ema9 = round(float(df["EMA9"].iloc[-1]), 2)
        ema21 = round(float(df["EMA21"].iloc[-1]), 2)

        # ऊपर की चाल (Bullish Crossover / Momentum)
        if ltp > ema9 and ema9 > ema21 and ltp > prev_ltp:
            return "CALL (CE)", ltp
        # नीचे की चाल (Bearish Crossover / Momentum)
        elif ltp < ema9 and ema9 < ema21 and ltp < prev_ltp:
            return "PUT (PE)", ltp
        return "WAIT", ltp
    except Exception:
        return "WAIT", 0.0

while True:
    try:
        now = datetime.datetime.now(ist)
        curr_time = now.time()

        if curr_time < datetime.time(9, 20):
            print(f"[{now.strftime('%H:%M:%S')}] 9:20 AM का इंतज़ार...", flush=True)
            time.sleep(10)
            continue

        if curr_time >= datetime.time(15, 15):
            if in_position:
                _, spot = get_nifty_signal()
                move = (spot - spot_entry) if "CALL" in opt_type else (spot_entry - spot)
                curr_prem = round(opt_entry + (move * 0.45), 2)
                total_day_pnl += round((curr_prem - opt_entry) * LOT_SIZE, 2)
            print(f"\n⏰ 3:15 PM: सत्र समाप्त! कुल ट्रेड: {trades_today} | फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        if total_day_pnl <= -MAX_DAILY_LOSS:
            print(f"\n🛑 [LOSS LOCK] दिन का अधिकतम लॉस (₹{MAX_DAILY_LOSS}) पूरा! एल्गो बंद।", flush=True)
            break

        if not in_position and trades_today >= MAX_TRADE_PER_DAY:
            print(f"\n✅ आज के {MAX_TRADE_PER_DAY} ट्रेड पूरे हो चुके हैं! फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        signal, spot = get_nifty_signal()
        if spot == 0:
            time.sleep(5)
            continue

        # 1. नई एंट्री (Call या Put)
        if not in_position:
            if signal in ["CALL (CE)", "PUT (PE)"]:
                opt_type = signal
                base_strike = round(spot / 50) * 50
                strike = (base_strike + 100) if "CALL" in opt_type else (base_strike - 100)
                spot_entry = spot
                opt_entry = 95.0
                opt_high = opt_entry
                opt_sl = opt_entry - OPT_SL_POINTS
                in_position = True
                trades_today += 1
                print(f"\n🚀 [PAPER ट्रेड #{trades_today}/10] Nifty {strike} {opt_type} @ ₹{opt_entry} | SL: ₹{opt_sl}\n", flush=True)
            else:
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | अगले मूव का इंतज़ार ({trades_today}/10 ट्रेड) | कुल P&L: ₹{round(total_day_pnl, 2)}", flush=True)

        # 2. Trailing Stop-Loss के साथ निगरानी
        else:
            move = (spot - spot_entry) if "CALL" in opt_type else (spot_entry - spot)
            curr_prem = round(opt_entry + (move * 0.45), 2)
            pts = round(curr_prem - opt_entry, 2)

            if curr_prem > opt_high:
                opt_high = curr_prem
                if pts >= 15:
                    opt_sl = max(opt_sl, opt_entry, round(opt_high - 12.0, 2))
                else:
                    opt_sl = max(opt_sl, round(opt_high - OPT_SL_POINTS, 2))

            running_pnl = round(pts * LOT_SIZE, 2)
            live_net = round(total_day_pnl + running_pnl, 2)
            print(f"[{now.strftime('%H:%M:%S')}] ट्रेड #{trades_today}: {strike} {opt_type} | भाव: ₹{curr_prem} (+{pts} pt) | SL: ₹{opt_sl} | कुल दिन P&L: ₹{live_net}", flush=True)

            if curr_prem <= opt_sl or live_net <= -MAX_DAILY_LOSS:
                total_day_pnl += running_pnl
                print(f"\n🏁 [EXIT #{trades_today}] {strike} {opt_type} @ ₹{curr_prem} | ट्रेड P&L: ₹{running_pnl} | कुल दिन P&L: ₹{round(total_day_pnl, 2)}\n", flush=True)
                in_position = False
                time.sleep(10) # अगला ट्रेड लेने से पहले 10 सेकंड का छोटा ब्रेक

        time.sleep(5)
    except Exception as e:
        print("⚠️ एरर:", e, flush=True)
        time.sleep(5)

