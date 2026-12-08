"""Build pro/labor/data/latest.json for dashboard.afqresearch.com/labor/.

Usage: python3 scripts/build_labor.py <input_dir>
<input_dir> holds
  lab_m.json lab_w.json lab_q.json lab_alt.json  (same layout as the private 劳动力市场 datasets: {"rows": [...]})
  wm.csv   FRED ICSA, CCSA, IHLIDXUS monthly averages, rows "YYYY-MM-01,icsa,ccsa,indeed" (no header), for history
  text.json (optional) {"read": "...", "headline": "..."}  public wording for this run; missing keys keep the old value
AFQ 劳动力冷热指数: 12 components, each mapped piecewise-linearly from (cold, neutral, hot) anchors
to -100 / 0 / +100 and clamped; 4 pillars = mean of their components; index = mean of pillars.
Only derived readings are published."""
import csv, datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pro/labor/data/latest.json")
IN = sys.argv[1]
ld = lambda n: json.load(open(os.path.join(IN, n), encoding="utf-8"))
old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
T = ld("text.json") if os.path.exists(os.path.join(IN, "text.json")) else {}

# key, label, unit, (cold, neutral, hot), decimals
PILLARS = [
    ("jobs", "就业增长", [("nfp_3m", "非农三个月均值", "千人", (-25, 75, 250), 0),
                          ("sahm", "Sahm 实时值", "", (0.5, 0.2, -0.2), 2),
                          ("epop", "25–54 岁就业率", "%", (79.5, 80.3, 81.0), 1)]),
    ("front", "申领与招聘", [("icsa_4w", "首次申领 4 周均值", "千人", (300, 230, 190), 0),
                            ("ccsa", "持续申领", "万人", (230, 185, 150), 0),
                            ("indeed_yoy", "Indeed 招聘岗位同比", "%", (-15, 0, 15), 1)]),
    ("flow", "供需与流动", [("vu", "空缺 / 失业", "倍", (0.7, 1.0, 1.6), 2),
                           ("quits", "主动离职率", "%", (1.7, 2.2, 2.8), 1),
                           ("hires", "招聘率", "%", (3.0, 3.6, 4.3), 1)]),
    ("wage", "工资", [("atl_wage", "亚特兰大联储工资追踪", "%", (3.0, 3.8, 5.5), 1),
                      ("ahe_yoy", "平均时薪同比", "%", (2.5, 3.5, 5.0), 1),
                      ("eci_yoy", "雇佣成本指数同比", "%", (2.5, 3.3, 4.5), 1)]),
]
def score(v, a):
    if v is None: return None
    c, n, h = a
    s = (v - n) / (h - n) * 100 if (v - n) * (h - n) >= 0 else -(v - n) / (c - n) * 100
    return max(-100, min(100, round(s)))
BANDS = [(50, "过热", 2), (20, "偏热", 1), (-20, "温和", 0), (-50, "偏冷", -1), (-101, "过冷", -2)]
band = lambda x: next((n, t) for lo, n, t in BANDS if x >= lo)
def combine(vals):
    ps = {}
    for pk, _, items in PILLARS:
        s = [score(vals.get(k), a) for k, _, _, a, _ in items]
        s = [x for x in s if x is not None]
        ps[pk] = round(sum(s) / len(s)) if s else None
    have = [v for v in ps.values() if v is not None]
    return (round(sum(have) / len(have)) if len(have) >= 3 else None), ps

M = ld("lab_m.json")["rows"]; W = ld("lab_w.json")["rows"]; Q = ld("lab_q.json")["rows"]
eci = {}
for r in Q:
    y, q = int(r["quarter"][:4]), int(r["quarter"][-1])
    eci[f"{y}-{q*3:02d}"] = r["eci_yoy"]
wm = {r[0][:7]: r for r in csv.reader(open(os.path.join(IN, "wm.csv"))) if r and r[0][:1].isdigit()}
f = lambda x: float(x) if x not in ("", ".", None) else None

# ---- monthly history (carry forward the latest value of slow series) ----
hist, carry = [], {}
for i, r in enumerate(M):
    mo = r["month"]
    w = wm.get(mo); wy = wm.get(f"{int(mo[:4])-1}{mo[4:]}")
    v = {k: r.get(k) for k in ("nfp_3m", "sahm", "epop", "vu", "quits", "hires", "atl_wage", "ahe_yoy")}
    if mo in eci: carry["eci_yoy"] = eci[mo]
    if w:
        v["icsa_4w"] = f(w[1]) / 1000 if f(w[1]) else None
        v["ccsa"] = f(w[2]) / 1e4 if f(w[2]) else None
        v["indeed_yoy"] = round((f(w[3]) / f(wy[3]) - 1) * 100, 2) if wy and f(w[3]) and f(wy[3]) else None
    for k, x in list(v.items()):
        if x is None and k in carry: v[k] = carry[k]
        elif x is not None: carry[k] = x
    v["eci_yoy"] = carry.get("eci_yoy")
    if r.get("nfp_3m") is None or r.get("unrate") is None: continue
    idx, ps = combine(v)
    if idx is not None and mo >= "2021-01": hist.append([mo, idx])

# ---- current reading: latest available value of each series ----
def last(rows, k, per):
    for r in reversed(rows):
        if r.get(k) is not None: return r[k], r[per]
    return None, None
cur, per = {}, {}
for k in ("nfp_3m", "sahm", "epop", "vu", "quits", "hires", "atl_wage", "ahe_yoy", "unrate"):
    cur[k], per[k] = last(M, k, "month")
cur["icsa_4w"], per["icsa_4w"] = last(W, "icsa_4w", "week"); cur["icsa_4w"] /= 1000
cur["ccsa"], per["ccsa"] = last(W, "ccsa", "week"); cur["ccsa"] /= 1e4
cur["indeed_yoy"], per["indeed_yoy"] = last(W, "indeed_yoy", "week")
cur["eci_yoy"], per["eci_yoy"] = Q[-1]["eci_yoy"], Q[-1]["quarter"]
idx, ps = combine(cur)
name, tone = band(idx)
asof_week = per["icsa_4w"]
asof_month = per["nfp_3m"]

oi = old.get("index", {})
if old.get("asof_week") and old["asof_week"] != asof_week:
    prev = dict(value=oi.get("value"), date=old["asof_week"])
else:
    prev = oi.get("prev")
h3 = next((v for m, v in hist if m == f"{(dt.date(int(asof_month[:4]), int(asof_month[5:]), 1) - dt.timedelta(days=80)).strftime('%Y-%m')}"), None)

pillars = []
for pk, pn, items in PILLARS:
    its = []
    for k, lab, unit, a, d in items:
        v = cur.get(k)
        its.append(dict(key=k, label=lab, unit=unit, value=None if v is None else round(v, d), score=score(v, a), period=per.get(k)))
    pillars.append(dict(key=pk, name=pn, score=ps[pk], items=its))

# ---- key tiles & alt ----
def mchg(k, d=1):
    v = [r[k] for r in M if r.get(k) is not None]
    return round(v[-1] - v[-2], d) if len(v) >= 2 else None
lastnfp, nfpm = last(M, "nfp_chg", "month")
tiles = [
    dict(k="nfp", label="新增非农", value=lastnfp, unit="千人", sub=f"三个月均值 {round(cur['nfp_3m'])}", period=nfpm),
    dict(k="ur", label="失业率", value=cur["unrate"], unit="%", sub=f"较上月 {mchg('unrate'):+.1f}", period=per["unrate"]),
    dict(k="sahm", label="Sahm 实时值", value=cur["sahm"], unit="", sub="0.50 为衰退信号", period=per["sahm"]),
    dict(k="icsa", label="首次申领 4 周均值", value=round(cur["icsa_4w"]), unit="千人", sub=f"较 52 周低点 +{last(W,'icsa_vs_low','week')[0]:.1f}%", period=asof_week),
    dict(k="ccsa", label="持续申领", value=round(cur["ccsa"]), unit="万人", sub=f"较 52 周低点 +{last(W,'ccsa_vs_low','week')[0]:.1f}%", period=per["ccsa"]),
    dict(k="vu", label="空缺 / 失业", value=cur["vu"], unit="倍", sub="1.0 为供需大致相当", period=per["vu"]),
]
ALT = ("cb_diff", "nfib_unfilled", "nfib_plans", "challenger", "rpls", "chi_ur")
A = {r["key"]: r for r in ld("lab_alt.json")["rows"]}
alt = [dict(label=A[k]["label"], value=A[k]["value"], prev=A[k]["prev"], unit=A[k]["unit"], period=A[k]["period"], tone=A[k]["tone"])
       for k in ALT if k in A]
cons = A.get("nfp_cons")
nextnfp = dict(label=cons["label"], value=cons["value"], unit=cons["unit"], note=T.get("cons_note") or old.get("next_nfp", {}).get("note", "")) if cons else None

TURN = {"jobs": ("非农三个月均值跌破 2.5 万，或 Sahm 升到 0.3 以上", "非农三个月均值站上 25 万，失业率回到 12 个月低点"),
        "front": ("首次申领 4 周均值升过 26 万，持续申领突破 200 万", "首次申领回到 19 万以下，招聘岗位同比转为两位数增长"),
        "flow": ("空缺/失业跌破 0.8，离职率回到 1.8% 以下", "空缺/失业回到 1.3 以上，离职率回到 2.6%"),
        "wage": ("工资追踪跌破 3.3%，时薪同比低于 3%", "工资追踪回到 4.5% 以上，雇佣成本指数同比升过 4%")}
out = dict(
    built=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    updated=dt.datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d"), asof_week=asof_week, asof_month=asof_month,
    asof_jolts=per.get("vu"),
    index=dict(value=idx, band=name, tone=tone, prev=prev, chg_3m=None if h3 is None else idx - h3),
    headline=T.get("headline") or old.get("headline", ""), read=T.get("read") or old.get("read", ""),
    pillars=pillars, hist=hist, nfp=[[r['month'], r['nfp_chg'], r['nfp_3m']] for r in M if r.get('nfp_chg') is not None][-13:],
    ur=[[r['month'], r['unrate'], r['sahm']] for r in M if r.get('unrate') is not None][-25:], tiles=tiles, alt=alt, next_nfp=nextnfp,
    next=T.get("next") or old.get("next", []),
    turns=[dict(key=k, name=n, cold=TURN[k][0], hot=TURN[k][1]) for k, n, _ in PILLARS],
)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"asof {asof_week}/{asof_month} index {idx:+d} {name} pillars", {p['key']: p['score'] for p in pillars},
      "prev", prev, "3m", out["index"]["chg_3m"], "hist", hist[0], hist[-1], len(hist))

# 生成线上的精简版（site/labor/），见 scripts/build_tiers.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tiers
build_tiers.main()
