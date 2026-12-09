"""Build pro/macro/data/latest.json for dashboard.afqresearch.com.

Usage: python3 scripts/build_latest.py <input_dir>
<input_dir> holds JSON copies of the private dashboard datasets
  history.json  fed_market.json  fed_view.json  cycle_view.json  macro.json
plus text.json, the public wording written for this run:
  {"panel": {"equity": {"text": "...", "turn": "..."}, "bond": {...}, "commodity": {...}, "fx": {...}},
   "cycle_feature": "...", "cycle_turn": "...", "fed_read": "...",
   "next": [["12/4", "11 月非农就业"], ...], "quad_note": "..."}
Any text field left out keeps its value from the current latest.json.
Only derived numbers are published (scores, probabilities, directions), never raw quotes."""
import datetime as dt, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pro/macro/data/latest.json")
IN = sys.argv[1]
ld = lambda n: json.load(open(os.path.join(IN, n), encoding="utf-8"))
rows = lambda n: ld(n)["rows"]
old = json.load(open(OUT, encoding="utf-8"))
T = ld("text.json") if os.path.exists(os.path.join(IN, "text.json")) else {}
oldp = {p["key"]: p for p in old["panel"]}

# ---- panel ----
H = rows("history.json")
dates = sorted({r["date"] for r in H})
asof = dates[-1]
NAMES = {"equity": "股票", "bond": "债券", "commodity": "大宗商品", "fx": "美元"}
NOTES = {"equity": "股票这一类衡量风险水平，不判断涨跌方向。", "bond": "方向针对美债价格（久期）。",
         "commodity": "方向针对商品价格。", "fx": "方向针对美元。"}
def stance(k, s):
    if s >= 30: return ("风险偏低" if k == "equity" else "偏多"), 1
    if s <= -30: return ("风险偏高" if k == "equity" else "偏空"), -1
    return "中性", 0
panel = []
for k in NAMES:
    hist = [[d[5:], r["score"]] for d in dates[-6:] for r in H if r["date"] == d and r["asset"] == k]
    s = round(hist[-1][1])
    st, tone = stance(k, s)
    t = T.get("panel", {}).get(k, {})
    # 周度得分：每周最后一个交易日的收盘得分（与 X 上的四类资产周图同口径），最近 12 周
    wk = {}
    for d in dates:
        y, wn, _ = dt.date.fromisoformat(d).isocalendar(); wk[(y, wn)] = d
    wd = sorted(wk.values())
    if wd and dt.date.fromisoformat(wd[-1]).weekday() < 4: wd = wd[:-1]  # 本周还没到周五：不算一周
    weekly = [[d, round(r["score"])] for d in wd[-12:] for r in H if r["date"] == d and r["asset"] == k]
    panel.append(dict(key=k, name=NAMES[k], score=s, stance=st, tone=tone, hist=hist, weekly=weekly,
                      text=t.get("text") or oldp[k]["text"], turn=t.get("turn") or oldp[k]["turn"], note=NOTES[k]))

# ---- cycle ----
cv = rows("cycle_view.json")[-1]
cycle = dict(reading=cv["reading"], label=cv["label"], posture=cv["posture"], asof=cv["asof"],
             feature=T.get("cycle_feature") or old["cycle"]["feature"], turn=T.get("cycle_turn") or old["cycle"]["turn"])

# ---- fed ----
fv = rows("fed_view.json")[-1]
fm = ld("fed_market.json")
fed = dict(range=fv["range"], stance=fv["stance"], next=fv["next_meeting"], asof=fm.get("meta", {}).get("asof", fv["asof"]),
           path=[[r["meeting"], int(r["prob"]), round(r["cum_bp"], 1)] for r in fm["rows"][:7]],
           read=T.get("fed_read") or old["fed"].get("read", ""))

# ---- quad (growth / inflation direction: 3-month avg vs 12-month avg) ----
M = rows("macro.json")
def at(i, c):
    v = M[i][c]
    if v is not None: return v
    a = M[i - 1][c] if i > 0 else None
    b = M[i + 1][c] if i + 1 < len(M) else None
    return (a + b) / 2 if a is not None and b is not None else None  # one-month gap (e.g. Oct-2025 shutdown) interpolated
for i, r in enumerate(M):
    for c, k in (("indpro", "indpro_yoy"), ("payems", "payems_yoy"), ("cpi", "cpi_yoy"), ("core_cpi", "core_yoy")):
        b = at(i - 12, c) if i >= 12 else None
        r[k] = round((r[c] / b - 1) * 100, 2) if r[c] is not None and b else None
DEFS = [("indpro_yoy", "工业产出同比", "g", 1), ("payems_yoy", "非农就业同比", "g", 1), ("unrate", "失业率", "g", -1),
        ("cpi_yoy", "CPI 同比", "i", 1), ("core_yoy", "核心 CPI 同比", "i", 1), ("bei10", "10 年期盈亏平衡", "i", 1)]
sig, g_up, i_up = [], 0, 0
for c, n, side, sgn in DEFS:
    v = [r[c] for r in M if r[c] is not None]
    a3, a12 = round(sum(v[-3:]) / 3, 2), round(sum(v[-12:]) / 12, 2)
    raw = (a3 > a12) - (a3 < a12)
    up = raw * sgn
    word = "持平" if raw == 0 else ("上行" if raw > 0 else "下行")
    if c == "unrate" and raw != 0: word += "（利好增长）" if up > 0 else "（利空增长）"
    sig.append([n, word])
    if up > 0:
        if side == "g": g_up += 1
        else: i_up += 1
qmonth = [r["month"][:7] for r in M if r["core_cpi"] is not None][-1]
code = ("1" if g_up >= 2 else "0") + ("1" if i_up >= 2 else "0")
QN = {"10": "增长上行、通胀下行", "11": "增长上行、通胀上行", "00": "增长下行、通胀下行", "01": "增长下行、通胀上行"}
quad = dict(month=qmonth, code=code, quadrant=QN[code], g_up=g_up, i_up=i_up, cells=old["quad"]["cells"], sig=sig,
            note=T.get("quad_note") or old["quad"]["note"])

out = dict(asof=asof, built=dt.date.today().isoformat(), panel=panel, cycle=cycle, fed=fed,
           next=T.get("next") or old["next"], quad=quad)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(dict(asof=asof, scores={p["key"]: p["score"] for p in panel}, cycle=cycle["reading"],
                      fed=[p[:2] for p in fed["path"][:3]], quad=[qmonth, code, g_up, i_up]), ensure_ascii=False))

# 生成线上的精简版（site/macro/），见 scripts/build_tiers.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tiers
build_tiers.main()
