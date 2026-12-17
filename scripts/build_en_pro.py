"""AFQ Pro (English) data: pro/<board>/data/latest.json (numbers) + English text → site/en-app/<board>/data/latest.json

The English Pro pages are written in English from scratch (site/en-app/<board>/index.html, sources in en-src/app/).
They never show Chinese and are not translations of the Chinese pages:
- Numbers come straight from the Pro data the update tasks already build.
- Fixed names (indicator names, levels, units) are English labels chosen here by field key.
- Commentary (headline, the take, what would change the reading, event notes) is written in English by the update
  tasks into content/en/text/<board>.json, from the data, for a US reader. Missing commentary shows "Update pending".

Boards: macro (Cross-Asset), stress, liquidity, inflation, fed, labor.
Run: python3 scripts/build_en_pro.py   (build_tiers.py calls it; build_en_site.py runs after it)
Exit is never fatal for the Chinese site: errors print WARN(en-pro) and leave the previous English file in place.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRO = os.path.join(ROOT, 'pro')
TEXT = os.path.join(ROOT, 'content', 'en', 'text')
APP = os.path.join(ROOT, 'site', 'en-app')
CJK = re.compile(r'[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]')
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
PENDING = None   # pages render "Update pending" for null commentary


def load(p, default=None):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return default


def text(board):
    return load(os.path.join(TEXT, board + '.json'), {}) or {}


def num(s):
    """'+318' / '−469' / '2,99' → float; None if not a number."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    m = re.search(r'[+\-−]?\d[\d,]*\.?\d*', str(s))
    return float(m.group(0).replace('−', '-').replace(',', '')) if m else None


def mlabel(ym):
    m = re.match(r'(\d{4})-(\d\d)', ym or '')
    return '%s %s' % (MON[int(m.group(2)) - 1], m.group(1)) if m else ym


def clean(o):
    """Drop any string that still contains Chinese (should not happen; guards the page)."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, str) and CJK.search(o):
        return None
    return o


def en_text(t, *keys):
    for k in keys:
        t = (t or {}).get(k) if isinstance(t, dict) else None
    return t if isinstance(t, str) and t.strip() and not CJK.search(t) else PENDING


# ---------------------------------------------------------------- liquidity
LIQ_LEVEL = [(-100, -50, 'Stressed'), (-50, -20, 'Tight'), (-20, 20, 'Neutral'), (20, 50, 'Easy'), (50, 101, 'Loose')]
LIQ_COMP = {'base': ('Reserves + reverse repo', '$B', 'Level of bank reserves plus the Fed\'s overnight reverse repo facility'),
            'spr': ('SOFR − IORB, 5-day avg', 'bp', 'Repo rate against the rate the Fed pays on reserves'),
            'srf': ('Standing repo usage, 20-day avg', '$B', 'Banks borrowing from the Fed\'s standing repo facility')}
LIQ_TILE = {'res': ('Reserves + reverse repo', '$T'), 'rrp': ('Change vs 4 weeks ago', '$B'), 'tga': ('Treasury General Account', '$B'),
            'spr': ('SOFR − IORB', 'bp'), 'srf': ('Standing repo usage', '$B'), 'fed': ('Fed total assets', '$T')}


def level(v, bands):
    for lo, hi, n in bands:
        if lo <= v < hi:
            return n
    return bands[-1][2]


def yi_to_b(v):
    return None if v is None else v / 10.0


def liquidity():
    d = load(os.path.join(PRO, 'liquidity', 'data', 'latest.json'))
    t = text('liquidity')
    I = d['index']
    tiles = []
    for x in d.get('tiles', []):
        k = x.get('k')
        name, unit = LIQ_TILE.get(k, (None, None))
        if not name:
            continue
        v = num(x.get('value'))
        if x.get('unit') == '亿美元':
            v = yi_to_b(v)
        sub = None
        s = x.get('sub', '') or ''
        if k == 'res':
            m = re.findall(r'([\d.]+) ?(万亿|亿)', s)
            if len(m) == 2:
                r = float(m[0][0]) * (1000 if m[0][1] == '万亿' else 0.1)
                rr = float(m[1][0]) * (1000 if m[1][1] == '万亿' else 0.1)
                sub = 'Reserves $%.2fT, reverse repo $%sB' % (r / 1000, ('%.2f' % rr).rstrip('0').rstrip('.'))
        elif k == 'rrp':
            sub = 'Reverse repo peaked above $2T in late 2022 and is now near empty'
        elif k in ('tga', 'fed'):
            m = re.search(r'前 ?([+\-−]?[\d,.]+)', s)
            c = num(m.group(1)) if m else None
            if c is not None:
                sub = '%s$%sB vs 4 weeks ago' % ('+' if c > 0 else '−' if c < 0 else '', ('%.1f' % abs(c / 10)).rstrip('0').rstrip('.'))
        elif k == 'spr':
            m = re.search(r'均 ?([+\-−]?[\d.]+)', s)
            c = num(m.group(1)) if m else None
            if c is not None:
                sub = '5-day avg %s%s bp' % ('+' if c > 0 else '−' if c < 0 else '', ('%.1f' % abs(c)).rstrip('0').rstrip('.'))
        elif k == 'srf':
            m = re.search(r'([\d.]+) ?亿（(\d+)/(\d+)）', s)
            if m:
                sub = '20-day high $%sB (%s %d)' % (('%.1f' % (float(m.group(1)) / 10)).rstrip('0').rstrip('.'), MON[int(m.group(2)) - 1], int(m.group(3)))
        tiles.append(dict(k=k, label=name, value=v, unit=unit, sub=sub, date=x.get('date')))
    comps = []
    for c in d.get('comps', []):
        name, unit, desc = LIQ_COMP.get(c['key'], (c['key'], '', ''))
        raw = c.get('raw')
        if c['key'] == 'base' and raw is not None:
            raw = raw  # $B already (2992.6 = $2,992.6B)
        comps.append(dict(key=c['key'], name=name, desc=desc, raw=raw, unit=unit, score=c.get('score'), weight=c.get('weight')))
    fund_en = (t.get('fund') or {})
    fund = []
    for f in d.get('fund', []):
        e = fund_en.get(f['id']) or {}
        fund.append(dict(id=f['id'], date=f.get('date'), url=f.get('url'), cls=f.get('cls'),
                         topic=en_text(e, 'topic'), reading=en_text(e, 'reading'), tag=en_text(e, 'tag'), note=en_text(e, 'note'),
                         source=en_text(e, 'source')))
    turns = t.get('turns') or {}
    v = I['value']
    out = dict(board='liquidity', asof=d.get('asof'), asof_week=d.get('asof_week'), iorb=d.get('iorb'),
               index=dict(value=v, level=level(v, LIQ_LEVEL), prev=I.get('prev')),
               comps=comps, tiles=tiles, hist=d.get('hist', []), fund=fund,
               turns=[dict(name='What would make it tighter', text=en_text(turns, 'tighter')),
                      dict(name='What would make it looser', text=en_text(turns, 'looser'))],
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), text_asof=t.get('asof'))
    return out


# ---------------------------------------------------------------- inflation
INF_LEVEL = [(-100, -50, 'Cooling fast'), (-50, -20, 'Cooling'), (-20, 20, 'Stable'), (20, 50, 'Warming'), (50, 101, 'Heating up')]
INF_GROUP = {'real': ('Realized inflation', 'How far from 2%'), 'sticky': ('Sticky prices', 'The slow-to-fall part'),
             'exp': ('Expectations', 'Households and markets'), 'cost': ('Costs', 'Wages and upstream prices')}
INF_TILE = {'核心 PCE 同比': 'Core PCE, y/y', '核心 CPI 同比': 'Core CPI, y/y', 'CPI 同比': 'CPI, y/y', 'PCE 同比': 'PCE, y/y',
            '住房 CPI 同比': 'Shelter CPI, y/y', '核心服务除住房 同比': 'Core services ex-shelter, y/y', '粘性价格 CPI 同比': 'Sticky-price CPI, y/y',
            '消费者 1 年期预期': 'Consumers, 1-yr expectation', '5 年后 5 年通胀预期': '5y5y forward inflation', '10 年期盈亏平衡通胀率': '10-yr breakeven',
            '1 年期预期（模型）': '1-yr expectation (model)', '工资增长追踪': 'Wage growth tracker', 'PPI 最终需求 同比': 'PPI final demand, y/y', 'WTI 原油': 'WTI crude'}
INF_SUBFIX = {'含食品和能源': 'Incl. food and energy', '国债市场隐含': 'Implied by Treasuries', '克利夫兰联储': 'Cleveland Fed model',
              '亚特兰大联储，剔除食品能源': 'Atlanta Fed, ex food and energy', '亚特兰大联储，3 个月移动平均': 'Atlanta Fed, 3-mo moving avg'}
INF_COMP = {'mom': ('Momentum', ['Core PCE: 3-mo annualized minus y/y', 'Core CPI: 3-mo annualized minus y/y']),
            'up': ('Upstream costs', ['PPI final demand 3-mo annualized minus core PCE y/y', 'WTI crude, y/y (monthly avg)']),
            'exp': ('Expectations', ['1-yr expectation (Cleveland Fed) minus core PCE y/y', '10-yr breakeven, 6-month change'])}
INF_SURVEY = {'达拉斯联储服务业：销售价格': 'Dallas Fed services: selling prices', '达拉斯联储制造业：成品价格': 'Dallas Fed manufacturing: finished goods prices',
              '纽约联储制造业：支付价格': 'NY Fed manufacturing: prices paid', '费城联储制造业：支付价格': 'Philadelphia Fed manufacturing: prices paid',
              '里士满联储制造业：支付价格': 'Richmond Fed manufacturing: prices paid', '堪萨斯城联储制造业：支付价格': 'Kansas City Fed manufacturing: prices paid'}


def inf_sub(s):
    s = s or ''
    if s in INF_SUBFIX:
        return INF_SUBFIX[s]
    m = re.match(r'^3 个月年化 ([\d.\-−]+)%$', s)
    if m:
        return '3-mo annualized %s%%' % m.group(1)
    m = re.match(r'^3 年期 ([\d.]+)%，较上月 (\S+)$', s)
    if m:
        return '3-yr %s%%, %s m/m' % (m.group(1), m.group(2))
    m = re.match(r'^6 个月变化 (\S+)$', s)
    if m:
        return '6-month change %s' % m.group(1)
    m = re.match(r'^月均同比 (\S+)$', s)
    if m:
        return 'Monthly avg %s y/y' % m.group(1)
    return None


def inflation():
    d = load(os.path.join(PRO, 'inflation', 'data', 'latest.json'))
    t = text('inflation')
    I = d['index']
    groups = []
    for g in d.get('groups', []):
        name, note = INF_GROUP.get(g['key'], (g['key'], ''))
        tiles = [dict(key=x.get('key'), label=INF_TILE.get(x['label']), value=x.get('value'), unit='$' if x.get('unit') == '美元' else x.get('unit'),
                      sub=inf_sub(x.get('sub')), date=x.get('date')) for x in g.get('tiles', [])]
        groups.append(dict(key=g['key'], name=name, note=note, tiles=tiles))
    comps = []
    for c in d.get('comps', []):
        name, labels = INF_COMP.get(c['key'], (c['key'], []))
        parts = [dict(label=labels[i] if i < len(labels) else None, value=p.get('value'),
                      unit='pp' if p.get('unit') == '个百分点' else p.get('unit'), date=p.get('date'), score=p.get('score')) for i, p in enumerate(c.get('parts', []))]
        comps.append(dict(key=c['key'], name=name, weight=c.get('weight'), score=c.get('score'), parts=parts))
    nxt = []
    for n in d.get('next', []):
        nxt.append(dict(key=n['key'], name='%s %s' % (mlabel(n.get('month')).split(' ')[0], 'PCE' if n['key'] == 'pce' else 'CPI'),
                        month=n.get('month'), date=n.get('date'), time=n.get('time'), src=n.get('src'),
                        core=n.get('core'), core_y=n.get('core_y'), head=n.get('head'), head_y=n.get('head_y'),
                        err_core=n.get('err_core'), err_head=n.get('err_head'),
                        state='Nearly locked in' if n.get('state') == '基本确定' else 'Nowcast'))
    sv = d.get('survey') or {}
    survey = dict(rows=[dict(name=INF_SURVEY.get(r['name']), month=r.get('month'), value=r.get('value'), prev=r.get('prev'), dz=r.get('dz')) for r in sv.get('rows', [])],
                  mix=sv.get('mix'), th=sv.get('th'), month=sv.get('month'),
                  signal={'未触发': 'No warning', '偏热预警': 'Running hot', '偏冷预警': 'Running cold'}.get(sv.get('signal'), None))
    cal = []
    for c in d.get('cal', []):
        m = re.match(r'(\d+) 月 (CPI|PPI|PCE)', c.get('event', ''))
        cal.append(dict(date=c.get('date'), time=c.get('time'), src=c.get('src'), event=('%s %s' % (MON[int(m.group(1)) - 1], m.group(2))) if m else None))
    v = I['value']
    nc = d.get('nowcast') or {}
    sce = d.get('sce') or {}
    out = dict(board='inflation', asof=d.get('asof'), asof_m=d.get('asof_m'), target=d.get('target'), gap=d.get('gap'),
               index=dict(value=v, level=level(v, INF_LEVEL), prev=I.get('prev'), month=I.get('month')),
               comps=comps, groups=groups, next=nxt, survey=survey, cal=cal, hist=d.get('hist', []),
               nowcast=dict(updated=nc.get('updated'), url=nc.get('url'), src='Cleveland Fed'),
               sce=dict(month=sce.get('month'), released=sce.get('released'), y1=sce.get('y1'), y3=sce.get('y3'), y5=sce.get('y5'),
                        d1=sce.get('d1'), d3=sce.get('d3'), d5=sce.get('d5'), url=sce.get('url'), src='New York Fed'),
               turns=[dict(name=en_text(x, 'name'), text=en_text(x, 'text')) for x in (t.get('turns') or [])],
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), text_asof=t.get('asof'))
    return out


# ---------------------------------------------------------------- stress
STRESS_LEVEL = [(0, 5, 'Low'), (5, 6.5, 'Moderate'), (6.5, 8.5, 'High'), (8.5, 11, 'Extreme')]
STRESS_ROW_LEVEL = {'低': 'Low', '中等': 'Moderate', '高': 'High', '极高': 'Extreme'}
STRESS_GROUP = {'credit': 'Credit', 'vol': 'Volatility & correlation', 'trend': 'Trend & breadth', 'cycle': 'Cycle & macro'}
STRESS_ROW = {
    'hy_level': ('High yield vs Treasuries (HYG/IEF)', 'from 1-yr high'), 'hy_roc': ('High yield vs Treasuries, 20-day change', ''),
    'conv': ('Convertibles (CWB, 20-day)', ''), 'loans': ('Leveraged loans (BKLN, 20-day)', ''),
    'rv40': ('S&P 500 realized volatility, 40-day', ''), 'corr': ('1-month implied correlation (COR1M)', ''),
    'vixts': ('VIX term structure (VIX/VIX3M)', ''), 'vvix': ('Volatility of VIX (VVIX)', ''),
    'breadth': ('Sector breadth: ETFs below 50-day average', 'of 11'), 'death': ('Death-cross risk (50-day vs 200-day)', ''),
    'ma50roc': ('S&P 500 50-day average, 20-day change', ''),
    'indu': ('Industrials momentum (XLI, 20-day)', ''), 'trans': ('Transports momentum (IYT, 20-day)', ''),
    'stap_disc': ('Staples vs discretionary (XLP/XLY, 60-day)', ''), 'ust': ('10-yr Treasury yield momentum, 20-day', ''),
    'crude': ('Crude oil momentum (USO, 20-day)', ''),
}


def stress_reading(rid, r):
    r = (r or '').strip()
    if rid == 'breadth':
        m = re.match(r'(\d+) ?/ ?(\d+)', r)
        return '%s of %s' % (m.group(1), m.group(2)) if m else None
    if rid == 'hy_level':
        m = re.search(r'([+\-−]?[\d.]+%)', r)
        return '%s from 1-yr high' % m.group(1).replace('-', '−') if m else None
    if CJK.search(r):
        m = re.search(r'([+\-−]?[\d.]+ ?(%|bp)?)', r)
        return m.group(1).replace('-', '−') if m else None
    return r.replace('-', '−') if r[:1] == '-' else r


def stress():
    d = load(os.path.join(PRO, 'stress', 'data', 'latest.json'))
    t = text('stress')
    S = d['summary']
    rows = [dict(id=r['id'], name=STRESS_ROW.get(r['id'], (None,))[0], group=r.get('group'), reading=stress_reading(r['id'], r.get('reading')),
                 score=r.get('score'), level=STRESS_ROW_LEVEL.get(r.get('level')), chg5=r.get('chg5'), asof=r.get('asof')) for r in d.get('rows', [])]
    groups = [dict(key=g['key'], name=STRESS_GROUP.get(g['key'], g['key']), avg=g.get('avg'), n=g.get('n')) for g in d.get('groups', [])]
    out = dict(board='stress', asof=d.get('asof'),
               summary=dict(avg=S.get('avg'), level=level(S.get('avg', 0), STRESS_LEVEL), high=S.get('high'), n=S.get('n'),
                            chg5=S.get('chg5'), chg20=S.get('chg20'), pct=S.get('pct')),
               rows=rows, groups=groups, hist=d.get('hist', []),
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), text_asof=t.get('asof'))
    return out


# ---------------------------------------------------------------- cross-asset
ASSET = {'equity': 'Equities', 'bond': 'Treasuries', 'commodity': 'Commodities', 'fx': 'US dollar'}
QUAD = {'10': ('Growth up, inflation down', 'Tailwind: equities, credit'), '11': ('Growth up, inflation up', 'Tailwind: commodities, TIPS'),
        '00': ('Growth down, inflation down', 'Tailwind: long Treasuries'), '01': ('Growth down, inflation up', 'Tailwind: gold, commodities')}
QUAD_SIG = {'工业产出同比': 'Industrial production, y/y', '非农就业同比': 'Payrolls, y/y', '失业率': 'Unemployment rate',
            'CPI 同比': 'CPI, y/y', '核心 CPI 同比': 'Core CPI, y/y', '10 年期盈亏平衡': '10-yr breakeven'}
DIR = {'上行': 'Rising', '下行': 'Falling', '持平': 'Flat', '下行（利好增长）': 'Falling (good for growth)', '上行（不利增长）': 'Rising (bad for growth)'}


def stance(key, score):
    if key == 'equity':
        return 'Risk elevated' if score <= -30 else 'Risk low' if score >= 30 else 'Neutral'
    return 'Bearish' if score <= -30 else 'Bullish' if score >= 30 else 'Neutral'


def cycle_label(r):
    return 'Fear side' if r <= 4 else 'Greed side' if r >= 7 else 'Middle'


def macro():
    d = load(os.path.join(PRO, 'macro', 'data', 'latest.json'))
    t = text('macro')
    pt = t.get('panel') or {}
    panel = []
    for p in d.get('panel', []):
        k = p['key']
        panel.append(dict(key=k, name=ASSET.get(k, k), score=p.get('score'), stance=stance(k, p.get('score', 0)), tone=p.get('tone'),
                          daily=p.get('hist', []), weekly=p.get('weekly', []),
                          why=en_text(pt, k, 'why'), turn=en_text(pt, k, 'turn')))
    c = d.get('cycle') or {}
    q = d.get('quad') or {}
    f = d.get('fed') or {}
    st = load(os.path.join(PRO, 'stress', 'data', 'latest.json'), {}) or {}
    S = st.get('summary') or {}
    out = dict(board='macro', asof=d.get('asof'), panel=panel,
               cycle=dict(reading=c.get('reading'), label=cycle_label(c.get('reading') or 5), asof=c.get('asof'),
                          feature=en_text(t, 'cycle', 'feature'), turn=en_text(t, 'cycle', 'turn')),
               quad=dict(month=q.get('month'), code=q.get('code'), name=QUAD.get(q.get('code'), (None,))[0], g_up=q.get('g_up'), i_up=q.get('i_up'),
                         cells=[dict(code=x[0], name=QUAD.get(x[0], (None, None))[0], tail=QUAD.get(x[0], (None, None))[1]) for x in q.get('cells', [])],
                         signals=[dict(name=QUAD_SIG.get(s[0]), dir=DIR.get(s[1])) for s in q.get('sig', [])],
                         note=en_text(t, 'quad_note')),
               fed=dict(range=f.get('range'), next=f.get('next'), asof=f.get('asof'),
                        path=[dict(date=x[0], prob=x[1], cum=x[2]) for x in f.get('path', [])], read=en_text(t, 'fed_read')),
               stress=dict(avg=S.get('avg'), level=level(S.get('avg', 0), STRESS_LEVEL) if S else None, asof=st.get('asof'), chg5=S.get('chg5'),
                           groups=[dict(key=g['key'], name=STRESS_GROUP.get(g['key']), avg=g.get('avg')) for g in st.get('groups', [])]),
               watch=[dict(date=w[0], event=w[1]) for w in (t.get('watch') or []) if isinstance(w, list) and len(w) == 2 and not CJK.search(w[1])],
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), text_asof=t.get('asof'))
    return out


# ---------------------------------------------------------------- fed
CITY = {'克利夫兰': 'Cleveland', '圣路易斯': 'St. Louis', '堪萨斯城': 'Kansas City', '旧金山': 'San Francisco', '明尼阿波利斯': 'Minneapolis',
        '波士顿': 'Boston', '纽约': 'New York', '芝加哥': 'Chicago', '费城': 'Philadelphia', '达拉斯': 'Dallas', '里士满': 'Richmond', '亚特兰大': 'Atlanta'}
ROLE = {'主席': 'Chair', '副主席': 'Vice Chair', '监管副主席': 'Vice Chair for Supervision', '理事': 'Governor', '理事（3 月前为主席）': 'Governor (Chair until March)'}
SPEECH_TYPE = {'讲话': 'Speech', '采访': 'Interview', '记者会': 'Press conference', '社交媒体': 'Social media', '反对票': 'Dissent', '反对票声明': 'Dissent statement'}
BEIGE = {'整体活动': 'Overall activity', '消费': 'Consumer spending', '就业': 'Employment', '工资': 'Wages', '物价': 'Prices', '展望': 'Outlook'}
FED_LEVEL = [(0, 40, 'Dovish lean'), (40, 60, 'Neutral'), (60, 101, 'Hawkish lean')]


def role_en(r):
    r = r or ''
    if r in ROLE:
        return ROLE[r]
    m = re.match(r'^(.+?)联储(临时)?主席(、FOMC 副主席)?$', r)
    if m and m.group(1) in CITY:
        return '%sPresident, %s Fed%s' % ('Interim ' if m.group(2) else '', CITY[m.group(1)], '; FOMC Vice Chair' if m.group(3) else '')
    m = re.match(r'^(.+?)联储$', r)
    if m and m.group(1) in CITY:
        return '%s Fed' % CITY[m.group(1)]
    return None


def action_en(a):
    a = a or ''
    m = re.match(r'^(加息|降息) ?(\d+) ?bp', a)
    if m:
        return '%s %sbp' % ('Hike' if m.group(1) == '加息' else 'Cut', m.group(2))
    if a.startswith('维持'):
        return 'Hold'
    return None


def vote_en(v):
    m = re.search(r'(\d+) ?比 ?(\d+)', v or '')
    return '%s–%s' % (m.group(1), m.group(2)) if m else None


def fed():
    d = load(os.path.join(PRO, 'fed', 'data', 'latest.json'))
    t = text('fed')
    I = d['index']
    P = d.get('policy') or {}
    la = P.get('last_action') or ''
    people_t = t.get('people') or {}
    people = [dict(name=p['name'], role=role_en(p.get('role')), v26=p.get('v26'), v27=p.get('v27'), score=p.get('score'), date=p.get('date'),
                   url=p.get('url'), stale=p.get('stale'), gist=en_text(people_t, p['name'])) for p in d.get('people', [])]
    sp_t = t.get('speech') or {}
    speech = []
    for x in d.get('speech', []):
        date, name, inst, voter, score, typ, _g, url = (x + [None] * 8)[:8]
        speech.append(dict(date=date, name=name, role=role_en(inst), voter=voter, score=score, type=SPEECH_TYPE.get(typ), url=url,
                           gist=en_text(sp_t, '%s|%s' % (date, name))))
    meet_t = t.get('meetings') or {}
    meet = [dict(date=m['date'], decision=action_en(m.get('decision')), range=m.get('range'), vote=vote_en(m.get('vote')),
                 dissent=None if m.get('dissent') in (None, '无') else en_text(meet_t, m['date'], 'dissent'),
                 gist=en_text(meet_t, m['date'], 'gist')) for m in d.get('meet', [])]
    bg = d.get('beige') or {}
    bt = (t.get('beige') or {})
    beige = dict(date=bg.get('date'), url=bg.get('url'), current=bt.get('date') == bg.get('date'),
                 rows=[dict(name=BEIGE.get(r[0]), tone=r[1], text=en_text(bt.get('rows') or {}, BEIGE.get(r[0], '')) if bt.get('date') == bg.get('date') else None) for r in bg.get('rows', [])])
    v = I['value']
    out = dict(board='fed', asof=d.get('updated'), asof_market=d.get('asof_market'), asof_speech=d.get('asof_speech'),
               policy=dict(range=P.get('range'), effr=P.get('effr'), chair=P.get('chair'), last_meeting=P.get('last_meeting'),
                           last_action=action_en(la), last_vote=vote_en(la), next_meeting=P.get('next_meeting')),
               index=dict(value=v, level=level(v, FED_LEVEL), lo=I.get('lo'), hi=I.get('hi'), n=I.get('n'), prev30=I.get('prev30'), chg30=I.get('chg30'), date=I.get('date')),
               hist=d.get('hist', []), cycles=d.get('cycles', []),
               fomc=[dict(date=f[0], action=action_en(f[1]), upper=f[2]) for f in d.get('fomc', [])],
               people=people, tally26=d.get('tally26'), tally27=d.get('tally27'), speech=speech,
               path=d.get('path', []), fut=d.get('fut', []), meet=meet, beige=beige,
               watch=[dict(date=w[0], event=w[1]) for w in (t.get('watch') or []) if isinstance(w, list) and len(w) == 2 and not CJK.search(w[1])],
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), pricing=en_text(t, 'pricing'), text_asof=t.get('asof'))
    return out


# ---------------------------------------------------------------- labor
LAB_BAND = {'过热': 'Overheating', '偏热': 'Running hot', '温和': 'Balanced', '偏冷': 'Cooling', '过冷': 'Cold'}
LAB_PILLAR = {'jobs': 'Job growth', 'front': 'Jobless claims', 'flow': 'Openings and turnover', 'wage': 'Wages'}
LAB_ITEM = {'nfp_3m': ('Payrolls, 3-month avg', 'K'), 'sahm': ('Sahm rule, real time', ''), 'epop': ('Employment rate, ages 25–54', '%'),
            'icsa_4w': ('Initial claims, 4-week avg', 'K'), 'ccsa': ('Continuing claims', 'K'), 'vu': ('Job openings per unemployed', 'x'),
            'quits': ('Quits rate', '%'), 'hires': ('Hires rate', '%'), 'atl_wage': ('Atlanta Fed wage tracker', '%'),
            'ahe_yoy': ('Average hourly earnings, y/y', '%'), 'eci_yoy': ('Employment cost index, y/y', '%')}
LAB_TILE = {'nfp': 'Payrolls, monthly change', 'ur': 'Unemployment rate', 'sahm': 'Sahm rule, real time', 'icsa': 'Initial claims, 4-week avg',
            'ccsa': 'Continuing claims', 'vu': 'Job openings per unemployed'}
LAB_ALT = [('Conference Board', 'Conference Board labor differential (jobs plentiful minus hard to get)', 'pp'),
           ('NFIB 难以填补', 'NFIB: share of firms with hard-to-fill openings', '%'),
           ('NFIB 未来三个月', 'NFIB: hiring plans, next 3 months (net)', '%'),
           ('Challenger', 'Challenger announced job cuts', ''),
           ('Revelio', 'Revelio Labs private payroll estimate', 'K'),
           ('Chicago Fed', 'Chicago Fed real-time unemployment forecast', '%')]


def lab_val(unit, v):
    if v is None:
        return v, unit
    if unit == '万人':
        return v * 10, 'K'
    if unit == '千人':
        return v, 'K'
    if unit == '倍':
        return v, 'x'
    if unit == '百分点':
        return v, 'pp'
    if unit == '人':
        return v, ''
    return v, unit


def labor():
    d = load(os.path.join(PRO, 'labor', 'data', 'latest.json'))
    t = text('labor')
    I = d['index']
    pillars = []
    for p in d.get('pillars', []):
        items = []
        for i in p.get('items', []):
            name, unit = LAB_ITEM.get(i['key'], (None, None))
            v, _u = lab_val(i.get('unit'), i.get('value'))
            items.append(dict(key=i['key'], name=name, unit=unit, value=v, score=i.get('score'), period=i.get('period')))
        pillars.append(dict(key=p['key'], name=LAB_PILLAR.get(p['key']), score=p.get('score'), items=items))
    tiles = []
    for x in d.get('tiles', []):
        v, u = lab_val(x.get('unit'), x.get('value'))
        s = x.get('sub') or ''
        sub = None
        k = x['k']
        if k == 'nfp':
            m = re.search(r'([+\-−]?[\d.]+)', s); sub = '3-month avg %sK' % m.group(1) if m else None
        elif k == 'ur':
            m = re.search(r'([+\-−]?[\d.]+)$', s); sub = '%s pp vs prior month' % m.group(1).replace('-', '−') if m else None
        elif k == 'sahm':
            sub = '0.50 signals recession'
        elif k in ('icsa', 'ccsa'):
            m = re.search(r'([+\-−]?[\d.]+%)', s); sub = '%s above 52-week low' % m.group(1) if m else None
        elif k == 'vu':
            sub = '1.0 = supply and demand roughly balanced'
        tiles.append(dict(k=k, label=LAB_TILE.get(k), value=v, unit=u, sub=sub, period=x.get('period')))
    alt = []
    for a in d.get('alt', []):
        lab = next((n for key, n, _ in LAB_ALT if key in (a.get('label') or '')), None)
        v, u = lab_val(a.get('unit'), a.get('value'))
        pv, _ = lab_val(a.get('unit'), a.get('prev'))
        alt.append(dict(label=lab, value=v, prev=pv, unit=u, period=a.get('period'), tone=a.get('tone')))
    tt = t.get('turns') or {}
    turns = [dict(key=x['key'], name=LAB_PILLAR.get(x['key']), cold=en_text(tt, x['key'], 'cold'), hot=en_text(tt, x['key'], 'hot')) for x in d.get('turns', [])]
    nn = d.get('next_nfp') or {}
    v = I['value']
    out = dict(board='labor', asof=d.get('updated'), asof_week=d.get('asof_week'), asof_month=d.get('asof_month'), asof_jolts=d.get('asof_jolts'),
               index=dict(value=v, level=LAB_BAND.get(I.get('band')) or level(v, [(-101, -50, 'Cold'), (-50, -20, 'Cooling'), (-20, 20, 'Balanced'), (20, 50, 'Running hot'), (50, 101, 'Overheating')]),
                          prev=(I.get('prev') or {}).get('value'), prev_date=(I.get('prev') or {}).get('date'), chg_3m=I.get('chg_3m')),
               pillars=pillars, tiles=tiles, alt=alt, hist=d.get('hist', []), nfp=d.get('nfp', []), ur=d.get('ur', []), turns=turns,
               next_nfp=dict(value=nn.get('value'), unit='K', note=en_text(t, 'next_nfp')),
               watch=[dict(date=w[0], event=w[1]) for w in (t.get('watch') or []) if isinstance(w, list) and len(w) == 2 and not CJK.search(w[1])],
               headline=en_text(t, 'headline'), take=en_text(t, 'take'), text_asof=t.get('asof'))
    return out


BOARDS = {'macro': macro, 'stress': stress, 'liquidity': liquidity, 'inflation': inflation, 'fed': fed, 'labor': labor}


def main():
    ok = True
    for k, fn in BOARDS.items():
        try:
            o = clean(fn())
            dd = os.path.join(APP, k, 'data')
            os.makedirs(dd, exist_ok=True)
            json.dump(o, open(os.path.join(dd, 'latest.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        except Exception as e:
            ok = False
            print('WARN(en-pro): %s not rebuilt: %r' % (k, e))
    missing = []
    for k in BOARDS:
        d = load(os.path.join(APP, k, 'data', 'latest.json'), {}) or {}
        if not d.get('take'):
            missing.append(k)
    print('en-pro: %d boards built%s' % (len(BOARDS), ('; English commentary pending for ' + ', '.join(missing)) if missing else ''))
    return ok


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
