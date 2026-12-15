import datetime
import time
import pytz
import pandas as pd
import yfinance as yf

# ==============================================================================
# 1. 1-LOSS RECOVERY & PROFIT-STOP ALGO (केवल PAPER मोड — बिना पैसे के ट्रायल)
# ==============================================================================
MODE = "PAPER"                 # असली पैसा न लगाएं, केवल PAPER ट्रायल रखें
MAX_DAILY_LOSS = 1500.0        # दिन का मैक्स लॉस लॉक (दोनों ट्रेड मिलाकर)
MAX_TRADE_PER_DAY = 2          # केवल 2 ट्रेड (पहला लॉस हो तो दूसरा रिकवरी के लिए)
PROFIT_TARGET_TO_STOP = 400.0  # शुद्ध ₹400+ मुनाफा होते ही एल्गो बंद!

LOT_SIZE = 75                  # Nifty 1 लॉट
OPT_SL_POINTS = 10.0           # छोटा SL: केवल 10 पॉइंट (₹750) ताकि दूसरे ट्रेड के लिए जगह बचे!
MIN_ADX = 24.0                 # 24 से कम ADX (सुस्त बाज़ार) में ट्रेड नहीं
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

print(f"🎯 1-LOSS RECOVERY ALGO चालू | अधिकतम 2 ट्रेड | मुनाफा होते ही बंद | मोड: [{MODE}]", flush=True)

def get_signal():
    try:
        df = yf.Ticker("^NSEI").history(period="2d", interval="5m")
        if len(df) < 25:
            return "WAIT", 0.0, 0.0

        df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
        hl = df["High"] - df["Low"]
        hc = (df["High"] - df["Close"].shift()).abs()
        lc = (df["Low"] - df["Close"].shift()).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        atr = tr.rolling(10).mean()
        hl2 = (df["High"] + df["Low"]) / 2
        upper = hl2 + (2.0 * atr)
        lower = hl2 - (2.0 * atr)

        uptrend = True
        for i in range(1, len(df)):
            if df["Close"].iloc[i] > upper.iloc[i - 1]:
                uptrend = True
            elif df["Close"].iloc[i] < lower.iloc[i - 1]:
                uptrend = False

        up_move = df["High"].diff()
        down_move = -df["Low"].diff()
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
        atr14 = tr.rolling(14).mean()
        plus_di = 100 * (plus_dm.rolling(14).mean() / atr14)
        minus_di = 100 * (minus_dm.rolling(14).mean() / atr14)
        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
        adx = round(float(dx.rolling(14).mean().iloc[-1]), 2)

        ltp = round(float(df["Close"].iloc[-1]), 2)
        ema = round(float(df["EMA21"].iloc[-1]), 2)

        if adx < MIN_ADX:
            return "SIDEWAYS", ltp, adx

        if uptrend and ltp > ema:
            return "CALL (CE)", ltp, adx
        elif not uptrend and ltp < ema:
            return "PUT (PE)", ltp, adx

        return "WAIT", ltp, adx
    except Exception:
        return "WAIT", 0.0, 0.0

while True:
    try:
        now = datetime.datetime.now(ist)
        curr_time = now.time()

        if curr_time < datetime.time(9, 25):
            print(f"[{now.strftime('%H:%M:%S')}] शुरुआती झटकों से बचने के लिए 9:25 AM का इंतज़ार...", flush=True)
            time.sleep(15)
            continue

        if curr_time >= datetime.time(15, 15):
            print(f"\n⏰ 3:15 PM: सत्र समाप्त! कुल ट्रेड: {trades_today} | फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        # 1. मुनाफा होते ही एल्गो बंद (चाहे पहले ट्रेड में हो या दूसरे रिकवरी ट्रेड में)
        if not in_position and total_day_pnl >= PROFIT_TARGET_TO_STOP:
            print(f"\n🏆 [PROFIT BOOKED & STOP] शुद्ध मुनाफा ₹{round(total_day_pnl, 2)} बुक! आज के लिए एल्गो बंद।", flush=True)
            break

        # 2. अधिकतम लॉस लॉक (₹1,500)
        if total_day_pnl <= -MAX_DAILY_LOSS:
            print(f"\n🛑 [LOSS LOCK] ₹{MAX_DAILY_LOSS} लॉस सीमा पूरी! एल्गो बंद।", flush=True)
            break

        # 3. अधिकतम 2 ट्रेड पूरे होने पर बंद
        if not in_position and trades_today >= MAX_TRADE_PER_DAY:
            print(f"\n🔒 आज के दोनों ट्रेड पूरे हो चुके हैं। फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        signal, spot, adx = get_signal()
        if spot == 0:
            time.sleep(5)
            continue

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
                label = "पहला ट्रेड" if trades_today == 1 else "दूसरा (रिकवरी) ट्रेड"
                print(f"\n🚀 [{label} #{trades_today}/2] Nifty {strike} {opt_type} @ ₹{opt_entry} (ADX: {adx}) | SL: ₹{opt_sl}\n", flush=True)
            else:
                msg = f"सुस्त बाज़ार (ADX: {adx} < 24)" if signal == "SIDEWAYS" else f"इंतज़ार (ADX: {adx})"
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | {msg} | दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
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
            print(f"[{now.strftime('%H:%M:%S')}] {strike} {opt_type} | भाव: ₹{curr_prem} | SL: ₹{opt_sl} | कुल P&L: ₹{live_net}", flush=True)

            if curr_prem <= opt_sl or live_net <= -MAX_DAILY_LOSS:
                total_day_pnl += running_pnl
                print(f"\n🏁 [EXIT] {strike} {opt_type} @ ₹{curr_prem} | ट्रेड P&L: ₹{running_pnl} | कुल दिन: ₹{round(total_day_pnl, 2)}\n", flush=True)
                in_position = False

        time.sleep(5)

    except Exception as e:
        print("⚠️ अस्थायी एरर:", e, flush=True)
        time.sleep(5)
