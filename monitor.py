import os, json, requests
from datetime import datetime, timezone, timedelta

# ===== 只改这里：代码、名称、止损价 =====
WATCH = {
    "600536": {"name": "中国软件", "stop": 29.25},
    # "510880": {"name": "上证红利ETF", "stop": 2.80},
    # "601360": {"name": "三六零", "stop": 9.52},
   # "002268": {"name": "电科网安", "stop": 9.52},
}
# =====================================

STATE_FILE = ".alert_state.json"
SERVERCHAN_KEY = os.environ.get("SERVERCHAN_SENDKEY", "")

def now_bj():
    return datetime.now(timezone(timedelta(hours=8)))

def in_trading_time(dt):
    if dt.weekday() >= 5:
        return False
    t = dt.time()
    return (
        datetime.strptime("09:30", "%H:%M").time() <= t <= datetime.strptime("11:30", "%H:%M").time()
    ) or (
        datetime.strptime("13:00", "%H:%M").time() <= t <= datetime.strptime("15:00", "%H:%M").time()
    )

def get_price(code):
    prefix = "sh" if code.startswith(("6", "5")) else "sz"
    url = f"https://qt.gtimg.cn/q={prefix}{code}"
    r = requests.get(url, timeout=10)
    r.encoding = "gbk"
    parts = r.text.split("~")
    if len(parts) < 4:
        raise ValueError(f"行情返回异常: {r.text[:100]}")
    return float(parts[3])

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)

def push(title, desp):
    if not SERVERCHAN_KEY:
        print("缺少 SERVERCHAN_SENDKEY，跳过推送")
        return
    resp = requests.post(
        f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send",
        data={"title": title, "desp": desp},
        timeout=10,
    )
    print("推送状态:", resp.status_code, resp.text[:200])

def main():
    dt = now_bj()
    force = os.environ.get("FORCE_TEST") == "1"
    if not force and not in_trading_time(dt):
        print("非交易时段，跳过:", dt)
        return

    state = load_state()
    today = dt.strftime("%Y-%m-%d")

    for code, cfg in WATCH.items():
        try:
            price = get_price(code)
        except Exception as e:
            print("行情失败", code, e)
            continue

        print(code, cfg["name"], "当前价", price, "止损线", cfg["stop"])

        if price <= cfg["stop"] and state.get(code) != today:
            push(
                f"⚠️ {cfg['name']} 触及止损",
                f"代码 {code} 当前价 {price}，止损线 {cfg['stop']}。请打开券商App确认条件单是否已触发成交。",
            )
            state[code] = today

    save_state(state)

if __name__ == "__main__":
    main()
