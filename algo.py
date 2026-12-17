import yfinance as yf
import time
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SYMBOL = "^NSEI"

TARGET = 60
STOPLOSS = 15
MAX_TRADES = 3
DAILY_LOSS_LIMIT = -30

position = None
entry_price = 0
sl_price = 0
total_points = 0
trade_no = 0
last_signal = None

print("Paper Trading Bot V3 start ho gaya hai...", flush=True)
print("Target 60 point, Stoploss 15 point, Trailing SL ON", flush=True)

while True:
    now = datetime.now(IST)

    if now.weekday() >= 5:
        print("Weekend hai, market band hai.", flush=True)
        break

    if now.time() < dtime(9, 15):
        print(f"[{now.strftime('%H:%M:%S')}] Market khulne ka wait kar raha hai...", flush=True)
        time.sleep(60)
        continue

    if now.time() >= dtime(15, 30):
        print(f"Market over, bot band. Aaj ka total: {total_points:.2f} point, Total trade: {trade_no}", flush=True)
        break

    try:
        data = yf.download(SYMBOL, period="5d", interval="5m", progress=False, auto_adjust=True)
        if data.empty:
            print("Data nahi mila, phir try karega", flush=True)
            time.sleep(60)
            continue

        close = data["Close"].squeeze()
        spot = float(close.iloc[-1])
        ema9 = float(close.ewm(span=9, adjust=False).mean().iloc[-1])
        ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
        ema_gap = abs(ema9 - ema20)

        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = -delta.where(delta < 0, 0).rolling(14).mean()
        rsi = float((100 - (100 / (1 + gain / loss))).iloc[-1])

        if spot > ema9 > ema20 and ema_gap > 5 and 55 < rsi < 72:
            signal = "BUY CE"
        elif spot < ema9 < ema20 and ema_gap > 5 and 28 < rsi < 45:
            signal = "BUY PE"
        else:
            signal = "WAIT"

        print(f"[{now.strftime('%H:%M:%S')}] Spot: {spot:.2f} | EMA9: {ema9:.2f} | EMA20: {ema20:.2f} | RSI: {rsi:.1f} | Signal: {signal}", flush=True)

        if position:
            points = (spot - entry_price) if position == "BUY CE" else (entry_price - spot)

            # Trailing Stoploss
            old_sl = sl_price
            if position == "BUY CE":
                if points >= 45:
                    sl_price = max(sl_price, entry_price + 30)
                elif points >= 30:
                    sl_price = max(sl_price, entry_price + 15)
                elif points >= 15:
                    sl_price = max(sl_price, entry_price)
                exit_now = spot >= entry_price + TARGET or spot <= sl_price
            else:
                if points >= 45:
                    sl_price = min(sl_price, entry_price - 30)
                elif points >= 30:
                    sl_price = min(sl_price, entry_price - 15)
                elif points >= 15:
                    sl_price = min(sl_price, entry_price)
                exit_now = spot <= entry_price - TARGET or spot >= sl_price

            if sl_price != old_sl:
                print(f"   Trailing SL badha: {old_sl:.2f} se {sl_price:.2f} ho gaya", flush=True)

            print(f"   Chal raha trade: {position} @ {entry_price:.2f} | SL: {sl_price:.2f} | Abhi: {points:.2f} point", flush=True)

            if exit_now or now.time() >= dtime(15, 25):
                total_points += round(points, 2)
                trade_no += 1
                result = "PROFIT" if points > 0 else "LOSS"
                print(f">>> TRADE {trade_no} BAND: {position} Entry {entry_price:.2f} Exit {spot:.2f} | {result} {points:.2f} point | Total: {total_points:.2f} point <<<", flush=True)
                position = None
                entry_price = 0

        can_trade = dtime(9, 30) <= now.time() <= dtime(14, 30)
        if not position and can_trade and signal in ["BUY CE", "BUY PE"] and signal != last_signal:
            if trade_no >= MAX_TRADES:
                print("Aaj ke 3 trade ho gaye, ab naya trade nahi lega", flush=True)
            elif total_points <= DAILY_LOSS_LIMIT:
                print("Aaj ka loss limit ho gaya, bot trade band kar raha hai", flush=True)
            else:
                position = signal
                entry_price = spot
                sl_price = entry_price - STOPLOSS if position == "BUY CE" else entry_price + STOPLOSS
                print(f">>> PAPER ENTRY: {position} @ {entry_price:.2f} | Target: {TARGET} point | Stoploss: {sl_price:.2f} <<<", flush=True)

        last_signal = signal

    except Exception as e:
        print(f"Error aaya: {e}, phir try karega", flush=True)

    time.sleep(60)
