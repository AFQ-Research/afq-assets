"""Build pro/inflation/data/latest.json — AFQ 通胀观察（完整版；全景版由 build_tiers 生成）。

Usage: python3 scripts/build_inflation.py <in_dir> [--no-tiers]
<in_dir> 里放（都可选，缺的沿用上次）：
  fred/<ID>.csv   FRED 原样 CSV（fredgraph.csv，任意起止），合并进 pro/inflation/data/series.json（同月以新值为准，处理修订）。
                  日度序列有两种文件：<ID>.csv 用 &fq=Monthly&fam=avg 取月均（含当月至今），<ID>_d.csv 取最近两周日度值（只用来记最新一天）
                  月度：PCEPILFE CPILFESL CPIAUCSL PCEPI CUSR0000SAH1 CUSR0000SASL2RS CORESTICKM159SFRBATL
                        EXPINF1YR FRBATLWGT3MMAUMHWGO PPIFIS
                  日度（按月取均值，另记最新一天）：T10YIE T5YIFR DCOILWTICO
  nowcast.json    克利夫兰联储通胀实时预测 {"updated":"YYYY-MM-DD","rows":[{"month":"YYYY-MM","cpi":…,"core_cpi":…,"pce":…,"core_pce":…,
                  "cpi_y":…,"core_cpi_y":…,"pce_y":…,"core_pce_y":…}]}（环比 %、同比 %；已公布的项给 null）
  sce.json        纽约联储消费者预期调查 {"month":"YYYY-MM","released":"YYYY-MM-DD","y1":…,"y3":…,"y5":…,"d1":…,"d3":…,"d5":…}
  cal.json        接下来的发布 [{"date":"YYYY-MM-DD","time":"08:30","event":"…","src":"BLS"}]
  text.json       {"read":"…"}：解读（只在专业版显示）
所有数据来自政府和联储的公开发布（BLS、BEA、克利夫兰联储、亚特兰大联储、纽约联储、美国财政部 / 美联储、能源信息署经 FRED）。

AFQ 通胀方向指数（2026-12-13 样稿；原名“通胀压力指数”）：回答“未来几个月核心通胀更可能往上走还是往下走”，−100 降温 … +100 升温。
三个分项，各子项按锚点线性映射（0 = 中性，超出截断）：
  动能 40%：核心 PCE、核心 CPI 的 3 个月年化减同比（±0.8 个百分点 = ±100），两项平均
  上游 30%：PPI 最终需求 3 个月年化减核心 PCE 同比（±4 个百分点）权重 2/3；WTI 原油同比（−40% / +50%）权重 1/3
  预期 30%：克利夫兰联储 1 年期通胀预期减核心 PCE 同比（±1 个百分点）；10 年期盈亏平衡通胀率 6 个月变化（±0.4 个百分点）；两项平均
回测（2000-01 至 2026-06 月度，目标：最新已知核心 PCE 同比在 6 个月后是否更高）：AUC 全样本 0.72，2000–2014 为 0.74，
2015 以后样本外 0.72，2021 以后 0.82。指数 ≥ +50 的月份，6 个月后核心 PCE 同比上升的占 79%（平均 +0.40 个百分点）；
≤ −50 的只占 14%（平均 −0.43）。粘性分项（住房、超级核心、粘性 CPI）和工资的水平值对方向没有区分力（AUC 0.37–0.55，
高位反而更可能回落），只作“温度”读数，不计入指数。权重：2000–2014 网格最优为 40/20/40，样本外与等权都在 0.71 左右，取 40/30/30。
档位：≥ +50 升温，+20 到 +50 偏升温，−20 到 +20 平稳，−50 到 −20 偏降温，≤ −50 降温。
"""
import csv, json, os, sys, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, 'pro', 'inflation', 'data')
SER = os.path.join(DIR, 'series.json')
OUT = os.path.join(DIR, 'latest.json')
MONTHLY = ['PCEPILFE', 'CPILFESL', 'CPIAUCSL', 'PCEPI', 'CUSR0000SAH1', 'CUSR0000SASL2RS', 'CORESTICKM159SFRBATL',
           'EXPINF1YR', 'FRBATLWGT3MMAUMHWGO', 'PPIFIS',
           'TSSOSSELLSAMFRBDAL', 'PFGSAMFRBDAL', 'PPCDISA066MSFRBNY']  # 后三个：地区联储调查价格分项（预警用）
DAILY = ['T10YIE', 'T5YIFR', 'DCOILWTICO']
W = {'mom': .4, 'up': .3, 'exp': .3}
# 克利夫兰联储实时预测的历史误差（2013-08 至 2026-11，公布前最后一版对公布值，环比 RMSE 与误差 ≤ 0.1 的占比；见项目文档《通胀实时预测-误差回测》）
ERR = {'cpi': (0.15, 66), 'core_cpi': (0.16, 68), 'pce_pre': (0.12, 68), 'core_pce_pre': (0.12, 68), 'pce_post': (0.07, 85), 'core_pce_post': (0.08, 82)}
# 调查预警：本月读数减前 3 个月均值，按 2010–2015 的均值和标准差标准化；组合 = (2×达拉斯服务业销售价格 + 达拉斯制造业成品价格 + 纽约联储支付价格) / 4
SURV = [('TSSOSSELLSAMFRBDAL', '达拉斯联储服务业：销售价格', 5.9819, 3.6183, 2),
        ('PFGSAMFRBDAL', '达拉斯联储制造业：成品价格', 2.0667, 8.0767, 1),
        ('PPCDISA066MSFRBNY', '纽约联储制造业：支付价格', 24.4389, 12.4169, 1)]
SURV_B, SURV_TH = 0.09, 0.6  # 组合每 1 个单位对应核心 CPI 环比偏离实时预测约 0.09 个百分点；|组合| ≥ 0.6 亮灯


def mshift(m, k):
    y, mo = int(m[:4]), int(m[5:7]) - 1 + k
    return '%04d-%02d' % (y + mo // 12, mo % 12 + 1)


def lin(x, lo, hi):
    if x is None:
        return None
    return max(-100.0, min(100.0, 100 * x / hi if x >= 0 else -100 * x / lo))


def avg(xs, ws=None):
    ws = ws or [1] * len(xs)
    p = [(x, w) for x, w in zip(xs, ws) if x is not None]
    return sum(x * w for x, w in p) / sum(w for _, w in p) if p else None


def level(v):
    return '升温' if v >= 50 else '偏升温' if v >= 20 else '平稳' if v > -20 else '偏降温' if v > -50 else '降温'


MNAME = lambda k: '%d 月' % int(k[5:7])


def next_prints(now_c, cal, S):
    """下一次数据：每个还没公布的月份、每个指标一行，附实时预测与历史误差。"""
    out = []
    if not now_c:
        return out
    cpi_known = set(S['m'].get('CPILFESL', {}))
    pce_known = set(S['m'].get('PCEPILFE', {}))
    for r in sorted(now_c['rows'], key=lambda x: x['month']):
        mo = r['month']
        if mo not in cpi_known and r.get('core_cpi') is not None:
            ev = next((c for c in cal if c['event'].startswith(MNAME(mo)) and 'CPI' in c['event']), None)
            out.append(dict(key='cpi', month=mo, name='%s CPI' % MNAME(mo), date=ev and ev['date'], time=ev and ev['time'], src='BLS',
                            core=r['core_cpi'], core_y=r.get('core_cpi_y'), head=r.get('cpi'), head_y=r.get('cpi_y'),
                            err_core=ERR['core_cpi'], err_head=ERR['cpi'], state='预测'))
        if mo not in pce_known and r.get('core_pce') is not None:
            post = mo in cpi_known
            ev = next((c for c in cal if c['event'].startswith(MNAME(mo)) and 'PCE' in c['event']), None)
            out.append(dict(key='pce', month=mo, name='%s PCE' % MNAME(mo), date=ev and ev['date'], time=ev and ev['time'], src='BEA',
                            core=r['core_pce'], core_y=r.get('core_pce_y'), head=r.get('pce'), head_y=r.get('pce_y'),
                            err_core=ERR['core_pce_post' if post else 'core_pce_pre'], err_head=ERR['pce_post' if post else 'pce_pre'],
                            state='基本确定' if post else '预测'))
    out.sort(key=lambda x: x['date'] or '9999')
    return out


def survey(S):
    rows, zs, ws = [], [], []
    for sid, name, mu, sd, w in SURV:
        m = S['m'].get(sid, {})
        if not m:
            continue
        k = max(m)
        prev = [m.get(mshift(k, -i)) for i in (1, 2, 3)]
        dz = None if None in prev else ((m[k] - sum(prev) / 3) / sd)
        rows.append(dict(name=name, month=k, value=m[k], prev=prev[0], dz=None if dz is None else round(dz, 2)))
        if dz is not None:
            zs.append(dz); ws.append(w)
    if len(zs) < len(SURV):
        return dict(rows=rows, mix=None, signal='数据不全')
    mix = sum(z * w for z, w in zip(zs, ws)) / sum(ws)
    sig = '偏热预警' if mix >= SURV_TH else '偏冷预警' if mix <= -SURV_TH else '未触发'
    k = max(r['month'] for r in rows)
    return dict(rows=rows, mix=round(mix, 2), signal=sig, implied=round(SURV_B * mix, 2), month=k, th=SURV_TH,
                used=k in S['m'].get('CPILFESL', {}))  # True：这期调查对应的 CPI 已经公布，下一期调查出来前只作参考


# ---------------- 序列 ----------------
def load_series():
    if os.path.exists(SER):
        return json.load(open(SER))
    return {'m': {}, 'last': {}}


def merge_csv(S, path, sid, monthly=False, last_only=False):
    rows = []
    with open(path) as f:
        r = csv.reader(f)
        next(r, None)
        for row in r:
            if len(row) < 2:
                continue
            try:
                rows.append((row[0], float(row[1])))
            except ValueError:
                pass
    if not rows:
        return 0
    if last_only:
        S['last'][sid] = [rows[-1][0], rows[-1][1]]
        return len(rows)
    m = S['m'].setdefault(sid, {})
    if sid in DAILY and not monthly:
        g = {}
        for d, v in rows:
            g.setdefault(d[:7], []).append(v)
        for k, vs in g.items():
            m[k] = round(sum(vs) / len(vs), 4)
        S['last'][sid] = [rows[-1][0], rows[-1][1]]
    elif sid in DAILY:  # 月均文件：只更新月度值，最新一天由 _d 文件记
        for d, v in rows:
            m[d[:7]] = v
    else:
        for d, v in rows:
            m[d[:7]] = v
        S['last'][sid] = [rows[-1][0][:7], rows[-1][1]]
    return len(rows)


def seed(S, path):
    """一次性：从浏览器导出的紧凑文本（ID=YYMM:值 …）建 series.json。"""
    for ln in open(path):
        ln = ln.strip()
        if not ln or '=' not in ln:
            continue
        k, v = ln.split('=', 1)
        if k.endswith('_last'):
            d, x = v.split(',')
            S['last'][k[:-5]] = [d, float(x)]
            continue
        m = S['m'].setdefault(k, {})
        for it in v.split():
            a, b = it.split(':')
            m['20%s-%s' % (a[:2], a[2:])] = float(b)
        if k not in DAILY:
            last = max(m)
            S['last'][k] = [last, m[last]]


# ---------------- 计算 ----------------
class Calc:
    def __init__(s, S):
        s.m = S['m']

    def v(s, sid, k):
        return s.m.get(sid, {}).get(k)

    def latest(s, sid, upto):
        """upto 及以前最近有值的月份（最多回看 3 个月）。"""
        for i in range(4):
            k = mshift(upto, -i)
            if s.v(sid, k) is not None:
                return k
        return None

    def yoy(s, sid, k):
        a, b = s.v(sid, k), s.v(sid, mshift(k, -12)) if k else None
        if a is None or b is None:
            b2 = s.gi(sid, mshift(k, -12)) if k else None
            if a is None or b2 is None:
                return None
            b = b2
        return (a / b - 1) * 100

    def gi(s, sid, k):
        """2025-10 停摆缺月：用前后两月几何平均补。"""
        a, b = s.v(sid, mshift(k, -1)), s.v(sid, mshift(k, 1))
        return (a * b) ** .5 if a and b else None

    def get(s, sid, k):
        x = s.v(sid, k)
        return x if x is not None else s.gi(sid, k)

    def ann(s, sid, k, n):
        a, b = s.get(sid, k), s.get(sid, mshift(k, -n)) if k else None
        if a is None or b is None:
            return None
        return ((a / b) ** (12 / n) - 1) * 100

    def chg(s, sid, k, n):
        a, b = s.v(sid, k), s.v(sid, mshift(k, -n))
        return None if a is None or b is None else a - b

    def at(s, mo):
        """mo 月末能看到的读数：月度数据取 mo−1 及以前最近一个月，日度取 mo 当月均值；返回分项与指数。"""
        pk = s.latest('PCEPILFE', mshift(mo, -1))
        ck = s.latest('CPILFESL', mshift(mo, -1))
        fk = s.latest('PPIFIS', mshift(mo, -1))
        ek = s.latest('EXPINF1YR', mo)
        pce_y = s.yoy('PCEPILFE', pk) if pk else None
        r = dict(pk=pk, ck=ck, fk=fk, ek=ek, pce_y=pce_y)
        r['pce_3'] = s.ann('PCEPILFE', pk, 3) if pk else None
        r['cpi_y'] = s.yoy('CPILFESL', ck) if ck else None
        r['cpi_3'] = s.ann('CPILFESL', ck, 3) if ck else None
        r['ppi_3'] = s.ann('PPIFIS', fk, 3) if fk else None
        r['oil_y'] = s.yoy('DCOILWTICO', mo) if s.v('DCOILWTICO', mo) else None
        r['e1'] = s.v('EXPINF1YR', ek) if ek else None
        r['be_6'] = s.chg('T10YIE', mo, 6)
        d = lambda a, b: None if a is None or b is None else a - b
        r['mom_p'] = d(r['pce_3'], pce_y)
        r['mom_c'] = d(r['cpi_3'], r['cpi_y'])
        r['ppi_gap'] = d(r['ppi_3'], pce_y)
        r['e1_gap'] = d(r['e1'], pce_y)
        sub = {
            'mom_p': lin(r['mom_p'], -.8, .8), 'mom_c': lin(r['mom_c'], -.8, .8),
            'ppi': lin(r['ppi_gap'], -4, 4), 'oil': lin(r['oil_y'], -40, 50),
            'e1': lin(r['e1_gap'], -1, 1), 'be': lin(r['be_6'], -.4, .4)}
        g = {'mom': avg([sub['mom_p'], sub['mom_c']]), 'up': avg([sub['ppi'], sub['oil']], [2, 1]),
             'exp': avg([sub['e1'], sub['be']])}
        r['sub'], r['grp'] = sub, g
        r['index'] = avg([g[k] for k in W], [W[k] for k in W])
        return r


def ymd(k):
    return k + '-01' if k and len(k) == 7 else k


def mlabel(k):
    return '%d 月' % int(k[5:7]) if k else ''


def build(in_dir):
    S = load_series()
    if '--seed' in sys.argv:
        seed(S, sys.argv[sys.argv.index('--seed') + 1])
    fdir = os.path.join(in_dir, 'fred')
    got = []
    if os.path.isdir(fdir):
        for fn in sorted(os.listdir(fdir)):
            sid = fn.rsplit('.', 1)[0]
            if sid.endswith('_d') and sid[:-2] in DAILY:
                if merge_csv(S, os.path.join(fdir, fn), sid[:-2], last_only=True):
                    got.append(sid)
            elif sid in MONTHLY + DAILY:
                if merge_csv(S, os.path.join(fdir, fn), sid, monthly=True):
                    got.append(sid)
    miss = [x for x in MONTHLY + DAILY if x not in S['m']]
    if miss:
        sys.exit('STOP: 缺序列 ' + ' '.join(miss))
    os.makedirs(DIR, exist_ok=True)
    json.dump(S, open(SER, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)

    rd = lambda n, d=None: json.load(open(os.path.join(in_dir, n))) if os.path.exists(os.path.join(in_dir, n)) else d
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    now_c = rd('nowcast.json', old.get('nowcast'))
    sce = rd('sce.json', old.get('sce'))
    cal = rd('cal.json', old.get('cal', []))
    text = rd('text.json', {'read': old.get('read', '')})

    C = Calc(S)
    asof = max(S['last'][x][0] for x in DAILY)
    mo = asof[:7]
    cur = C.at(mo)
    if cur['index'] is None:
        sys.exit('STOP: 指数算不出')
    v = round(cur['index'])
    prev = C.at(mshift(mo, -1))['index']

    # 走势：2021-01 起每月
    hist, k = [], '2021-01'
    while k <= mo:
        x = C.at(k)
        if x['index'] is not None:
            hist.append([k, round(x['index']), None if x['pce_y'] is None else round(x['pce_y'], 2)])
        k = mshift(k, 1)

    f1 = lambda x: None if x is None else round(x, 1)
    f2 = lambda x: None if x is None else round(x, 2)
    pk, ck, fk, ek = cur['pk'], cur['ck'], cur['fk'], cur['ek']
    sg = lambda x: ('+' if x > 0 else '−' if x < 0 else '') + ('%.2f' % abs(x)).rstrip('0').rstrip('.')
    comps = [
        dict(key='mom', name='动能', weight=W['mom'], score=None if cur['grp']['mom'] is None else round(cur['grp']['mom']),
             parts=[dict(label='核心 PCE：3 个月年化 − 同比', value=f2(cur['mom_p']), unit='个百分点', date=ymd(pk), score=f1(cur['sub']['mom_p'])),
                    dict(label='核心 CPI：3 个月年化 − 同比', value=f2(cur['mom_c']), unit='个百分点', date=ymd(ck), score=f1(cur['sub']['mom_c']))]),
        dict(key='up', name='上游成本', weight=W['up'], score=None if cur['grp']['up'] is None else round(cur['grp']['up']),
             parts=[dict(label='PPI 最终需求 3 个月年化 − 核心 PCE 同比', value=f2(cur['ppi_gap']), unit='个百分点', date=ymd(fk), score=f1(cur['sub']['ppi'])),
                    dict(label='WTI 原油同比（月均）', value=f1(cur['oil_y']), unit='%', date=asof, score=f1(cur['sub']['oil']))]),
        dict(key='exp', name='通胀预期', weight=W['exp'], score=None if cur['grp']['exp'] is None else round(cur['grp']['exp']),
             parts=[dict(label='1 年期预期（克利夫兰联储）− 核心 PCE 同比', value=f2(cur['e1_gap']), unit='个百分点', date=ymd(ek), score=f1(cur['sub']['e1'])),
                    dict(label='10 年期盈亏平衡通胀率 6 个月变化', value=f2(cur['be_6']), unit='个百分点', date=asof, score=f1(cur['sub']['be']))]),
    ]

    # 温度读数（全景版也显示）
    def t(label, val, unit, date, sub='', key=''):
        return dict(key=key, label=label, value=None if val is None else ('%.2f' % val if abs(val) < 10 else '%.1f' % val), unit=unit, date=date, sub=sub)
    lk = lambda sid: S['last'][sid][0]
    sh, sc, st = lk('CUSR0000SAH1'), lk('CUSR0000SASL2RS'), lk('CORESTICKM159SFRBATL')
    wg, pp, hc, hp = lk('FRBATLWGT3MMAUMHWGO'), lk('PPIFIS'), lk('CPIAUCSL'), lk('PCEPI')
    groups = [
        dict(key='real', name='实际通胀', note='离 2% 目标多远', tiles=[
            t('核心 PCE 同比', C.yoy('PCEPILFE', pk), '%', ymd(pk), '3 个月年化 %.2f%%' % C.ann('PCEPILFE', pk, 3), 'pce'),
            t('核心 CPI 同比', C.yoy('CPILFESL', ck), '%', ymd(ck), '3 个月年化 %.2f%%' % C.ann('CPILFESL', ck, 3), 'cpi'),
            t('CPI 同比', C.yoy('CPIAUCSL', hc), '%', ymd(hc), '含食品和能源'),
            t('PCE 同比', C.yoy('PCEPI', hp), '%', ymd(hp), '含食品和能源')]),
        dict(key='sticky', name='粘性部分', note='降得慢的那部分', tiles=[
            t('住房 CPI 同比', C.yoy('CUSR0000SAH1', sh), '%', ymd(sh), '3 个月年化 %.2f%%' % C.ann('CUSR0000SAH1', sh, 3)),
            t('核心服务除住房 同比', C.yoy('CUSR0000SASL2RS', sc), '%', ymd(sc), '3 个月年化 %.2f%%' % C.ann('CUSR0000SASL2RS', sc, 3)),
            t('粘性价格 CPI 同比', C.v('CORESTICKM159SFRBATL', st), '%', ymd(st), '亚特兰大联储，剔除食品能源')]),
        dict(key='exp', name='通胀预期', note='家庭和市场怎么想', tiles=[
            t('消费者 1 年期预期', sce and sce.get('y1'), '%', sce and ymd(sce['month']),
              ('3 年期 %.1f%%' % sce['y3']) + ('，较上月 %s' % sg(sce['d1']) if sce.get('d1') is not None else '') if sce else '', 'sce'),
            t('5 年后 5 年通胀预期', S['last']['T5YIFR'][1], '%', S['last']['T5YIFR'][0], '国债市场隐含'),
            t('10 年期盈亏平衡通胀率', S['last']['T10YIE'][1], '%', S['last']['T10YIE'][0], '6 个月变化 %s' % sg(round(cur['be_6'], 2)) if cur['be_6'] is not None else ''),
            t('1 年期预期（模型）', C.v('EXPINF1YR', ek), '%', ymd(ek), '克利夫兰联储')]),
        dict(key='cost', name='成本端', note='工资和上游价格', tiles=[
            t('工资增长追踪', C.v('FRBATLWGT3MMAUMHWGO', wg), '%', ymd(wg), '亚特兰大联储，3 个月移动平均'),
            t('PPI 最终需求 同比', C.yoy('PPIFIS', pp), '%', ymd(pp), '3 个月年化 %.2f%%' % C.ann('PPIFIS', pp, 3)),
            t('WTI 原油', S['last']['DCOILWTICO'][1], '美元', S['last']['DCOILWTICO'][0], '月均同比 %s%%' % sg(round(cur['oil_y'], 1)) if cur['oil_y'] is not None else '')]),
    ]

    pce_y = cur['pce_y']
    nxt = next_prints(now_c, cal, S)
    sv = survey(S)
    n0 = nxt[0] if nxt else None
    if n0:
        headline = '下一次数据：%s 公布 %s，核心环比预计 %.2f%%%s；通胀方向指数 %s %s' % (
            '%d/%d' % (int(n0['date'][5:7]), int(n0['date'][8:10])) if n0['date'] else '', n0['name'], n0['core'],
            '（基本确定）' if n0['state'] == '基本确定' else '', ('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)), level(v))
    else:
        headline = '通胀方向指数 %s %s：核心 PCE 同比 %.2f%%' % (('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)), level(v), pce_y)

    # 转向条件（专业版）
    turns = []
    g, sub = cur['grp'], cur['sub']
    def idx_with(**kw):
        x = dict(g); x.update(kw)
        return avg([x[k] for k in W], [W[k] for k in W])
    def solve(f, lo, hi, target):
        """f 单调；在 [lo, hi] 里二分，返回 f(x) 刚好到 target 的 x。"""
        for _ in range(40):
            mid = (lo + hi) / 2
            (lo, hi) = (mid, hi) if (f(mid) - target) * (f(lo) - target) > 0 else (lo, mid)
        return (lo + hi) / 2
    up_of = lambda gap: avg([lin(gap, -4, 4), sub['oil']], [2, 1])
    exp_of = lambda be: avg([sub['e1'], lin(be, -.4, .4)])
    if v >= 20:
        # 回到平稳：动能归零（3 个月年化回到同比）之后，PPI 还要降到哪里
        gap = solve(lambda x: idx_with(mom=0, up=up_of(x)), -4, 4, 19.5)
        if idx_with(mom=0, up=up_of(-4)) < 19.5:
            turns.append(dict(name='回到平稳', text='两件事同时发生：核心 PCE 和核心 CPI 的 3 个月年化回落到同比水平（核心 CPI 约 %.2f%%），且 PPI 最终需求 3 个月年化降到 %.1f%% 以下（现为 %.1f%%）。' % (
                cur['cpi_y'], pce_y + gap, cur['ppi_3'])))
        if v < 50:
            be = solve(lambda x: idx_with(exp=exp_of(x)), -.4, .4, 50)
            if idx_with(exp=exp_of(.4)) >= 50:
                turns.append(dict(name='升到“升温”', text='只差 %d 点：10 年期盈亏平衡通胀率 6 个月变化从 %s 回升到 %s 个百分点以上即可（其他不变）。' % (
                    50 - v, sg(round(cur['be_6'], 2)), sg(round(be, 2)))))
    elif v <= -20:
        turns.append(dict(name='回到平稳', text='核心 CPI 的 3 个月年化回到 %.2f%% 以上，动能分项回到 −20 以内。' % (cur['cpi_y'] - .16)))
    else:
        turns.append(dict(name='转向升温', text='核心 CPI 的 3 个月年化升到 %.2f%% 以上，或 PPI 最终需求 3 个月年化升到 %.1f%% 以上。' % (cur['cpi_y'] + .32, pce_y + 1.6)))
        turns.append(dict(name='转向降温', text='核心 CPI 的 3 个月年化降到 %.2f%% 以下，且油价同比转负。' % (cur['cpi_y'] - .32)))
    if g['exp'] is not None and g['exp'] < -10:
        turns.append(dict(name='预期在压', text='市场的长期预期在往下走：10 年期盈亏平衡通胀率 6 个月变化 %s 个百分点，把指数压低了约 %d 点。只要它不回头，油价和 PPI 的冲击更像一次性的。' % (
            sg(round(cur['be_6'], 2)), round(-W['exp'] * g['exp']))))

    D = dict(
        built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), asof=asof, asof_m=max(pk, ck),
        index=dict(value=v, level=level(v), prev=None if prev is None else round(prev), month=mo),
        headline=headline, headline_lite='通胀方向指数 %s %s：核心 PCE 同比 %.2f%%，高出 2%% 目标 %.2f 个百分点' % (
            ('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)), level(v), pce_y, pce_y - 2), target=2.0, gap=round(pce_y - 2, 2),
        comps=comps, groups=groups, next=nxt, survey=sv, nowcast=now_c, sce=sce, cal=[c for c in cal if c['date'] >= asof][:5],
        hist=hist, turns=turns, read=text.get('read', ''),
    )
    json.dump(D, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('inflation %s: 方向指数 %s %s（上月 %s）| 动能 %s 上游 %s 预期 %s | 核心PCE %s %.2f%% 核心CPI %s %.2f%% | 新序列 %d' % (
        asof, v, level(v), D['index']['prev'], comps[0]['score'], comps[1]['score'], comps[2]['score'], pk, pce_y, ck, cur['cpi_y'], len(got)))
    return D


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    build(sys.argv[1])
    if '--no-tiers' not in sys.argv:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import build_tiers
        build_tiers.main()
