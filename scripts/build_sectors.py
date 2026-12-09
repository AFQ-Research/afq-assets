"""Build site/sectors/data/latest.json（行业色块总览 · 全景版）for dashboard.afqresearch.com/sectors/.

Usage: python3 scripts/build_sectors.py <input_dir> [asof YYYY-MM-DD]
<input_dir> holds
  industries.js   私有“AFQ 行业总看板”的注册表（window.INDUSTRIES=[...]：行业、环节、股票池、市值）
  q*.json         FMP quote-change 的原样返回（[{symbol, 1D, 5D, 1M, ...}]），可分多个文件
                  （或 chg.txt：每行 "SYMBOL 1D 5D 1M"）
只发布涨跌幅（%，保留一位小数）和用于面积的市值档（十亿美元取整），不发布价格。
分档与私有看板一致：每个环节按市值降序，前一半或市值 ≥ 500 亿美元为核心；行业与环节涨跌 = 核心标的等权平均。"""
import datetime as dt, glob, json, os, re, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site/sectors/data/latest.json')
IN = sys.argv[1]
src = open(os.path.join(IN, 'industries.js'), encoding='utf-8').read()
m = re.search(r'window\.INDUSTRIES\s*=\s*(\[.*\])\s*;?\s*$', src, re.S)
if not m: sys.exit('STOP: industries.js 格式不对')
IND = json.loads(m.group(1))

Q = {}
for f in sorted(glob.glob(os.path.join(IN, 'q*.json'))):
    for r in json.load(open(f)):
        if r.get('symbol'): Q[r['symbol']] = [r.get('1D'), r.get('5D'), r.get('1M')]
p = os.path.join(IN, 'chg.txt')
if os.path.exists(p):
    for line in open(p):
        a = line.split()
        if len(a) == 4: Q[a[0]] = [float(x) for x in a[1:]]
r1 = lambda v: None if v is None else round(float(v), 1)

BENCH = [('SPY', '标普 500'), ('QQQ', '纳指 100'), ('IWM', '罗素 2000')]
avg = lambda a: round(sum(a) / len(a), 2) if a else None
out_ind, miss = [], []
for d in IND:
    fix = d.get('fix') or {}
    segs = []
    for sg in d['segs']:
        st = sorted([x for x in d['stocks'] if x['g'] == sg['id']], key=lambda x: -(x.get('mc') or 0))
        half = (len(st) + 1) // 2
        rows = []
        for i, x in enumerate(st):
            q = Q.get(x['s'])
            if q is None: miss.append(x['s'])
            rows.append(dict(s=x['s'], n=x.get('n', ''), core=bool(i < half or (x.get('mc') or 0) >= 50e9),
                             w=max(1, round((x.get('mc') or 0) / 1e9)), d1=r1(q[0]) if q else None, d5=r1(q[1]) if q else None, m1=r1(q[2]) if q else None))
        core = [r for r in rows if r['core']]
        segs.append(dict(id=sg['id'], n=sg['n'], stocks=rows, **{k: avg([r[k] for r in core if r[k] is not None]) for k in ('d1', 'd5', 'm1')}))
    core = [r for s in segs for r in s['stocks'] if r['core']]
    out_ind.append(dict(id=d['id'], n=d['n'], segs=segs, ncore=len(core), nall=sum(len(s['stocks']) for s in segs),
                        **{k: avg([r[k] for r in core if r[k] is not None]) for k in ('d1', 'd5', 'm1')}))
if len(set(miss)) > 0.2 * sum(len(d['stocks']) for d in IND): sys.exit('STOP: 超过两成股票没有涨跌数据（%d 只）' % len(set(miss)))
asof = sys.argv[2] if len(sys.argv) > 2 and re.match(r'\d{4}-\d\d-\d\d$', sys.argv[2]) else dt.datetime.now(ZoneInfo('America/New_York')).strftime('%Y-%m-%d')
out = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), asof=asof,
           bench=[dict(s=s, n=n, d1=r1(Q[s][0]), d5=r1(Q[s][1]), m1=r1(Q[s][2])) for s, n in BENCH if s in Q],
           industries=out_ind, missing=sorted(set(miss)))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('sectors %s · ' % asof + ' · '.join('%s %+.2f%%' % (d['n'], d['d1'] or 0) for d in out_ind) + (' · 缺 %d 只：%s' % (len(set(miss)), ','.join(sorted(set(miss)))) if miss else ''))

if not (len(sys.argv) > 2 and sys.argv[-1] == '--no-tiers'):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_tiers
    build_tiers.main()
