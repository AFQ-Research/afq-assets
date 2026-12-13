"""Build pro/liquidity/data/latest.json — AFQ 流动性观察（完整版；全景版由 build_tiers 生成）。

Usage: python3 scripts/build_liquidity.py <in_dir> [--no-tiers]
<in_dir> 里放私有“宏观风险与周期看板”的三个数据文件（原样保存即可，多余字段忽略）：
  liquidity.json   {"rows":[{week, fed_assets_bn, tga_bn, rrp_bn, reserves_bn, sofr, iorb, ...}]}  周度，周五为周末日
  repo_daily.json  {"rows":[{date, sofr_iorb_bp, srf_bn, ...}]}                                      日度
  fund_watch.json  [{id, topic, reading, tag, cls, note, date, src, url}]                            美联储与财政部要点
可选 text.json {"read": "…"}：解读（只在专业版显示）。

数据全部来自美联储（H.4.1、纽约联储）和财政部的公开数据。

AFQ 流动性松紧指数（2026-12-13 定稿）：三个分项各按三个锚点线性映射到 −100（紧）… 0 … +100（松），超出截断，加权平均。
  准备金 + 隔夜逆回购    2.80 万亿 = −100，3.10 万亿 = 0，3.50 万亿 = +100      权重 40%
  SOFR − IORB（5 日均）  +10bp = −100，0 = 0，−10bp = +100                      权重 40%
  常备回购用量（20 日均） 300 亿 = −100，50 亿 = 0，0 = +100                    权重 20%
权重来自 2018-05 至 2026-11 的周度回测（445 周）：检验各分项对“未来 20 个交易日 SOFR 触及目标区间上限”的区分能力（AUC）。
准备金+逆回购 0.87、SOFR−IORB 0.89；常备回购在 2021 年设立后 0.81（之前的回购操作是救火，方向相反）；
财政部账户 4 周变化只有 0.57，不计入指数，只作读数。2023 年以后样本外：等权四项 0.80，40/40/20 为 0.84。
档位：≥ +50 宽松，+20 到 +50 偏松，−20 到 +20 中性，−50 到 −20 偏紧，≤ −50 紧张。
"""
import json, os, sys, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'pro', 'liquidity', 'data', 'latest.json')


def lin(x, lo, mid, hi):
    """lo → −100, mid → 0, hi → +100 (lo may be above hi: then larger x is tighter)."""
    if x is None:
        return None
    if (hi - mid) * (x - mid) >= 0:
        s = (x - mid) / (hi - mid) * 100
    else:
        s = (x - mid) / (mid - lo) * 100
    return round(max(-100, min(100, s)))


def level(v):
    return '宽松' if v >= 50 else '偏松' if v >= 20 else '中性' if v > -20 else '偏紧' if v > -50 else '紧张'


COMPS = [  # key, name, unit, anchors (lo, mid, hi), weight
    ('base', '准备金 + 逆回购', 'bn', (2800, 3100, 3500), 0.4),
    ('spr', 'SOFR − IORB（5 日均）', 'bp', (10, 0, -10), 0.4),
    ('srf', '常备回购用量（20 日均）', 'bn', (30, 5, 0), 0.2),
]


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if not a:
        sys.exit('usage: build_liquidity.py <in_dir> [--no-tiers]')
    ind = a[0]
    L = [r for r in json.load(open(os.path.join(ind, 'liquidity.json')))['rows'] if r.get('reserves_bn') is not None]
    R = [r for r in json.load(open(os.path.join(ind, 'repo_daily.json')))['rows']]
    F = json.load(open(os.path.join(ind, 'fund_watch.json')))
    tp = os.path.join(ind, 'text.json')
    text = json.load(open(tp)) if os.path.exists(tp) else {}
    if len(L) < 6 or len(R) < 25:
        sys.exit('STOP: 数据太少（liquidity %d 周，repo %d 天）' % (len(L), len(R)))

    def comp_at(wi, upto):
        """各分项原始值：wi = 周序号，upto = 该周最后一天（日度序列截到这天）。"""
        w = L[wi]
        rd = [r for r in R if r['date'] <= upto]
        sp = [r['sofr_iorb_bp'] for r in rd if r.get('sofr_iorb_bp') is not None][-5:]
        sf = [r['srf_bn'] or 0 for r in rd if r.get('srf_bn') is not None][-20:]
        t4 = L[wi - 4]['tga_bn'] if wi >= 4 and L[wi - 4].get('tga_bn') is not None else None
        return {
            'base': round(w['reserves_bn'] + (w['rrp_bn'] or 0), 1),
            'res': w['reserves_bn'],
            'rrp': w['rrp_bn'],
            'spr': round(sum(sp) / len(sp), 1) if len(sp) == 5 else None,
            'srf': round(sum(sf) / len(sf), 2) if len(sf) == 20 else None,
            'tga': round(w['tga_bn'] - t4, 1) if t4 is not None and w.get('tga_bn') is not None else None,
        }

    def score(raw):  # 原始值单位：准备金、逆回购、常备回购、TGA 为十亿美元，利差为 bp；锚点同单位
        return [lin(raw[k], *anc) for k, n, u, anc, wt in COMPS]

    def agg(sc):
        ok = [(s, c[4]) for s, c in zip(sc, COMPS) if s is not None]
        return round(sum(s * w for s, w in ok) / sum(w for _, w in ok)) if len(ok) == len(COMPS) else None

    # 本周
    wi = len(L) - 1
    last_day = max(r['date'] for r in R if r.get('srf_bn') is not None)
    raw = comp_at(wi, last_day)
    sc = score(raw)
    idx = agg(sc)
    if idx is None:
        sys.exit('STOP: 有分项算不出来：%s' % raw)

    # 周度历史（专业版）：每周五当周的指数
    hist = []
    for i in range(4, len(L)):
        rr = comp_at(i, L[i]['week'])
        v = agg(score(rr))
        if v is not None:
            hist.append([L[i]['week'], v])

    # 2026-10 之前的周度读数用回填（pro/liquidity/data/hist_back.json，FRED 重算，2021-09 起）；之后用看板实时读数
    bp = os.path.join(os.path.dirname(OUT), 'hist_back.json')
    if os.path.exists(bp) and hist:
        hist = [r for r in json.load(open(bp))['rows'] if r[0] < hist[0][0]] + hist

    w, w4 = L[wi], L[wi - 4] if wi >= 4 else None
    sp_last = [r for r in R if r.get('sofr_iorb_bp') is not None][-1]
    srf_last = [r for r in R if r.get('srf_bn') is not None][-1]
    srf20 = [r for r in R if r.get('srf_bn') is not None][-20:]
    srf_peak = max(srf20, key=lambda r: r['srf_bn'] or 0)
    iorb = next((r['iorb'] for r in reversed(json.load(open(os.path.join(ind, 'repo_daily.json')))['rows']) if r.get('iorb') is not None), None)
    sg = lambda v, d=0: ('+' if v > 0 else '−' if v < 0 else '±') + ('%.*f' % (d, abs(v)))

    tiles = [
        dict(k='res', label='准备金 + 逆回购', value='%.2f' % (raw['base'] / 1000), unit='万亿美元',
             sub='准备金 %.2f 万亿，逆回购 %.1f 亿' % (w['reserves_bn'] / 1000, w['rrp_bn'] * 10), date=w['week']),
        dict(k='rrp', label='较 4 周前', value=sg(round((raw['base'] - (w4['reserves_bn'] + (w4['rrp_bn'] or 0))) * 10)) if w4 else '—', unit='亿美元',
             sub='逆回购高峰（2022 年底）超过 2 万亿，现已用尽', date=w['week']),
        dict(k='tga', label='财政部账户（TGA）', value='%.0f' % (w['tga_bn'] * 10), unit='亿美元',
             sub='较 4 周前 %s 亿' % sg((w['tga_bn'] - w4['tga_bn']) * 10) if w4 else '', date=w['week']),
        dict(k='spr', label='SOFR − IORB', value=sg(sp_last['sofr_iorb_bp']), unit='bp',
             sub='5 日均 %s bp' % sg(raw['spr'], 1) if raw['spr'] is not None else '', date=sp_last['date']),
        dict(k='srf', label='常备回购用量', value=('%.1f' if srf_last['srf_bn'] * 10 >= 1 else '%.2f') % (srf_last['srf_bn'] * 10), unit='亿美元',
             sub='近 20 日最高 %.0f 亿（%s）' % (srf_peak['srf_bn'] * 10, srf_peak['date'][5:].replace('-', '/')), date=srf_last['date']),
        dict(k='fed', label='美联储总资产', value='%.2f' % (w['fed_assets_bn'] / 1000), unit='万亿美元',
             sub='较 4 周前 %s 亿' % sg((w['fed_assets_bn'] - w4['fed_assets_bn']) * 10) if w4 else '', date=w['week']),
    ]
    comps = [dict(key=k, name=n, raw=raw[k], score=s, weight=wt) for (k, n, u, _, wt), s in zip(COMPS, sc)]
    drag = min((c for c in comps if c['score'] is not None), key=lambda c: c['score'])
    lift = max((c for c in comps if c['score'] is not None), key=lambda c: c['score'])
    prev = hist[-2][1] if len(hist) >= 2 else None
    head = 'AFQ 流动性松紧指数 %s %s：%s最紧（%s），%s最松（%s）' % (sg(idx), level(idx), drag['name'].split('（')[0], sg(drag['score']), lift['name'].split('（')[0], sg(lift['score']))
    keep = {'rmp', 'refund', 'buyback', 'dates', 'rrp', 'mmf'}
    fund = [dict(id=x['id'], topic=x['topic'], reading=x['reading'], date=x['date'], src=x['src'], url=x['url'], tag=x.get('tag'), cls=x.get('cls'), note=x.get('note'))
            for x in F if x.get('id') in keep]
    turns = [
        dict(name='转紧', text='SOFR 连续 3 个交易日高于常备回购利率（目标区间上限）以上，或常备回购单日用量超过 500 亿且不在月末、季末；准备金跌破 2.85 万亿。'),
        dict(name='转松', text='储备管理购买恢复到每月 300 亿以上，或逆回购余额回到 1000 亿以上；SOFR 连续一个月低于 IORB。'),
    ]
    out = dict(
        built=dt.date.today().isoformat(), asof=max(last_day, w['week']), asof_week=w['week'], asof_day=last_day,
        iorb=iorb, index=dict(value=idx, level=level(idx), prev=prev),
        headline=head, comps=comps, tiles=tiles, hist=hist, fund=fund, turns=turns, read=text.get('read', ''),
    )
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('liquidity %s: 指数 %s %s（上周 %s）| %s' % (out['asof'], sg(idx), level(idx), prev,
          ' '.join('%s=%s(%s)' % (c['key'], c['raw'], c['score']) for c in comps)))
    if '--no-tiers' not in sys.argv:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import build_tiers
        build_tiers.main()


if __name__ == '__main__':
    main()
