"""Build pro/stress/data/latest.json (跨资产压力热力图) for dashboard.afqresearch.com/stress/.

Usage: python3 scripts/build_stress.py <input_dir>
<input_dir> holds one raw file per series, named <key>.json, each either
  - an FMP light EOD answer: [{"date": "YYYY-MM-DD", "price": x, ...}, ...]  (newest first), or
  - an IBKR get_price_history answer: {"time": [...], "close": [...], ...}, or
  - a saved tool-result wrapper [{"type": "text", "text": "<one of the above>"}]
  - or <key>.csv with rows "YYYY-MM-DD,close" (no header)
  - or <key>_close.txt: line 1 "first_date,last_date", line 2 comma-separated closes (dates taken from vix3m)
keys: spx vix vix3m tnx cor1m hyg ief bkln xlp xly xli iyt cwb uso gld xlk xlf xle xlv xlu xlb xlre xlc vvix
plus optional text.json {"read": "..."} (public wording; missing keys keep the old value).
The scoring is a line-by-line port of rbStress() in the private 宏观风险与周期看板 (heat.js):
each indicator becomes a stress series, the latest value is ranked within the ~2-year window,
score = ceil(percentile*10) in 1..10; the daily average uses the same window ranking.
Only scores, levels and derived readings are published, never price series."""
import bisect, csv, datetime as dt, json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pro/stress/data/latest.json")  # 完整版；全景版 site/stress/ 由 build_tiers 生成
IN = sys.argv[1]
KEYS = "spx vix vix3m tnx cor1m hyg ief bkln xlp xly xli iyt cwb uso gld xlk xlf xle xlv xlu xlb xlre xlc vvix".split()
CUT = (dt.date.today() - dt.timedelta(days=730)).isoformat()
old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
T = json.load(open(os.path.join(IN, "text.json"), encoding="utf-8")) if os.path.exists(os.path.join(IN, "text.json")) else {}


def load(k):
    p = os.path.join(IN, k + ".csv")
    q = os.path.join(IN, k + "_close.txt")
    if not os.path.exists(p) and not os.path.exists(os.path.join(IN, k + ".json")) and os.path.exists(q):
        # small IBKR answers come back inline: line 1 "first_date,last_date", line 2 the close array;
        # dates are taken from the vix3m trading days in that range (same Cboe calendar), counts must match
        l1, l2 = open(q).read().strip().split("\n")[:2]
        f, l = [x.strip()[:10] for x in l1.split(",")]
        closes = [float(x) for x in l2.split(",") if x.strip()]
        days = [x["d"] for x in S0["vix3m"] if f <= x["d"] <= l] if "vix3m" in S0 else []
        if len(days) != len(closes):
            sys.exit(f"STOP: {k}_close.txt has {len(closes)} closes but vix3m has {len(days)} days in {f}..{l}")
        return [{"d": d, "v": v} for d, v in zip(days, closes)]
    if os.path.exists(p):
        rows = [(r[0][:10], float(r[1])) for r in csv.reader(open(p)) if r and r[0][:1].isdigit() and r[1]]
    else:
        a = json.load(open(os.path.join(IN, k + ".json")))
        if isinstance(a, list) and a and isinstance(a[0], dict) and "text" in a[0] and "date" not in a[0]:
            a = json.loads(a[0]["text"])
        if isinstance(a, dict) and "result" in a:
            a = a["result"]
        if isinstance(a, list):  # FMP: weekdays only
            rows = [(str(r["date"])[:10], float(r["price"] if r.get("price") is not None else r["close"])) for r in a]
            rows = [r for r in rows if dt.date.fromisoformat(r[0]).weekday() < 5]
        else:  # IBKR
            rows = []
            for t, c in zip(a["time"], a["close"]):
                d = dt.datetime.fromisoformat(str(t).replace("Z", "+00:00"))
                if d.hour >= 21:
                    d += dt.timedelta(days=1)
                if c is not None and math.isfinite(float(c)):
                    rows.append((d.date().isoformat(), float(c)))
    m = {}
    for d, v in rows:
        if math.isfinite(v):
            m[d] = v
    return [{"d": d, "v": m[d]} for d in sorted(m)]


S0 = {}
for k in ["vix3m"] + [k for k in KEYS if k != "vix3m"]:
    S0[k] = load(k)
S = {k: [x for x in v if x["d"] >= CUT] for k, v in S0.items()}


def rs(a, b):
    mb = {x["d"]: x["v"] for x in b}
    return [{"d": x["d"], "v": x["v"] / mb[x["d"]]} for x in a if mb.get(x["d"], 0) > 0]
ratio = lambda a, b: rs(S[a], S[b])
roc = lambda s, n: [{"d": x["d"], "v": x["v"] / s[i]["v"] - 1} for i, x in enumerate(s[n:])]
dif = lambda s, n: [{"d": x["d"], "v": x["v"] - s[i]["v"]} for i, x in enumerate(s[n:])]
def sma(s, n):
    out, acc = [], 0.0
    for i, x in enumerate(s):
        acc += x["v"]
        if i >= n: acc -= s[i - n]["v"]
        if i >= n - 1: out.append({"d": x["d"], "v": acc / n})
    return out
neg = lambda s: [{"d": x["d"], "v": -x["v"]} for x in s]
def dd(s, n):
    return [{"d": x["d"], "v": 1 - x["v"] / max(y["v"] for y in s[max(0, i - n + 1):i + 1])} for i, x in enumerate(s)]
def rv(s, n):
    r = [{"d": x["d"], "v": math.log(x["v"] / s[i]["v"])} for i, x in enumerate(s[1:])]
    out = []
    for i, x in enumerate(r[n - 1:]):
        w = [y["v"] for y in r[i:i + n]]
        mu = sum(w) / n
        va = sum((b - mu) ** 2 for b in w) / (n - 1)
        out.append({"d": x["d"], "v": math.sqrt(va * 252)})
    return out
p1 = lambda x: ("+" if x >= 0 else "-") + f"{abs(x * 100):.1f}%"

rows, acc, series = [], {}, {}
def add(id_, name, grp, stress, reading):
    if len(stress) < 60: return
    cur = stress[-1]
    srt = sorted(x["v"] for x in stress)
    lt, lte = bisect.bisect_left(srt, cur["v"]), bisect.bisect_right(srt, cur["v"])
    score = max(1, math.ceil(((lt + (lte - lt) / 2) / len(srt)) * 10))
    level = "极高" if score >= 9 else "高" if score >= 7 else "中等" if score >= 5 else "关注" if score >= 3 else "低"
    rows.append(dict(id=id_, name=name, group=grp, reading=reading(cur["v"]), score=score, level=level, asof=cur["d"]))
    sc_by_d = {}
    for x in stress:
        a, b = bisect.bisect_left(srt, x["v"]), bisect.bisect_right(srt, x["v"])
        sc = max(1, math.ceil(((a + (b - a) / 2) / len(srt)) * 10))
        sc_by_d[x["d"]] = sc
        e = acc.get(x["d"], [0, 0]); acc[x["d"]] = [e[0] + sc, e[1] + 1]
    series[id_] = sc_by_d

hy = ratio("hyg", "ief")
add("hy_level", "高收益债相对国债（HYG/IEF）", "credit", dd(hy, 252), lambda v: "距一年高点 " + p1(-v))
add("hy_roc", "高收益债 20 日变化（HYG/IEF）", "credit", neg(roc(hy, 20)), lambda v: p1(-v))
add("loans", "杠杆贷款（BKLN 20 日）", "credit", neg(roc(S["bkln"], 20)), lambda v: p1(-v))
add("stap_disc", "必需消费相对可选消费（XLP/XLY 60 日）", "cycle", roc(ratio("xlp", "xly"), 60), lambda v: p1(v))
add("ust", "美债收益率动量（10 年期 20 日）", "cycle", dif(S["tnx"], 20), lambda v: ("+" if v >= 0 else "-") + str(abs(round(v * 10))) + "bp")
add("crude", "原油动量（USO 20 日）", "cycle", roc(S["uso"], 20), lambda v: p1(v))
add("indu", "工业板块动量（XLI 20 日）", "cycle", neg(roc(S["xli"], 20)), lambda v: p1(-v))
add("trans", "运输板块动量（IYT 20 日）", "cycle", neg(roc(S["iyt"], 20)), lambda v: p1(-v))
secs = []
for k in ["xlk", "xlf", "xle", "xlv", "xlu", "xlb", "xlre", "xlc", "xlp", "xly", "xli"]:
    o = S[k]; m = {x["d"]: x["v"] for x in sma(o, 50)}
    secs.append({x["d"]: 0 if x["v"] > m[x["d"]] else 1 for x in o if x["d"] in m})
below = [{"d": x["d"], "v": sum(m[x["d"]] for m in secs)} for x in S["spx"] if all(x["d"] in m for m in secs)]
add("breadth", "板块广度（11 个行业 ETF 中低于 50 日均线的个数）", "trend", below, lambda v: f"{int(v)} / 11")
add("corr", "1 个月隐含相关性（COR1M）", "vol", S["cor1m"], lambda v: f"{v:.1f}")
add("vixts", "VIX 期限结构（VIX/VIX3M）", "vol", ratio("vix", "vix3m"), lambda v: f"{v:.2f}")
s = S["spx"]
add("rv40", "40 日已实现波动率（S&P 500）", "vol", rv(s, 40), lambda v: f"{v * 100:.1f}%")
m50, m200 = sma(s, 50), sma(s, 200)
add("death", "死叉风险（50 日相对 200 日均线）", "trend", [{"d": x["d"], "v": 1 - x["v"]} for x in rs(m50, m200)], lambda v: p1(-v))
add("ma50roc", "50 日均线 20 日变化（S&P 500）", "trend", neg(roc(m50, 20)), lambda v: p1(-v))
add("conv", "可转债（CWB 20 日）", "credit", neg(roc(S["cwb"], 20)), lambda v: p1(-v))
add("vvix", "VIX 的波动率（VVIX）", "vol", S["vvix"], lambda v: f"{v:.1f}")

hist = [[d, round(e[0] / e[1], 1)] for d, e in sorted(acc.items()) if e[1] >= 12]
asof = max(r["asof"] for r in rows)
days = [h[0] for h in hist]
ref5 = days[-6] if len(days) >= 6 else days[0]
for r in rows:
    r["chg5"] = r["score"] - series[r["id"]].get(ref5, r["score"])
rows.sort(key=lambda r: -r["score"])
avg = round(sum(r["score"] for r in rows) / len(rows), 1)
GN = {"credit": "信用", "vol": "波动与相关性", "trend": "趋势与广度", "cycle": "周期与宏观"}
groups = []
for g, n in GN.items():
    rs_ = [r for r in rows if r["group"] == g]
    groups.append(dict(key=g, name=n, avg=round(sum(r["score"] for r in rs_) / len(rs_), 1), n=len(rs_)))
lvl = lambda a: "极高" if a >= 8.5 else "高" if a >= 6.5 else "中等" if a >= 4.5 else "关注" if a >= 2.5 else "低"
h5 = next((h[1] for h in hist if h[0] == ref5), None)
h20 = hist[-21][1] if len(hist) > 21 else None
out = dict(
    built=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), asof=asof,
    summary=dict(avg=avg, level=lvl(avg), high=sum(1 for r in rows if r["score"] >= 7), n=len(rows),
                 chg5=None if h5 is None else round(hist[-1][1] - h5, 1), chg20=None if h20 is None else round(hist[-1][1] - h20, 1),
                 pct=round(100 * sum(1 for h in hist if h[1] <= hist[-1][1]) / len(hist))),
    rows=rows, groups=groups, hist=hist,
    read=T.get("read") or old.get("read", ""), next=T.get("next") or old.get("next", []),
)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("asof", asof, "avg", avg, lvl(avg), "high", out["summary"]["high"], "n", len(rows), "chg5", out["summary"]["chg5"],
      "groups", {g["key"]: g["avg"] for g in groups}, "hist", hist[0], len(hist))
print(" ".join(f'{r["id"]}:{r["score"]}' for r in rows))

# 专业版页面 /pro/stress/ 与全景版宏观页里的压力摘要由 build_tiers 生成，见 scripts/build_tiers.py
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tiers
build_tiers.main()
