import datetime
import time
import pytz
import pandas as pd
import yfinance as yf

# ==============================================================================
# 1. मास्टर स्विच ("PAPER" = मुफ्त ट्रायल मोड)
# ==============================================================================
MODE = "PAPER"                 # इसे हमेशा "PAPER" ही रखें

MAX_DAILY_LOSS = 1500.0        # दिन का अधिकतम लॉस लॉक (₹1,500)
MAX_TRADE_PER_DAY = 5          # अधिकतम 5 ट्रेड प्रतिदिन
COOLDOWN_MINUTES = 10          # एक ट्रेड के बाद 10 मिनट का विराम

LOT_SIZE = 75                  # Nifty 1 लॉट
SMALL_PROFIT_RS = 1200.0       # छोटे ट्रेंड में ₹1,200 पर तुरंत प्रॉफिट बुक
STOPLOSS_RS = 900.0            # छोटा स्टॉप-लॉस: ₹900
# ==============================================================================

ist = pytz.timezone("Asia/Kolkata")
in_position = False
opt_type = ""
strike = 0
spot_entry = 0.0
opt_entry = 95.0
trailing_sl_rs = -STOPLOSS_RS
peak_pnl_rs = 0.0

total_day_pnl = 0.0
trades_today = 0
last_exit_time = None

print(f"🧠 [SMART ADAPTIVE ALGO] चालू | छोटा ट्रेंड = छोटा बुक | बड़ा ट्रेंड = बड़ा प्रॉफिट\n", flush=True)

def get_adaptive_signal():
    try:
        df = yf.Ticker("^NSEI").history(period="2d", interval="5m")
        if len(df) < 30:
            return "WAIT", 0.0, 0.0

        df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()

        high, low, close = df["High"], df["Low"], df["Close"]
        plus_dm = high.diff().clip(lower=0)
        minus_dm = (-low.diff()).clip(lower=0)
        plus_dm = plus_dm.where(plus_dm > minus_dm, 0.0)
        minus_dm = minus_dm.where(minus_dm > plus_dm, 0.0)

        tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
        atr = tr.rolling(14).mean()
        plus_di = 100 * (plus_dm.rolling(14).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(14).mean() / atr)
        dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
        adx = round(float(dx.rolling(14).mean().iloc[-1]), 2)

        ltp = round(float(close.iloc[-1]), 2)
        ema = round(float(df["EMA21"].iloc[-1]), 2)

        if adx < 25.0:
            return "SIDEWAYS", ltp, adx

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

        if curr_time < datetime.time(9, 20):
            print(f"[{now.strftime('%H:%M:%S')}] 9:20 AM का इंतज़ार...", flush=True)
            time.sleep(15)
            continue

        if curr_time >= datetime.time(15, 15):
            print(f"\n⏰ 3:15 PM: सत्र समाप्त! कुल ट्रेड: {trades_today} | फाइनल दिन P&L: ₹{round(total_day_pnl, 2)}", flush=True)
            break

        if total_day_pnl <= -MAX_DAILY_LOSS:
            print(f"\n🛑 [LOSS LOCK] दिन का अधिकतम लॉस (₹{MAX_DAILY_LOSS}) पूरा! एल्गो बंद।", flush=True)
            break

        if not in_position and trades_today >= MAX_TRADE_PER_DAY:
            print(f"\n🔒 आज के {MAX_TRADE_PER_DAY} ट्रेड पूरे हो चुके हैं।", flush=True)
            break

        signal, spot, adx = get_adaptive_signal()
        if spot == 0:
            time.sleep(5)
            continue

        # 1. नई एंट्री
        if not in_position:
            if last_exit_time and (now - last_exit_time).total_seconds() < COOLDOWN_MINUTES * 60:
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | कूलडाउन जारी... | कुल P&L: ₹{round(total_day_pnl, 2)}", flush=True)
                time.sleep(10)
                continue

            if signal in ["CALL (CE)", "PUT (PE)"]:
                opt_type = signal
                base_strike = round(spot / 50) * 50
                strike = (base_strike + 100) if "CALL" in opt_type else (base_strike - 100)
                spot_entry = spot
                opt_entry = 95.0
                trailing_sl_rs = -STOPLOSS_RS
                peak_pnl_rs = 0.0
                in_position = True
                trades_today += 1
                mode_label = "बड़ा ट्रेंड (Trailing)" if adx >= 35 else "छोटा ट्रेंड (Quick Book)"
                print(f"\n🚀 [{MODE} #{trades_today}] Nifty {strike} {opt_type} @ ₹{opt_entry} | ADX: {adx} -> {mode_label}\n", flush=True)
            else:
                msg = f"Sideways बाज़ार (ADX: {adx} < 25)" if signal == "SIDEWAYS" else f"इंतज़ार (ADX: {adx})"
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | {msg} | कुल P&L: ₹{round(total_day_pnl, 2)}", flush=True)

        # 2. स्मार्ट एग्जिट (ADX के हिसाब से छोटा या बड़ा प्रॉफिट)
        else:
            move = (spot - spot_entry) if "CALL" in opt_type else (spot_entry - spot)
            curr_prem = round(opt_entry + (move * 0.45), 2)
            running_pnl = round((curr_prem - opt_entry) * LOT_SIZE, 2)
            live_net = round(total_day_pnl + running_pnl, 2)

            if running_pnl > peak_pnl_rs:
                peak_pnl_rs = running_pnl
                # बड़े ट्रेंड (ADX >= 35) में ₹1,000 लॉक करके आगे ट्रेल करें
                if adx >= 35.0 and peak_pnl_rs >= SMALL_PROFIT_RS:
                    trailing_sl_rs = max(trailing_sl_rs, round(peak_pnl_rs - 800.0, 2), 900.0)

            trend_type = "तेज़ ट्रेंड (Hold)" if adx >= 35.0 else "सामान्य ट्रेंड"
            print(f"[{now.strftime('%H:%M:%S')}] {strike} {opt_type} | {trend_type} (ADX:{adx}) | चालू: ₹{running_pnl} | SL लॉक: ₹{trailing_sl_rs} | कुल: ₹{live_net}", flush=True)

            # शर्त 1: छोटा/सामान्य ट्रेंड (ADX < 35) है और ₹1,200 बन गए -> तुरंत बुक!
            quick_book = (adx < 35.0 and running_pnl >= SMALL_PROFIT_RS)
            # शर्त 2: बड़ा ट्रेंड (ADX >= 35) था और ट्रेलिंग SL या शुरुआती SL हिट हुआ
            sl_hit = (running_pnl <= trailing_sl_rs or live_net <= -MAX_DAILY_LOSS)

            if quick_book or sl_hit:
                reason = "💰 [छोटा ट्रेंड: ₹1,200 तुरंत बुक]" if quick_book else ("🏆 [बड़ा ट्रेंड: TRAILING PROFIT]" if running_pnl > 0 else "🛡️ [छोटा SL EXIT]")
                total_day_pnl += running_pnl
                last_exit_time = now
                print(f"\n{reason} {strike} {opt_type} @ ₹{curr_prem} | ट्रेड P&L: ₹{running_pnl} | कुल दिन P&L: ₹{round(total_day_pnl, 2)}\n", flush=True)
                in_position = False

        time.sleep(5)

    except Exception as e:
        print("⚠️ अस्थायी एरर:", e, flush=True)
        time.sleep(5)
