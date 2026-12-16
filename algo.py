import yfinance as yf
import time
from datetime import datetime

MODE = "PAPER"
MAX_TRADE = 2
SL_POINTS = 20
TARGET_POINTS = 40
DAY_PROFIT_LIMIT = 1500
DAY_LOSS_LIMIT = -1500

total_day_pnl = 0
trade_count = 0
position = None

print("MEHTA ALGO V3 HEDGING START")
print("Mode:", MODE)

def get_nifty():
    data = yf.download("^NSEI", period="1d", interval="5m", progress=False)
    if data.empty:
        return None, None
    close = data["Close"]
    spot = float(close.iloc[-1])
    ema20 = float(close.ewm(span=20).mean().iloc[-1])
    return spot, ema20

while True:
    now = datetime.now()
    current_time = now.strftime("%H:%M")

    if current_time >= "15:10":
        print("Market band, Algo band")
        break

    if total_day_pnl >= DAY_PROFIT_LIMIT:
        print("Day profit pura, Algo band")
        break

    if total_day_pnl <= DAY_LOSS_LIMIT:
        print("Day loss limit, Algo band")
        break

    spot, ema20 = get_nifty()
    if spot is None:
        print("Data nahi aaya, wait karo")
        time.sleep(60)
        continue

    signal = "WAIT"
    if spot > ema20:
        signal = "CALL"
    elif spot < ema20:
        signal = "PUT"

    atm = int(round(spot / 50) * 50)

    if position is None and trade_count < MAX_TRADE:
        if current_time >= "09:35" and current_time <= "14:30":
            if signal == "CALL":
                buy_strike = atm
                sell_strike = atm + 100
                position = {
                    "type": "CALL",
                    "buy": buy_strike,
                    "sell": sell_strike,
                    "entry_spot": spot
                }
                trade_count = trade_count + 1
                print("CALL HEDGE TRADE LIYA")
                print("Buy CE:", buy_strike)
                print("Sell CE Hedge:", sell_strike)

            elif signal == "PUT":
                buy_strike = atm
                sell_strike = atm - 100
                position = {
                    "type": "PUT",
                    "buy": buy_strike,
                    "sell": sell_strike,
                    "entry_spot": spot
                }
                trade_count = trade_count + 1
                print("PUT HEDGE TRADE LIYA")
                print("Buy PE:", buy_strike)
                print("Sell PE Hedge:", sell_strike)

    if position is not None:
        move = spot - position["entry_spot"]
        pnl_points = 0
        if position["type"] == "CALL":
            pnl_points = move
        else:
            pnl_points = -move

        # Hedging me profit/loss aadha hota hai
        pnl_rs = pnl_points * 25 * 0.5

        if pnl_points >= TARGET_POINTS:
            total_day_pnl = total_day_pnl + pnl_rs
            print("TARGET HIT, Profit Rs:", round(pnl_rs, 2))
            position = None
        elif pnl_points <= -SL_POINTS:
            total_day_pnl = total_day_pnl + pnl_rs
            print("SL HIT, Loss Rs:", round(pnl_rs, 2))
            position = None
        elif current_time >= "14:30":
            total_day_pnl = total_day_pnl + pnl_rs
            print("TIME EXIT, P&L Rs:", round(pnl_rs, 2))
            position = None

    print(now.strftime("%H:%M:%S"), "Nifty:", round(spot, 2))
    print("Signal:", signal, "Trade:", trade_count)
    print("Day P&L Rs:", round(total_day_pnl, 2))
    print("--------------------------")

    time.sleep(60)

print("ALGO KHATAM, Final P&L Rs:", round(total_day_pnl, 2))
