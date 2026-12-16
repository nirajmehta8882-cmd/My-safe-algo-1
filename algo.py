import datetime
import time
import pytz
import pandas as pd
import yfinance as yf

# ============================================================
# MEHTA ALGO V2 - FINAL (2 TRADE WALA) - PAPER MODE ONLY
# ============================================================
MODE = "PAPER"
MAX_DAILY_LOSS = 1500.0
MAX_TRADE_PER_DAY = 2
PROFIT_TARGET = 1500.0

LOT_SIZE = 75
OPT_SL_POINTS = 20.0
OPT_TARGET_POINTS = 40.0
MIN_ADX = 20.0
MIN_ADX_2ND_TRADE = 28.0  # Dusra trade sirf strong signal pe
ENTRY_AFTER = datetime.time(9, 35)
EXIT_TIME = datetime.time(15, 10)

ist = pytz.timezone("Asia/Kolkata")
in_position = False
opt_type = ""
strike = 0
spot_entry = 0.0
opt_entry = 100.0
opt_sl = 0.0
opt_target = 0.0
total_day_pnl = 0.0
trades_today = 0

print(f"🎯 MEHTA ALGO V2 FINAL CHALU | Max 2 Trade | SL 20 | Target 40 | Mode: {MODE}", flush=True)

def get_data():
    try:
        df = yf.Ticker("^NSEI").history(period="2d", interval="5m")
        if len(df) < 30:
            return None
        return df
    except:
        return None

def get_signal(df):
    df = df.copy()
    df["EMA21"] = df["Close"].ewm(span=21, adjust=False).mean()

    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift()).abs()
    lc = (df["Low"] - df["Close"].shift()).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    atr = tr.rolling(10).mean()

    hl2 = (df["High"] + df["Low"]) / 2
    upper = hl2 + (3.0 * atr)
    lower = hl2 - (3.0 * atr)

    trend_up = [True]*len(df)
    for i in range(1, len(df)):
        if df["Close"].iloc[i] > upper.iloc[i-1]:
            trend_up[i] = True
        elif df["Close"].iloc[i] < lower.iloc[i-1]:
            trend_up[i] = False
        else:
            trend_up[i] = trend_up[i-1]
            if trend_up[i] and lower.iloc[i] < lower.iloc[i-1]:
                lower.iloc[i] = lower.iloc[i-1]
            if not trend_up[i] and upper.iloc[i] > upper.iloc[i-1]:
                upper.iloc[i] = upper.iloc[i-1]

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
    is_up = trend_up[-1]
    prev_up = trend_up[-2]

    if adx < MIN_ADX:
        return "SIDEWAYS", ltp, adx

    # Fresh Crossover hi entry dega
    if is_up and not prev_up and ltp > ema:
        return "CALL (CE)", ltp, adx
    if not is_up and prev_up and ltp < ema:
        return "PUT (PE)", ltp, adx

    return "WAIT", ltp, adx

while True:
    try:
        now = datetime.datetime.now(ist)
        curr_time = now.time()

        if curr_time < ENTRY_AFTER:
            print(f"[{now.strftime('%H:%M:%S')}] 9:35 ka wait...", flush=True)
            time.sleep(15)
            continue

        if curr_time >= EXIT_TIME:
            print(f"\n⏰ 3:10 PM Over! Total Trade: {trades_today} | Final P&L: ₹{round(total_day_pnl,2)}", flush=True)
            break

        if not in_position and total_day_pnl >= PROFIT_TARGET:
            print(f"\n🏆 Target Done ₹{round(total_day_pnl,2)}! Aaj band.", flush=True)
            break

        if total_day_pnl <= -MAX_DAILY_LOSS:
            print(f"\n🛑 Loss Lock ₹{MAX_DAILY_LOSS}! Aaj band.", flush=True)
            break

        if not in_position and trades_today >= MAX_TRADE_PER_DAY:
            print(f"\n🔒 Aaj ke 2 trade pure. Final P&L: ₹{round(total_day_pnl,2)}", flush=True)
            break

        df = get_data()
        if df is None:
            time.sleep(5)
            continue

        signal, spot, adx = get_signal(df)

        if not in_position:
            # 2nd Trade ka Rule - ADX 28+ hona chahiye
            if trades_today == 1:
                if adx < MIN_ADX_2ND_TRADE:
                    print(f"[{now.strftime('%H:%M:%S')}] 2nd Trade ke liye Strong Signal ka wait... ADX: {adx} (Chahiye 28+) | Spot: {spot}", flush=True)
                    time.sleep(10)
                    continue

            if signal in ["CALL (CE)", "PUT (PE)"]:
                opt_type = signal
                strike = round(spot / 50) * 50  # ATM
                spot_entry = spot
                opt_entry = 100.0
                opt_sl = opt_entry - OPT_SL_POINTS
                opt_target = opt_entry + OPT_TARGET_POINTS
                in_position = True
                trades_today += 1
                label = "1st Trade" if trades_today == 1 else "2nd Trade (Strong Signal)"
                print(f"\n🚀 [{label} #{trades_today}/2] Nifty {strike} {opt_type} @ ₹{opt_entry} | SL: ₹{opt_sl} | Target: ₹{opt_target} | ADX: {adx} | Spot Entry: {spot_entry}\n", flush=True)
            else:
                print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | {signal} |
    print(f"[{now.strftime('%H:%M:%S')}] Nifty: {spot} | {signal} | ADX: {adx} | P&L: Rs {round(total_day_pnl,2)}")
