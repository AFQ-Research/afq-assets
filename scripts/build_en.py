"""AFQ 投研看板英文版（site/en/），由全景版生成。build_tiers.main() 结束时自动调用；也可单独运行：python3 scripts/build_en.py

2026-12-13 第一批（不需要改定时任务的页面）：跨资产（含压力）、通胀、流动性（指数、读数、走势；不放美联储与财政部条目）、读数公开记录、首页。
做法：
- 页面：取 site/<看板>/index.html（全景版，已生成好），去掉含中文的 CSS/JS 注释，按 scripts/en/<看板>.tsv 和 scripts/en/common.tsv
  逐条整句替换（左列中文原文，右列英文；按原文长度从长到短替换）；顶栏、页脚、订阅条换成英文版自己的。
- 数据：en_<看板>() 用全景版数据里的数字重新组句，固定词查 TERMS。
- 检查：生成的页面和数据里只要还有一个中文字，就打印位置、不覆盖旧的英文文件，并以 WARN(en) 开头报告（不用 STOP，免得各更新任务误停）（中文版照常发布）。
  中文页面文字改了、字典没跟上时，会在这里暴露，不会带着中文上线。
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
EN = os.path.join(SITE, 'en')
DICT = os.path.join(ROOT, 'scripts', 'en')
CJK = re.compile(r'[　-〿㐀-鿿＀-￯]')
PAGES = [('macro', 'Cross-Asset'), ('liquidity', 'Liquidity'), ('inflation', 'Inflation'), ('record', 'Record')]

TERMS = {
    # 档位与方向
    '偏多': 'Bullish', '偏空': 'Bearish', '中性': 'Neutral', '风险偏高': 'Risk elevated', '风险偏低': 'Risk low',
    '升温': 'Heating', '偏升温': 'Warming', '平稳': 'Stable', '偏降温': 'Cooling', '降温': 'Cooling fast',
    '宽松': 'Loose', '偏松': 'Easy', '偏紧': 'Tight', '紧张': 'Stressed',
    '偏鹰': 'Hawkish', '偏鸽': 'Dovish', '温和': 'Mild', '偏热': 'Hot', '偏冷': 'Cool', '过热': 'Overheating', '降温中': 'Cooling',
    '偏防守': 'Defensive', '防守': 'Defensive', '偏进攻': 'Offensive', '进攻': 'Offensive', '中性偏防守': 'Neutral-defensive', '中性偏进攻': 'Neutral-offensive',
    '高': 'High', '偏高': 'Elevated', '较高': 'Elevated', '中等': 'Moderate', '偏低': 'Low', '低': 'Low', '极高': 'Extreme',
    # 资产与分组
    '股票': 'Equities', '债券': 'Bonds', '大宗商品': 'Commodities', '商品': 'Commodities', '美元': 'US dollar',
    '信用': 'Credit', '波动与相关性': 'Volatility & correlation', '趋势与广度': 'Trend & breadth', '周期与宏观': 'Cycle & macro',
    '增长上行、通胀下行': 'Growth up, inflation down', '增长上行、通胀上行': 'Growth up, inflation up',
    '增长下行、通胀下行': 'Growth down, inflation down', '增长下行、通胀上行': 'Growth down, inflation up',
    '增长↑ 通胀↓': 'Growth ↑ Inflation ↓', '增长↑ 通胀↑': 'Growth ↑ Inflation ↑', '增长↓ 通胀↓': 'Growth ↓ Inflation ↓', '增长↓ 通胀↑': 'Growth ↓ Inflation ↑',
    '股票、信用债': 'Equities, credit', '商品、通胀保值债': 'Commodities, TIPS', '长期国债': 'Long Treasuries', '黄金、商品': 'Gold, commodities',
    # 通胀页
    '实际通胀': 'Realized inflation', '粘性部分': 'Sticky parts', '通胀预期': 'Expectations', '成本端': 'Costs',
    '离 2% 目标多远': 'distance from 2%', '降得慢的那部分': 'the slow-to-fall part', '家庭和市场怎么想': 'households and markets', '工资和上游价格': 'wages and upstream prices',
    '核心 PCE 同比': 'Core PCE y/y', '核心 CPI 同比': 'Core CPI y/y', 'CPI 同比': 'CPI y/y', 'PCE 同比': 'PCE y/y',
    '住房 CPI 同比': 'Shelter CPI y/y', '核心服务除住房 同比': 'Supercore services y/y', '粘性价格 CPI 同比': 'Sticky-price CPI y/y',
    '消费者 1 年期预期': 'Consumer 1-yr expectation', '5 年后 5 年通胀预期': '5y5y forward inflation', '10 年期盈亏平衡通胀率': '10-yr breakeven',
    '1 年期预期（模型）': '1-yr expectation (model)', '工资增长追踪': 'Wage growth tracker', 'PPI 最终需求 同比': 'PPI final demand y/y', 'WTI 原油': 'WTI crude',
    '含食品和能源': 'incl. food & energy', '国债市场隐含': 'implied by Treasuries', '克利夫兰联储': 'Cleveland Fed',
    '亚特兰大联储，剔除食品能源': 'Atlanta Fed, ex food & energy', '亚特兰大联储，3 个月移动平均': 'Atlanta Fed, 3-mo moving avg',
    # 流动性页
    '准备金 + 逆回购': 'Reserves + RRP', '较 4 周前': 'vs 4 weeks ago', '财政部账户（TGA）': 'Treasury General Account', 'SOFR − IORB': 'SOFR − IORB',
    '常备回购用量': 'Standing repo usage', '美联储总资产': 'Fed total assets',
    '逆回购高峰（2022 年底）超过 2 万亿，现已用尽': 'RRP peaked above $2T in late 2022; now drained',
}
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def t(s):
    return TERMS.get(s, s)


def sg(v, d=0):
    return ('+' if v > 0 else '−' if v < 0 else '') + ('%.*f' % (d, abs(v)))


def money(s):
    """中文金额 → 英文：'2.99 万亿' → '$2.99T'；'+318 亿' → '+$31.8B'；'2.8 亿' → '$0.28B'。"""
    def yi(m):
        sign, num = m.group(1) or '', float(m.group(2).replace(',', ''))
        b = num / 10
        txt = ('%.2f' % b if b < 1 else '%.1f' % b if b < 100 else '%.0f' % b).rstrip('0').rstrip('.') if b < 100 else '%.0f' % b
        return '%s$%sB' % (sign, txt)
    s = re.sub(r'([+−-]?)([\d.,]+) ?万亿(?:美元)?', lambda m: '%s$%sT' % (m.group(1) or '', m.group(2)), s)
    s = re.sub(r'([+−-]?)([\d.,]+) ?亿(?:美元)?', yi, s)
    return s


def mdate(d):
    """'2026-11-30' → 'Nov 30'；'11/30' → 'Nov 30'。"""
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', d or '')
    if m:
        return '%s %d' % (MON[int(m.group(2)) - 1], int(m.group(3)))
    return d


# ---------------- 数据 ----------------
def en_macro(d):
    o = json.loads(json.dumps(d))
    for p in o.get('panel', []):
        p['name'], p['stance'] = t(p['name']), t(p['stance'])
    q = o.get('quad')
    if q:
        q['quadrant'] = t(q['quadrant'])
        q['cells'] = [[c[0], t(c[1]), t(c[2])] for c in q['cells']]
    c = o.get('cycle')
    if c:
        c['posture'] = t(c['posture'])
        r = c.get('reading')
        c['label'] = TERMS.get(c.get('label'), 'Greed side' if r >= 7 else 'Fear side' if r <= 4 else 'Middle')
    s = o.get('stress')
    if s:
        s['level'] = t(s['level'])
        for g in s.get('groups', []):
            g['name'] = t(g['name'])
    more = []
    try:
        L = json.load(open(os.path.join(SITE, 'liquidity', 'data', 'latest.json')))['index']; v = L['value']
        more.append(dict(label='AFQ Liquidity Index', value=sg(v), sub=t(L['level']), href='/en/liquidity/',
                         color='#d27a5c' if v <= -20 else '#7f9cb5' if v >= 20 else '#b8b0a0'))
    except Exception:
        pass
    try:
        I = json.load(open(os.path.join(SITE, 'inflation', 'data', 'latest.json')))['index']; v = I['value']
        more.append(dict(label='Inflation Direction', value=sg(v), sub=t(I['level']), href='/en/inflation/',
                         color='#d27a5c' if v >= 20 else '#7f9cb5' if v <= -20 else '#b8b0a0'))
    except Exception:
        pass
    o['more'] = more
    return o


def en_liquidity(d):
    o = {k: d[k] for k in ('built', 'asof', 'asof_week', 'asof_day', 'iorb', 'hist') if k in d}
    I = d['index']
    o['index'] = dict(value=I['value'], level=t(I['level']))
    o['tiles'] = []
    for x in d['tiles']:
        y = dict(x, label=t(x['label']), sub=money(t(x.get('sub', ''))))
        if x['unit'] == '万亿美元':
            y['unit'] = '$T'
        elif x['unit'] == '亿美元':
            v = x['value'].replace('+', '').replace('−', '-').replace(',', '')
            try:
                b = float(v) / 10
                y['value'] = ('+' if x['value'].startswith('+') else '−' if b < 0 else '') + (('%.3f' if abs(b) < 0.1 else '%.2f' if abs(b) < 10 else '%.1f') % abs(b))
            except ValueError:
                pass
            y['unit'] = '$B'
        s = y['sub']
        s = re.sub(r'^准备金 (\$[\d.]+T)，逆回购 (\$[\d.]+B)$', r'Reserves \1, RRP \2', s)
        s = re.sub(r'^较 4 周前 ', 'vs 4 wks ago ', s)
        s = re.sub(r'^5 日均 ', '5-day avg ', s)
        s = re.sub(r'^近 20 日最高 (\S+)（(\d+)/(\d+)）$', lambda m: '20-day high %s (%s %d)' % (m.group(1), MON[int(m.group(2)) - 1], int(m.group(3))), s)
        y['sub'] = s
        o['tiles'].append(y)
    res = next((x for x in o['tiles'] if x['k'] == 'res'), None)
    chg = next((x for x in o['tiles'] if x['k'] == 'rrp'), None)
    o['headline'] = 'AFQ Liquidity Index %s %s: reserves + RRP %s%s' % (
        sg(I['value']), t(I['level']), '$' + res['value'] + 'T' if res else '', ', %s$%sB vs 4 weeks ago' % (chg['value'][0] if chg['value'][0] in '+−' else '', chg['value'].lstrip('+−')) if chg else '')
    return o


def en_inflation(d):
    o = {k: d[k] for k in ('built', 'asof', 'asof_m', 'target', 'gap') if k in d}
    I = d['index']
    o['index'] = dict(value=I['value'], level=t(I['level']))
    gs = []
    for g in d['groups']:
        tiles = []
        for x in g['tiles']:
            s = x.get('sub', '')
            s = re.sub(r'^3 个月年化 ([\d.]+)%$', r'3-mo annualized \1%', s)
            s = re.sub(r'^3 年期 ([\d.]+)%，较上月 (\S+)$', r'3-yr \1%, \2 m/m', s)
            s = re.sub(r'^3 年期 ([\d.]+)%$', r'3-yr \1%', s)
            s = re.sub(r'^6 个月变化 (\S+)$', r'6-mo change \1', s)
            s = re.sub(r'^月均同比 (\S+)$', r'monthly avg \1 y/y', s)
            tiles.append(dict(x, label=t(x['label']), sub=t(s), unit='$' if x['unit'] == '美元' else x['unit']))
        gs.append(dict(key=g['key'], name=t(g['name']), note=t(g['note']), tiles=tiles))
    o['groups'] = gs
    cal = []
    for c in d.get('cal', []):
        m = re.match(r'(\d+) 月 (CPI|PPI|PCE)', c['event'])
        ev = '%s %s' % (MON[int(m.group(1)) - 1], m.group(2)) if m else c['event']
        cal.append(dict(c, event=ev))
    o['cal'] = cal
    pce = d['groups'][0]['tiles'][0]['value']
    o['headline'] = 'AFQ Inflation Direction Index %s %s: core PCE %s%% y/y, %s pp %s the 2%% target' % (
        sg(I['value']), t(I['level']), pce, '%.2f' % abs(d['gap']), 'above' if d['gap'] >= 0 else 'below')
    return o


def en_record(d):
    o = json.loads(json.dumps(d))
    o['note'] = 'Rows for 2026-11-20 to 12-04 were backfilled: cross-asset scores are the closing scores recorded that day; stress averages were recomputed afterwards with the same method.'
    return o


DATA = {'macro': en_macro, 'liquidity': en_liquidity, 'inflation': en_inflation, 'record': en_record}


# ---------------- 页面 ----------------
def load_tsv(name):
    p = os.path.join(DICT, name + '.tsv')
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding='utf-8'):
            ln = ln.rstrip('\n')
            if not ln or ln.startswith('#') or '\t' not in ln:
                continue
            a, b = ln.split('\t', 1)
            out.append((a.replace('\\n', '\n'), b.replace('\\n', '\n')))
    return out


NAV = '<nav>%s<a class="lang" href="%s">中文</a></nav>'
LANG_LABEL = '中文'


def nav_en(active, zh):
    links = ''.join('<a%s href="/en/%s/">%s</a>' % (' class="on"' if k == active else '', k, n) for k, n in PAGES)
    return '<nav>%s<a class="lang" href="%s">&#20013;&#25991;</a></nav>' % (links, zh)  # “中文”用实体写，过中文检查


FOOT = ('<footer class="g1f"><div class="wm"><b>AFQ Research</b><span>DASHBOARD</span></div>'
        '<span class="fr">Framework observations, not investment advice · Data: public market data and official statistics · afqresearch.com</span></footer>')


def page(k):
    src = open(os.path.join(SITE, k, 'index.html'), encoding='utf-8').read()
    s = re.sub(r'/\*[^*]*?[㐀-鿿][\s\S]*?\*/', '', src)                       # 含中文的 CSS/JS 块注释
    s = re.sub(r'\n[ \t]*//[^\n]*[㐀-鿿][^\n]*', '', s)                        # 含中文的 JS 行注释
    s = s.replace('<html lang="zh-CN"', '<html lang="en"', 1)
    s = re.sub(r'<nav>.*?</nav>', lambda m: nav_en(k, '/%s/' % k), s, count=1, flags=re.S)
    s = re.sub(r'<a class="logo" href="/">.*?</a>', '<a class="logo" href="/en/"><b>AFQ Research</b><span>DASHBOARD</span></a>', s, count=1, flags=re.S)
    s = re.sub(r'\s*<a class="cta" href="https://newsletter[^"]*"[^>]*>[^<]*</a>', '', s)  # 英文版不放周报按钮（2026-12-13 Grant）
    s = re.sub(r'\s*<div class="subs">.*?</div></div>', '', s, count=1, flags=re.S)
    s = re.sub(r'<div class="subs">.*?</a></div>', '', s, count=1, flags=re.S)
    s = re.sub(r'<footer[^>]*>.*?</footer>', FOOT, s, count=1, flags=re.S)
    s = re.sub(r'<p class="kicker"><span class="ed">.*?</span>', '<p class="kicker">', s, count=1, flags=re.S)
    if k == 'liquidity':  # 美联储与财政部的事实条目由定时任务用中文写，英文版暂不放（2026-12-13）
        a = s.find('<div class="khead"><span class="idx">02</span>'); b = s.find('<div class="khead"><span class="idx">03</span>')
        if a > 0 and b > a:
            s = s[:a] + s[b:].replace('<span class="idx">03</span>', '<span class="idx">02</span>', 1)
    s = s.replace("match(/^(.*?)(：.*)$/)", "match(/^(.*?)(: .*)$/)")
    pairs = load_tsv(k) + load_tsv('common')
    for a, b in sorted(pairs, key=lambda x: -len(x[0])):
        s = s.replace(a, b)
    s = s.replace('</style>', '.mast nav a.lang{margin-left:8px;padding-left:14px;border-left:1px solid var(--gold-faint);color:var(--ink-3)}\n</style>', 1)
    return s


def cjk_left(text):
    return sorted(set(m.group(0) for m in re.finditer('[^\x00-\x7f]*[\u3000-\u303f\u3400-\u9fff\uff00-\uffef][^\x00-\x7f]*', text)))


def main():
    bad = {}
    out = {}
    for k, _ in PAGES:
        try:
            html = page(k)
            data = json.dumps(DATA[k](json.load(open(os.path.join(SITE, k, 'data', 'latest.json')))), ensure_ascii=False, separators=(',', ':'))
        except Exception as e:
            bad[k] = ['exception: %s' % e]; continue
        left = cjk_left(html) + cjk_left(data)
        if left:
            bad[k] = left
        else:
            out[k] = (html, data)
    hub_src = os.path.join(DICT, 'hub.html')
    if os.path.exists(hub_src):
        h = open(hub_src, encoding='utf-8').read()
        if cjk_left(h):
            bad['hub'] = cjk_left(h)
        else:
            out['hub'] = (h, None)
    for k, (html, data) in out.items():
        d = EN if k == 'hub' else os.path.join(EN, k)
        os.makedirs(os.path.join(d, 'data') if data else d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(html)
        if data:
            open(os.path.join(d, 'data', 'latest.json'), 'w', encoding='utf-8').write(data)
    site_ok = build_site()
    if bad:
        print('WARN(en): 英文版有中文未替换，这几页保留上一版：')
        for k, v in bad.items():
            print('  [%s] %d 处：%s' % (k, len(v), ' | '.join(x[:60] for x in v[:40])))
        return False
    print('en: 英文版 %d 页已生成' % len(out))
    return site_ok


def build_site():
    """英文网站 afqresearch.com/en/（公开页 site/en-site/、登录后看板 site/en-app/）跟着英文数据一起更新。出错只报 WARN，不影响中文版。"""
    try:
        import build_en_site
        build_en_site.main()
        return True
    except Exception as e:
        print('WARN(en-site): 英文网站未更新：%s' % e)
        return False


if __name__ == '__main__':
    ok = main()
    sys.exit(0 if ok else 1)
