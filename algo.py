import yfinance as yf
import pandas as pd
import time
from datetime import datetime
import pytz

# ===== SETTING =====
SYMBOL = "^NSEI"        # NIFTY ke liye. BANKNIFTY ke liye "^NSEBANK"
INTERVAL = "5m"
CHECK_EVERY = 60        # har 60 second me check karega

IST = pytz.timezone("Asia/Kolkata")
last_signal = None

def get_data():
    data = yf.download(SYMBOL, period="5d", interval=INTERVAL, progress=False, auto_adjust=True)
    if data.empty:
        return None
    # Warning fix - yahi main cheez hai
    close = data["Close"].squeeze()
    close = pd.Series(close).dropna()
    return close

def check_signal():
    global last_signal
    close = get_data()
    if close is None or len(close) < 25:
        print("Data nahi mila, phir try karega...")
        return

    spot = float(close.iloc[-1])
    ema9 = float(close.ewm(span=9, adjust=False).mean().iloc[-1])
    ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])

    now = datetime.now(IST).strftime("%H:%M:%S")
    print(f"[{now}] Spot: {spot:.2f} | EMA9: {ema9:.2f} | EMA20: {ema20:.2f}", flush=True)

    if ema9 > ema20 and spot > ema20:
        signal = "BUY CE"
    elif ema9 < ema20 and spot < ema20:
        signal = "BUY PE"
    else:
        signal = "WAIT"

    if signal != last_signal:
        print(f">>> NAYA SIGNAL: {signal} @ {spot:.2f} <<<", flush=True)
        last_signal = signal

print("Bot start ho gaya hai...", flush=True)

while True:
    now = datetime.now(IST)
    # Market time 9:15 se 3:30, Mon-Fri
    if now.weekday() < 5 and ((now.hour == 9 and now.minute >= 15) or (10 <= now.hour < 15) or (now.hour == 15 and now.minute <= 30)):
        try:
            check_signal()
        except Exception as e:
            print("Error:", e, flush=True)
    else:
        print(f"[{now.strftime('%H:%M:%S')}] Market band hai, wait kar raha hai...", flush=True)
        # Market band hai toh bot band kar do taaki GitHub ka time waste na ho
        if now.hour >= 16 or now.weekday() >= 5:
            print("Market over, bot band.", flush=True)
            break

    time.sleep(CHECK_EVERY)
