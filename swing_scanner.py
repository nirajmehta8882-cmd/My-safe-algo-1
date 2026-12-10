import datetime
import pytz
import pandas as pd
import yfinance as yf

# ==============================================================================
# स्विंग ट्रेडिंग सेटिंग्स (Cash Equity Bluechip Stocks - बिना किसी लीवरेज के)
# ==============================================================================
STOPLOSS_PERCENT = 3.5         # छोटा स्टॉप-लॉस: खरीद भाव से 3.5% नीचे
TARGET_PERCENT = 10.0          # बड़ा टारगेट: 1 से 3 हफ्ते में 10% ऊपर

BLUECHIP_STOCKS = [
    "RELIANCE.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS", "TCS.NS",
    "SBIN.NS", "BHARTIARTL.NS", "ITC.NS", "LT.NS", "AXISBANK.NS",
    "KOTAKBANK.NS", "TATAMOTORS.NS", "SUNPHARMA.NS", "MARUTI.NS", "TITAN.NS",
    "BAJFINANCE.NS", "NTPC.NS", "POWERGRID.NS", "ONGC.NS", "HINDUNILVR.NS"
]
# ==============================================================================

ist = pytz.timezone("Asia/Kolkata")
now = datetime.datetime.now(ist)

print(f"📊 SWING TRADING SCANNER रिपोर्ट ({now.strftime('%d-%m-%Y %I:%M %p')})")
print("🔍 नियम: 50 EMA के ऊपर मजबूत ट्रेंड + 21 EMA सपोर्ट बाउंस / 15-दिन ब्रेकआउट\n")

found_stocks = []

for sym in BLUECHIP_STOCKS:
    try:
        df = yf.Ticker(sym).history(period="6mo", interval="1d")
        if len(df) < 60:
            continue

        df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()
        df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()

        today = df.iloc[-1]
        yesterday = df.iloc[-2]
        high_15d = df["High"].iloc[-16:-1].max()

        close_p = round(float(today["Close"]), 2)
        open_p = round(float(today["Open"]), 2)
        low_p = round(float(today["Low"]), 2)
        ema21 = round(float(today["EMA21"]), 2)
        ema50 = round(float(today["EMA50"]), 2)

        # शर्त 1: मजबूत अपट्रेंड (कीमत 21 EMA और 50 EMA दोनों के ऊपर हो और हरी कैंडल बने)
        is_uptrend = (close_p > ema21) and (ema21 > ema50) and (close_p > open_p)

        # शर्त 2: या तो 21 EMA के पास से बाउंस लिया हो या 15 दिन का हाई तोड़ा हो
        ema_bounce = (low_p <= ema21 * 1.015) and (close_p > ema21)
        breakout_15d = (close_p > high_15d) and (float(yesterday["Close"]) <= high_15d)

        if is_uptrend and (ema_bounce or breakout_15d):
            setup_type = "15-Day Breakout" if breakout_15d else "21 EMA Bounce"
            sl = round(close_p * (1 - STOPLOSS_PERCENT / 100), 2)
            tgt = round(close_p * (1 + TARGET_PERCENT / 100), 2)
            found_stocks.append((sym.replace(".NS", ""), setup_type, close_p, sl, tgt))

    except Exception:
        continue

if not found_stocks:
    print("⏳ आज किसी भी टॉप शेयर में पक्का स्विंग सेटअप नहीं बना है — धैर्य रखें (No Trade)।")
else:
    print(f"✅ आज स्विंग पेपर-ट्रेडिंग के लिए {len(found_stocks)} मजबूत शेयर मिले हैं:\n")
    for name, setup, entry, sl, tgt in found_stocks:
        print(f"🟢 {name} ({setup})")
        print(f"   खरीद भाव: ₹{entry} | छोटा SL (-3.5%): ₹{sl} | बड़ा Target (+10%): ₹{tgt}\n")

print("📌 नोट: पहले केवल पेपर-ट्रेडिंग (नोटबुक/वर्चुअल) में ही इसे परखें, असली पैसा न लगाएं।")
