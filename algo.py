import os, time, csv
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo
import yfinance as yf
import requests

IST = ZoneInfo("Asia/Kolkata")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TARGET, SL = 30, 20
MAX_TRADES = 3
LOT_QTY = 75
LOG_FILE = "paper_trades.csv"

def send(msg):
    print(msg)
    if BOT_TOKEN and CHAT_ID:
        try:
            requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                          data={"chat_id": CHAT_ID, "text": msg}, timeout=10)
        except Exception as e:
            print(e)

def get_data():
    df = yf.download("^NSEI", period="5d", interval="5m", progress=False, auto_adjust=True)
    if df.empty:
        return None
    if hasattr(df.columns, "levels"):
        df.columns = df.columns.get_level_values(0)
    df["EMA20"] = df["Close"].ewm(span=20).mean()
    df["EMA50"] = df["Close"].ewm(span=50).mean()
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = -delta.clip(upper=0).rolling(14).mean()
    df["RSI"] = 100 - (100 / (1 + gain / loss))
    df["ATR"] = (df["High"] - df["Low"]).rolling(14).mean()
    df["ATR_AVG"] = df["ATR"].rolling(50).mean()
    return df.dropna()

send("Paper Algo CALL/PUT + PNL start | Movement hoga tabhi trade")
trades = 0
position = None
day_done = False
total_pnl = 0

while True:
    now = datetime.now(IST).time()
    if now >= dtime(15, 0) or day_done:
        send(f"Algo band | Total Trade: {trades} | Aaj ka Total PNL: Rs {total_pnl:.0f}")
        break
    if now < dtime(9, 15):
        time.sleep(30)
        continue

    df = get_data()
    if df is None or len(df) < 80:
        time.sleep(60)
        continue

    last = df.iloc[-2]
    price = float(df["Close"].iloc[-1])
    movement = last["ATR"] > last["ATR_AVG"] and abs(last["EMA20"] - last["EMA50"]) > 10
    candle = abs(last["Close"] - last["Open"]) > 8

    if position is None and trades < MAX_TRADES and movement and candle:
        call = last["EMA20"] > last["EMA50"] and 55 < last["RSI"] < 72 and last["Close"] > last["EMA20"]
        put = last["EMA20"] < last["EMA50"] and 28 < last["RSI"] < 45 and last["Close"] < last["EMA20"]
        if call or put:
            side = "CALL" if call else "PUT"
            position = {"side": side, "entry": price, "time": str(datetime.now(IST))}
            trades += 1
            send(f"Trade {trades} PAPER {side} BUY @ {price:.2f} | Target {TARGET} SL {SL}")

    elif position:
        points = price - position["entry"] if position["side"] == "CALL" else position["entry"] - price
        if points >= TARGET or points <= -SL:
            pnl = points * LOT_QTY
            total_pnl += pnl
            send(f"Trade {trades} {position['side']} EXIT @ {price:.2f}\nPoints: {points:.2f} | PNL: Rs {pnl:.0f}\nAaj ka Total PNL: Rs {total_pnl:.0f}")
            with open(LOG_FILE, "a", newline="") as f:
                csv.writer(f).writerow([position["time"], position["side"], position["entry"], price, round(points, 2), round(pnl, 0), round(total_pnl, 0)])
            position = None
            if total_pnl > 0:
                send("Profit ho gaya, aaj aur trade nahi")
                day_done = True
            elif trades >= MAX_TRADES:
                send("3 trade ho gaye, aaj band")
                day_done = True
            else:
                send("Loss hua, movement milega to next trade karega")

    time.sleep(20)
