import datetime
import time
import pytz
import pandas as pd
import yfinance as yf

# ==============================================================================
# 1. सुरक्षा सेटिंग्स (केवल PAPER मोड | ADX > 25 + 15m ट्रेंड फ़िल्टर के साथ)
# ==============================================================================
MODE = "PAPER"                 # असली पैसा बिल्कुल न लगाएं, केवल ट्रायल रखें
MAX_DAILY_LOSS = 1500.0        # दिन का मैक्स लॉस लॉक
MAX_TRADE_PER_DAY = 2          # दिन में अधिकतम 2 पक्के ट्रेड

LOT_SIZE = 75                  # Nifty 1 लॉट
OPT_SL_POINTS = 15.0           # छोटा SL (15 पॉइंट)
MIN_ADX_STRENGTH = 25.0        # 25 से कम ADX (सुस्त बाज़ार) में कोई ट्रेड नहीं!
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

print(f"🛡️ सुधारित ALGO चालू (15m ट्रेंड + ADX > {MIN_ADX_STRENGTH} फ़िल्टर) | मोड: [{MODE}]", flush=True)

def get_strong_trend():
    try:
        # झूठे सिग्नल से बचने के लिए 15-मिनट का डेटा
        df = yf.Ticker("^NSEI").history(period="5d", interval="15m")
        if len(df) < 30:
            return "WAIT", 0.0, 0.0

        # 21 EMA
        df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()

        # ADX (14) की गणना — बाज़ार की ताकत मापने के लिए
        up_move = df["High"].diff()
        down_move = -df["Low"].diff()
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

        tr = pd.concat([
            df["High"] - df["Low"],
            (df["High"] - df["Close"].shift()).abs(),
            (df["Low"] - df["Close"].shift()).abs()
        ], axis=1).max(axis=1)

        atr = tr.rolling(14).mean()
        plus_di = 100 * (plus_dm.rolling(14).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(14).mean() / atr)
        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
        adx = round(float(dx.rolling(14).mean().iloc[-1]), 2)

        ltp = round(float(df["Close"].iloc[-1]), 2)
        ema = round(float(df["EMA21"].iloc[-1]), 2)

        # शर्त: ADX > 25 हो तभी असली मूवमेंट माना जाएगा!
        if adx < MIN_ADX_STRENGTH:
            return "SIDEWAYS_SKIP", ltp, adx

        if ltp > ema and plus_di.iloc[-1] > minus_di.iloc[-1]:
            return "CALL (CE)", ltp, adx
        elif ltp < ema and minus_di.iloc[-1] > plus_di.iloc[-1]:
            return "PUT (PE)", ltp, adx

        return "WAIT", ltp, adx
    except Exception:
        return "WAIT", 0.0, 0.0

while True:
    try:
        now = datetime.datetime.now(ist)
        curr_time = now.time()

        # सुबह 9:45 AM तक के शुरुआती झटकों से बचें
        if curr_time < datetime.time(9, 45):
            print(f"[{now.strftime('%H:%M:%S')}] सुबह के झटकों से बचने के लिए 9:45 AM का इंतज़ार...", flush=True)
            time.sleep(15)
            continue

        if curr_time >= datetime.time(15, 15):
            print(f"\n⏰ 3:15 PM: सत्र समाप्त! कुल ट्रेड: {trades_today} | फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        if total_day_pnl <= -MAX_DAILY_LOSS:
            print(f"\n🛑 [LOSS LOCK] ₹{MAX_DAILY_LOSS} लॉस सीमा पूरी! एल्गो बंद।", flush=True)
            break

        if not in_position and trades_today >= MAX_TRADE_PER_DAY:
            print(f"\n🔒 आज के {MAX_TRADE_PER_DAY} पक्के ट्रेड पूरे हो चुके हैं।", flush=True)
            break

        signal, spot, adx = get_strong_trend()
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
                print(f"\n🚀 [पक्का ट्रेंड #{trades_today}] Nifty {strike} {opt_type} @ ₹{opt_entry} (ADX: {adx}) | SL: ₹{opt_sl}\n", flush=True)
            else:
                status = f"सुस्त बाज़ार (ADX: {adx} < 25) — ट्रेड नहीं लेंगे" if signal == "SIDEWAYS_SKIP" else f"इंतज़ार (ADX: {adx})"
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | {status} | दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
        else:
            move = (spot - spot_entry) if "CALL" in opt_type else (spot_entry - spot)
            curr_prem = round(opt_entry + (move * 0.45), 2)
            pts = round(curr_prem - opt_entry, 2)

            if curr_prem > opt_high:
                opt_high = curr_prem
                if pts >= 20:
                    opt_sl = max(opt_sl, opt_entry, round(opt_high - 18.0, 2))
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
