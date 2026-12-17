"""AFQ Research English website (afqresearch.com/en/), public pages → site/en-site/, signed-in monitors → site/en-app/.

Runs after build_en.py (which writes the translated monitors and English data to site/en/). build_en.main() calls this at the end,
so every update task refreshes the website too. Can also be run alone: python3 scripts/build_en_site.py

Inputs
- site/en-app/<board>/data/latest.json  English Pro data (build_en_pro.py) for the public readings (only headline numbers are baked into public pages;
  public pages never fetch the full data).
- content/en/charts.json            charts published on X (newest first); images in site/en-site/charts/img/.
- site/en/<board>/index.html       translated monitors → re-skinned in paper colors → site/en-app/<board>/ (sign-in required).

Design: "AFQ Research website design guidelines" (Claude Doc, 2026-12-15). Tokens and components in site/en-site/assets/en.css.
Rules kept here: red only for judgments; no buy/sell language; footer line on every page; no options-positioning or SPX timing content.
"""
import html, json, os, re, sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')
EN = os.path.join(SITE, 'en')
OUT = os.path.join(SITE, 'en-site')
APP = os.path.join(SITE, 'en-app')
CHARTS = os.path.join(ROOT, 'content', 'en', 'charts.json')
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
E = html.escape


def d_long(s):
    m = re.match(r'(\d{4})-(\d\d)-(\d\d)', s or '')
    return '%s %d, %s' % (MON[int(m.group(2)) - 1], int(m.group(3)), m.group(1)) if m else (s or '')


def sg(v, d=0):
    return ('+' if v > 0 else '−' if v < 0 else '') + ('%.*f' % (d, abs(v)))


def load(board):
    try:
        if board == 'record':   # numbers only; the note is replaced below
            d = json.load(open(os.path.join(SITE, 'record', 'data', 'latest.json'), encoding='utf-8'))
            d['note'] = 'Rows for Nov 20 to Dec 4, 2026 were backfilled: asset scores are the closing scores recorded that day; stress was recomputed afterwards with the same method.'
            return d
        return json.load(open(os.path.join(APP, board, 'data', 'latest.json'), encoding='utf-8'))
    except Exception:
        return None


def charts():
    try:
        return json.load(open(CHARTS, encoding='utf-8'))
    except Exception:
        return []


# ---------------------------------------------------------------- shell
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' fill='%23111a2c'/%3E"
           "%3Ctext x='32' y='41' font-size='24' text-anchor='middle' font-weight='800' fill='%23fbfaf7' font-family='Inter,Arial,sans-serif'%3EAFQ%3C/text%3E%3C/svg%3E")


def head(title, desc, path, og=None):
    url = 'https://afqresearch.com' + path
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}">
{f'<meta property="og:image" content="{E(og)}"><meta name="twitter:card" content="summary_large_image">' if og else '<meta name="twitter:card" content="summary">'}
<link rel="icon" href="{FAVICON}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700;800&family=Newsreader:ital,opsz,wght@1,6..72,600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/en/assets/en.css">
</head>
<body>
'''


def nav(active, has_charts):
    items = []
    if has_charts:
        items.append(('charts', '/en/charts/', 'Charts', ''))
    items += [('dashboards', '/en/dashboards/', 'Dashboards', ''), ('pro', '/en/pro/', 'Pro', ''), ('about', '/en/about/', 'About', 'hide-sm')]
    links = ''.join(f'<a class="{c}{" on" if k == active else ""}" href="{h}">{n}</a>' for k, h, n, c in items)
    return f'''<header class="nav"><div class="wrap">
<a class="wordmark" href="/en/">AFQ RESEARCH</a>
<nav aria-label="Main">{links}<a class="signin" id="signin" href="/en/login/">Sign in</a></nav>
</div></header>
'''


PROBAND = '''<section class="deep proband"><div class="wrap">
<div><p class="kicker" style="color:#e0a090">AFQ Pro</p><h2>Every monitor, in full.</h2>
<p>The public pages show one reading from each monitor. AFQ Pro opens the whole page: every component, the history behind each index, and the conditions that would change the reading.</p>
<a class="btn" href="/en/pro/">What's in Pro</a></div>
<ul><li>The take on every monitor, in plain English</li><li>Cross-asset signals with the reasoning behind each score</li><li>All sixteen stress indicators</li><li>Liquidity and inflation inputs, nowcasts and history</li><li>What would change each reading</li></ul>
</div></section>
'''


def foot():
    return '''<footer class="deep foot"><div class="wrap">
<a class="wordmark" href="/en/">AFQ RESEARCH</a>
<nav aria-label="Footer"><a href="/en/about/">About</a><a href="/en/disclaimer/">Disclaimer</a><a href="/en/terms/">Terms</a><a href="/en/privacy/">Privacy</a></nav>
<p class="line">Research by Grant Jiao, CFA. Views my own, not investment advice. <a href="/en/disclaimer/">Disclaimer</a></p>
</div></footer>
<script>
/* signed-in readers see "Dashboards" instead of "Sign in" (flag cookie set at sign-in; the session itself is HttpOnly) */
if(/(?:^|;\\s*)afq_in=1/.test(document.cookie)){var a=document.getElementById('signin');if(a){a.textContent='My dashboards';a.href='/en/app/';}}
</script>
</body>
</html>
'''


def page(path, title, desc, active, body, has_charts, og=None, proband=False):
    s = head(title, desc, '/en' + path, og) + nav(active, has_charts) + '<main>\n' + body + '\n</main>\n'
    if proband:
        s += PROBAND
    s += foot()
    out = os.path.join(OUT, path.strip('/'), 'index.html') if path.strip('/') else os.path.join(OUT, 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(s)


def locked(title, note, rows=5):
    fake = ['Component A', 'Component B', 'Component C', 'Component D', 'Component E', 'Component F', 'Component G']
    vals = [('+12', '0.84', '62%'), ('−7', '1.12', '48%'), ('+3', '0.95', '55%'), ('−18', '1.40', '31%'), ('+9', '0.77', '70%'), ('−2', '1.02', '51%'), ('+5', '0.88', '59%')]
    rws = ''.join(f'<div><span>{fake[i]}</span><span>{vals[i][0]}</span><span>{vals[i][1]}</span><span>{vals[i][2]}</span></div>' for i in range(rows))
    return f'''<div class="locked" aria-label="Locked: {E(title)}">
<div class="fake" aria-hidden="true">{rws}</div>
<div class="over"><strong>{E(title)} <span class="pro-mark">Pro</span></strong><span>{E(note)}</span>
<div class="row"><a class="btn" href="/en/login/">Sign in</a><a class="btn2" href="/en/pro/">What's in Pro</a></div></div>
</div>'''


def margin(blocks):
    out = []
    for h, inner in blocks:
        out.append(f'<div><h4>{E(h)}</h4>{inner}</div>')
    return '<aside class="margin">' + ''.join(out) + '</aside>'


# ---------------------------------------------------------------- readings
def readings():
    """Headline numbers for the public pages. Each entry: board, title, kicker, value text, level, as-of, blurb, h1."""
    R = {}
    L = load('liquidity')
    if L:
        v = L['index']['value']
        R['liquidity'] = dict(title='AFQ Liquidity Monitor', short='Liquidity', v=sg(v), lv=L['index']['level'], asof=L.get('asof'),
                              blurb='Reserves, repo rates and standing repo usage in one index, from −100 (tightest) to +100.',
                              h1='Liquidity is %s.' % L['index']['level'].lower(), raw=L)
    I = load('inflation')
    if I:
        v = I['index']['value']
        R['inflation'] = dict(title='AFQ Inflation Monitor', short='Inflation direction', v=sg(v), lv=I['index']['level'], asof=I.get('asof'),
                              blurb='Where inflation is heading over the next three to six months, from −100 to +100.',
                              h1='Inflation is %s.' % I['index']['level'].lower(), raw=I)
    M = load('macro')
    if M and (M.get('stress') or {}).get('avg') is not None:
        s = M['stress']
        R['macro'] = dict(title='AFQ Cross-Asset Monitor', short='Cross-asset stress', v='%.1f' % s['avg'], lv=s['level'], asof=s.get('asof') or M.get('asof'),
                          blurb='Credit, volatility, trend and the cycle, scored from 1 (calm) to 10 (extreme).',
                          h1='Cross-asset stress is %s.' % s['level'].lower(), raw=M)
    F = load('fed')
    if F:
        v = F['index']['value']
        R['fed'] = dict(title='AFQ Fed Watch', short='Hawk–dove', v='%.1f' % v, lv=F['index']['level'], asof=F.get('asof_speech') or F.get('asof'),
                        blurb='Where FOMC members stand, from 0 (most dovish) to 100 (most hawkish), and what markets price.',
                        h1='The Fed is %s.' % {'Hawkish lean': 'leaning hawkish', 'Dovish lean': 'leaning dovish'}.get(F['index']['level'], 'neutral'), raw=F)
    B = load('labor')
    if B:
        v = B['index']['value']
        R['labor'] = dict(title='AFQ Labor Monitor', short='Labor heat', v=sg(v), lv=B['index']['level'], asof=B.get('asof_week') or B.get('asof'),
                          blurb='Eleven official labor indicators in one index, from −100 (cold) to +100 (overheating).',
                          h1='The labor market is %s.' % B['index']['level'].lower(), raw=B)
    C = load('record')
    if C and C.get('rows'):
        R['record'] = dict(title='AFQ Public Record', short='Public record', v=str(len(C['rows'])), lv='weeks', asof=C['rows'][-1]['week'],
                           blurb='One row a week with every reading at the time, never edited afterwards.',
                           h1='Every reading, on the record.', raw=C)
    return R


ORDER = ['macro', 'liquidity', 'inflation', 'fed', 'labor', 'record']


def card(k, r):
    unit = '' if k == 'record' else ''
    return (f'<a class="card" href="/en/dashboards/{k}/"><span class="kicker">{E(r["short"])}</span><h3>{E(r["title"])}</h3>'
            f'<div class="v">{E(r["v"])}<small>{E(r["lv"])}</small></div><p>{E(r["blurb"])}</p>'
            f'<span class="source">As of {E(d_long(r["asof"]))}</span></a>')


# ---------------------------------------------------------------- pages
def build_home(R, CH):
    has = bool(CH)
    body = '<div class="wrap page">'
    if has:
        c = CH[0]
        body += chart_hero(c, link=True)
        rest = CH[1:7]
        if rest:
            body += '<section class="block"><h2>Recent charts</h2><div class="ccards">' + ''.join(chart_card(x) for x in rest) + '</div>' \
                    '<p style="margin-top:24px"><a class="link" href="/en/charts/">All charts</a></p></section>'
        body += '<section class="block"><p class="kicker">AFQ Readings</p><h2 style="margin-top:12px">Where the monitors stand</h2>'
    else:
        parts = []
        if 'liquidity' in R: parts.append('liquidity is ' + R['liquidity']['lv'].lower())
        if 'inflation' in R: parts.append('inflation is ' + R['inflation']['lv'].lower())
        if 'macro' in R: parts.append('cross-asset stress is ' + R['macro']['lv'].lower())
        h1 = (', '.join(parts[:-1]) + (', and ' if len(parts) > 2 else ' and ') + parts[-1]) if len(parts) > 1 else (parts[0] if parts else 'Where the monitors stand')
        latest = max((r['asof'] or '' for r in R.values()), default='')
        body += (f'<p class="kicker">AFQ Readings<span class="date">{E(d_long(latest))}</span></p>'
                 f'<h1>{E(h1[0].upper() + h1[1:])}.</h1>'
                 '<p class="sub">Daily charts on the data that moves markets, with a view. The monitors below update on market days from official statistics and market data.</p>')
        body += '<section>'
    body += '<div class="cards">' + ''.join(card(k, R[k]) for k in ORDER if k in R) + '</div>'
    body += '<p class="intro"><span>Research by Grant Jiao, CFA.</span><a class="link" href="/en/about/">How the monitors work</a></p></section></div>'
    page('/', 'AFQ Research · Charts and monitors on US markets', 'Daily charts on the data that moves markets, with a view. Research by Grant Jiao, CFA.',
         'home', body, has, og=(CH[0]['image_url'] if has and CH[0].get('image_url') else None), proband=True)


def build_dashboards(R, has):
    body = ('<div class="wrap page"><p class="kicker">Dashboards</p><h1>Five monitors and a public record, one reading each.</h1>'
            '<p class="sub">Each monitor turns official statistics and market data into one index. The public page shows the headline reading; the full monitor is in AFQ Pro.</p>'
            '<div class="cards">' + ''.join(card(k, R[k]) for k in ORDER if k in R) + '</div></div>')
    page('/dashboards/', 'Dashboards · AFQ Research', 'AFQ monitors for cross-asset stress, liquidity, inflation and a public record of readings.', 'dashboards', body, has, proband=True)

    nxt_liq = '<p>Fed balance sheet (H.4.1): Thursdays, 4:30 pm ET</p><p>SOFR and repo: every market day</p>'
    # ---- liquidity
    if 'liquidity' in R:
        r, L = R['liquidity'], R['liquidity']['raw']
        tiles = [t for t in L.get('tiles', []) if t.get('k') in ('res', 'srf')][:2]

        def lv(t):
            v = t.get('value')
            if v is None:
                return '—', ''
            if t['unit'] == '$T':
                return '$%.2f' % v, 'T'
            if t['unit'] == '$B':
                return ('$%.3f' % v if abs(v) < 0.1 else '$%.1f' % v), 'B'
            return ('%+.0f' % v).replace('-', '−'), t['unit']
        th = ''.join(f'<div class="tile"><div class="l">{E(t["label"])}</div><div class="n">{E(lv(t)[0])}'
                     f'<small>{E(lv(t)[1])}</small></div><div class="s">{E(t.get("sub") or "")}</div></div>' for t in tiles)
        body = (f'<div class="wrap page"><div class="split"><div><p class="kicker">AFQ Liquidity Monitor<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">AFQ Liquidity Index, from −100 (tightest) to +100 (loosest). Built from bank reserves and the reverse repo facility, '
                f'repo rates against interest on reserves, and use of the Fed\'s standing repo facility.</p>'
                f'<div class="reading"><span class="v">{E(r["v"])}</span><span class="lv">{E(r["lv"])}</span><span class="scale">Negative = tighter than normal</span></div>'
                f'<div class="tiles">{th}</div>'
                + locked('The full liquidity monitor', 'The take, the three parts of the index, all six readings, the history since 2021, Fed and Treasury events, and what would change the reading.') +
                '<p class="source" style="margin-top:16px">Sources: Federal Reserve (H.4.1), Federal Reserve Bank of New York (SOFR, repo operations), US Treasury. Not investment advice.</p></div>'
                + margin([('Next data', nxt_liq), ('In AFQ Pro', '<ul><li>The take, updated every market day</li><li>Three parts, six readings, history since 2021</li><li>Fed and Treasury events, with sources</li><li>What would change the reading</li></ul>')]) +
                '</div></div>')
        page('/dashboards/liquidity/', 'Liquidity is %s · AFQ Liquidity Monitor' % r['lv'].lower(), L.get('headline', r['blurb']), 'dashboards', body, has, proband=True)

    # ---- inflation
    if 'inflation' in R:
        r, I = R['inflation'], R['inflation']['raw']
        pce = I['groups'][0]['tiles'][0] if I.get('groups') else None
        gap = I.get('gap')
        cal = I.get('cal', [])[:3]
        cal_html = ''.join(f'<p>{E(c["event"])}: {E(d_long(c["date"]))}, {E(c.get("time", ""))} ET</p>' for c in cal) or '<p>See the release calendar in Pro</p>'
        th = ''
        if pce:
            th += f'<div class="tile"><div class="l">{E(pce["label"])}</div><div class="n">{E(pce["value"])}<small>%</small></div><div class="s">{E(pce.get("sub", ""))}</div></div>'
        if gap is not None:
            th += f'<div class="tile"><div class="l">Distance from the 2% target</div><div class="n">{E(sg(gap, 2))}<small>pp</small></div><div class="s">core PCE minus 2%</div></div>'
        body = (f'<div class="wrap page"><div class="split"><div><p class="kicker">AFQ Inflation Monitor<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">AFQ Inflation Direction Index, from −100 to +100: whether US inflation is likely to rise or fall over the next three to six months, '
                f'from realized inflation, sticky prices, expectations and costs.</p>'
                f'<div class="reading"><span class="v">{E(r["v"])}</span><span class="lv">{E(r["lv"])}</span><span class="scale">Positive = inflation pressure building</span></div>'
                f'<div class="tiles">{th}</div>'
                + locked('The full inflation monitor', 'The take, nowcasts for the next CPI and PCE, fourteen inputs in four groups, regional Fed surveys, and what would change the reading.') +
                '<p class="source" style="margin-top:16px">Sources: BEA, BLS, Federal Reserve Banks of Cleveland and Atlanta, University of Michigan, US Treasury. Not investment advice.</p></div>'
                + margin([('Next data', cal_html), ('In AFQ Pro', '<ul><li>The take</li><li>Next CPI and PCE nowcasts, with typical misses</li><li>Fourteen inputs and the three parts of the index</li><li>What would change the reading</li></ul>')]) +
                '</div></div>')
        page('/dashboards/inflation/', 'Inflation is %s · AFQ Inflation Monitor' % r['lv'].lower(), I.get('headline', r['blurb']), 'dashboards', body, has, proband=True)

    # ---- cross-asset
    if 'macro' in R:
        r, M = R['macro'], R['macro']['raw']
        bars = ''.join(f'<div class="bar"><span>{E(g["name"])}</span><span class="track"><span class="fill" style="width:{max(0, min(100, g["avg"] * 10)):.0f}%"></span></span><span class="n">{g["avg"]:.1f}</span></div>'
                       for g in M['stress'].get('groups', []))
        body = (f'<div class="wrap page"><div class="split"><div><p class="kicker">AFQ Cross-Asset Monitor<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">AFQ Stress Score, from 1 (calm) to 10 (extreme): the average of sixteen indicators in four groups, '
                f'each scored against its own two-year history.</p>'
                f'<div class="reading"><span class="v">{E(r["v"])}</span><span class="lv">{E(r["lv"])}</span><span class="scale">out of 10</span></div>'
                f'<div class="bars">{bars}</div>'
                + locked('The full cross-asset monitor', 'The take, weekly signals and reasoning for equities, Treasuries, commodities and the dollar, the cycle pendulum, the macro quadrant, Fed pricing and all sixteen stress indicators.') +
                '<p class="source" style="margin-top:16px">Sources: public market data, Federal Reserve, BLS, BEA. Not investment advice.</p></div>'
                + margin([('Next data', '<p>Stress Score: every market day after the close</p><p>Asset signals: weekly, Friday close</p>'),
                          ('In AFQ Pro', '<ul><li>Four asset classes: score, reasoning, what would change it</li><li>Cycle pendulum and macro quadrant</li><li>Fed pricing by meeting</li><li>All sixteen stress indicators</li></ul>')]) +
                '</div></div>')
        page('/dashboards/macro/', 'Cross-asset stress is %s · AFQ Cross-Asset Monitor' % r['lv'].lower(), r['blurb'], 'dashboards', body, has, proband=True)

    # ---- Fed
    if 'fed' in R:
        r, F = R['fed'], R['fed']['raw']
        P = F.get('policy') or {}
        pth = (F.get('path') or [{}])[0]
        th = (f'<div class="tile"><div class="l">Policy range</div><div class="n">{E(P.get("range") or "—")}</div><div class="s">Last decision: {E(P.get("last_action") or "—")}, {E(d_long(P.get("last_meeting")))}</div></div>'
              f'<div class="tile"><div class="l">Next decision</div><div class="n">{E(d_long(P.get("next_meeting")))}</div><div class="s">{pth.get("prob", "—")}% chance of a hike priced</div></div>')
        body = (f'<div class="wrap page"><div class="split"><div><p class="kicker">AFQ Fed Watch<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">AFQ Hawk–Dove Index, from 0 (most dovish) to 100 (most hawkish): every policy statement by FOMC participants, scored and averaged.</p>'
                f'<div class="reading"><span class="v">{E(r["v"])}</span><span class="lv">{E(r["lv"])}</span><span class="scale">out of 100</span></div><div class="tiles">{th}</div>'
                + locked('The full Fed monitor', 'The take, every official on the hawk–dove spectrum with their latest view, recent statements, market pricing by meeting, FOMC decisions and the Beige Book.') +
                '<p class="source" style="margin-top:16px">Sources: Federal Reserve, regional Federal Reserve Banks, CME fed funds futures. Not investment advice.</p></div>'
                + margin([('Next data', '<p>Statements: scored as they happen</p><p>Market pricing: every market day</p>'),
                          ('In AFQ Pro', '<ul><li>The take</li><li>19 officials, scored, with their latest view</li><li>Pricing for each meeting</li><li>Decisions, minutes and Beige Book</li></ul>')]) + '</div></div>')
        page('/dashboards/fed/', '%s · AFQ Fed Watch' % r['h1'].rstrip('.'), r['blurb'], 'dashboards', body, has, proband=True)

    # ---- labor
    if 'labor' in R:
        r, B = R['labor'], R['labor']['raw']
        tl = [t for t in B.get('tiles', []) if t.get('k') in ('ur', 'icsa')]
        def lt(t):
            v = t.get('value')
            return ('%.1f%%' % v) if t['unit'] == '%' else ('%sK' % format(int(round(v)), ','))
        th = ''.join(f'<div class="tile"><div class="l">{E(t["label"])}</div><div class="n">{E(lt(t))}</div><div class="s">{E(t.get("sub") or "")}</div></div>' for t in tl)
        body = (f'<div class="wrap page"><div class="split"><div><p class="kicker">AFQ Labor Monitor<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">AFQ Labor Heat Index, from −100 (cold) to +100 (overheating): job growth, jobless claims, openings and turnover, and wages.</p>'
                f'<div class="reading"><span class="v">{E(r["v"])}</span><span class="lv">{E(r["lv"])}</span><span class="scale">Positive = running hotter</span></div><div class="tiles">{th}</div>'
                + locked('The full labor monitor', 'The take, all eleven inputs and four groups, payrolls and unemployment history, private surveys, and what would change each group.') +
                '<p class="source" style="margin-top:16px">Sources: BLS, US Department of Labor, Federal Reserve Banks of Atlanta and Chicago, private surveys. Not investment advice.</p></div>'
                + margin([('Next data', '<p>Jobless claims: Thursdays, 8:30 ET</p><p>Jobs report: first Friday of the month</p>'),
                          ('In AFQ Pro', '<ul><li>The take</li><li>Eleven inputs in four groups</li><li>Private surveys as a cross-check</li><li>What would change each group</li></ul>')]) + '</div></div>')
        page('/dashboards/labor/', '%s · AFQ Labor Monitor' % r['h1'].rstrip('.'), r['blurb'], 'dashboards', body, has, proband=True)

    # ---- public record: fully public (the point is that anyone can check it)
    if 'record' in R:
        r, C = R['record'], R['record']['raw']
        cols = [('Equities', lambda x: x['xa'].get('equity')), ('Bonds', lambda x: x['xa'].get('bond')), ('Commod.', lambda x: x['xa'].get('commodity')),
                ('Dollar', lambda x: x['xa'].get('fx')), ('Stress', lambda x: (x.get('stress') or {}).get('v')), ('Pendulum', lambda x: (x.get('cycle') or {}).get('v')),
                ('Fed', lambda x: (x.get('fed') or {}).get('v')), ('Labor', lambda x: (x.get('labor') or {}).get('v')),
                ('Liquidity', lambda x: (x.get('liq') or {}).get('v')), ('Inflation', lambda x: (x.get('infl') or {}).get('v'))]

        def fmt(v, signed):
            if v is None:
                return '—'
            if isinstance(v, float) and not v.is_integer():
                return ('%.1f' % v)
            v = int(v)
            return sg(v) if signed else str(v)
        signed = {'Equities', 'Bonds', 'Commod.', 'Dollar', 'Labor', 'Liquidity', 'Inflation'}
        rows = ''
        for x in reversed(C['rows']):
            rows += '<tr><td>%s</td>%s</tr>' % (E(d_long(x['week'])), ''.join('<td>%s</td>' % fmt(f(x), n in signed) for n, f in cols))
        body = (f'<div class="wrap page"><p class="kicker">AFQ Public Record<span class="date">{E(d_long(r["asof"]))}</span></p>'
                f'<h1>{E(r["h1"])}</h1><p class="sub">One row a week, written on the day and never edited afterwards, so anyone can check the readings against what happened next.</p>'
                f'<div class="tblwrap"><table class="tbl"><thead><tr><th>Week</th>{"".join("<th>%s</th>" % n for n, _ in cols)}</tr></thead><tbody>{rows}</tbody></table></div>'
                f'<p class="source" style="margin-top:16px">{E(C.get("note", ""))} Scales: asset signals −100 to +100; Stress 1–10; Pendulum 1–10; Fed hawk–dove 0–100 (0 = most dovish); '
                f'Labor, Liquidity and Inflation −100 to +100. Not investment advice.</p></div>')
        page('/dashboards/record/', 'AFQ Public Record', r['blurb'], 'dashboards', body, has, proband=True)


def build_pro(has):
    body = '''<div class="wrap page"><div class="split"><div class="prose">
<p class="kicker">AFQ Pro</p><h1>Every monitor, in full.</h1>
<p class="sub">The public pages show one reading from each monitor. AFQ Pro is the whole page: every input, the history behind each index, and the conditions that would change the reading.</p>
<h2>What's inside</h2>
<h3>Cross-Asset Monitor</h3><p>Weekly scores for equities, Treasuries, commodities and the dollar, with the reasoning behind each and what would change it; the cycle pendulum, the macro quadrant and Fed pricing by meeting.</p><h3>Stress Score</h3><p>All sixteen indicators in four groups, each with its reading, score and 5-day change, and two years of history.</p>
<h3>Liquidity Monitor</h3><p>The AFQ Liquidity Index with its three parts, six readings, history since 2021, and the Fed and Treasury events that add or drain reserves.</p>
<h3>Inflation Monitor</h3><p>Nowcasts for the next CPI and PCE with their typical misses, the Inflation Direction Index and its three parts, fourteen inputs, and early warnings from regional Fed surveys.</p>
<h3>Public Record</h3><p>Every weekly reading since the record began. This one stays public.</p>
<h3>Fed Watch</h3><p>Every FOMC participant on the hawk–dove spectrum with their latest view, recent statements, market pricing for each meeting, decisions and the Beige Book.</p><h3>Labor Monitor</h3><p>Eleven official indicators in four groups, private surveys as a cross-check, and what would change each group.</p><p>Every monitor comes with the take and the conditions that would change the reading, written for each update.</p>
<h2>How access works</h2>
<p>AFQ Pro opens to a small group first. Accounts are issued individually, with a username and password. Pricing will be announced before general sign-up opens.</p>
<h2>Questions</h2>
<h3>Is this investment advice?</h3><p>No. AFQ Research publishes general research on markets and the economy. It does not consider anyone's personal situation and does not recommend buying or selling any security. See the <a class="link" href="/en/disclaimer/">disclaimer</a>.</p>
<h3>Where does the data come from?</h3><p>Official statistics (Federal Reserve, BLS, BEA, US Treasury and regional Federal Reserve Banks) and public market data. Every page names its sources.</p>
<h3>How often do the monitors update?</h3><p>Every market day for stress, liquidity and inflation inputs; weekly for the cross-asset signals and the public record.</p>
</div>'''
    body += margin([('Already a member', '<p><a class="btn" href="/en/login/">Sign in</a></p>'),
                    ('The take', '<p class="pen">One reading is a headline. The inputs tell you whether it will hold.</p>')])
    body += '</div></div>'
    page('/pro/', 'AFQ Pro · AFQ Research', 'Every AFQ monitor in full: every input, the history behind each index, and what would change the reading.', 'pro', body, has)


def build_about(has):
    body = '''<div class="wrap page"><div class="split"><div class="prose">
<p class="kicker">About</p><h1>Research by Grant Jiao, CFA.</h1>
<p class="sub">AFQ Research publishes charts and monitors on US markets and the economy. Each chart says what the data shows and what would change the view.</p>
<p>Grant Jiao is a CFA charterholder with more than 25 years in global asset management, most of it building quantitative and macro research.</p>
<h2>How the monitors work</h2>
<p>Each monitor turns a set of public inputs into one index with a fixed scale. The rules are set before the data arrive and applied the same way every time. When a rule changes, the change is noted on the page.</p>
<p>Readings are logged once a week in the <a class="link" href="/en/dashboards/record/">public record</a> and never edited, so the monitors can be judged by what happened next.</p>
<h2>Data sources</h2>
<ul><li>Federal Reserve Board: H.4.1 balance sheet, FOMC statements and projections</li><li>Federal Reserve Bank of New York: SOFR, repo operations</li>
<li>Federal Reserve Banks of Cleveland and Atlanta: inflation nowcasts, sticky-price CPI, wage growth tracker</li><li>Bureau of Labor Statistics: CPI, PPI, employment</li>
<li>Bureau of Economic Analysis: PCE, GDP</li><li>US Treasury: Treasury General Account, auctions and buybacks</li><li>US Census Bureau: construction spending</li><li>Public market data for prices, spreads and volatility</li></ul>
<p class="source" style="margin-top:48px">Ask. Falsify. Quantify.</p>
</div>'''
    body += margin([('Contact', '<p>On X: @AFQResearch</p>')])
    body += '</div></div>'
    page('/about/', 'About · AFQ Research', 'AFQ Research: charts and monitors on US markets. Research by Grant Jiao, CFA.', 'about', body, has)


LEGAL_DATE = 'December 16, 2026'


def build_legal(has):
    docs = {
        'disclaimer': ('Disclaimer', 'Not investment advice.', f'''
<p>AFQ Research publishes general research and commentary on financial markets and the economy. Nothing on this site, in AFQ Pro or in AFQ Research posts is investment, legal, tax or accounting advice, or an offer or solicitation to buy or sell any security.</p>
<p>The content does not take into account any reader's objectives, financial situation or needs. Readers should do their own research and consult a qualified professional before acting on any information.</p>
<p>Indices, readings and charts are based on data believed to be reliable, but accuracy and completeness are not guaranteed. Data can be revised after publication. Past readings and backtests do not predict future results.</p>
<p>The views expressed are those of the author, Grant Jiao, CFA, and may change without notice. The author may hold positions in securities or markets discussed.</p>
<p>CFA® and Chartered Financial Analyst® are registered trademarks owned by CFA Institute.</p>'''),
        'terms': ('Terms of use', 'The rules for using this site and AFQ Pro.', f'''
<p>By using afqresearch.com/en and AFQ Pro you agree to these terms.</p>
<h2>Accounts</h2><p>AFQ Pro accounts are personal. Do not share your username or password. Accounts that are shared or misused may be closed.</p>
<h2>Use of content</h2><p>You may read and quote short excerpts with a link to the source page. You may not copy, republish, resell or systematically download the monitors, data or charts, or use them to build a competing product, without written permission.</p>
<h2>No advice</h2><p>All content is general research, not investment advice. See the <a class="link" href="/en/disclaimer/">disclaimer</a>.</p>
<h2>Availability</h2><p>The site and the monitors are provided as they are, without warranties. They may change, pause or be withdrawn.</p>
<h2>Liability</h2><p>To the extent the law allows, AFQ Research is not liable for any loss arising from use of the site or reliance on its content.</p>
<h2>Changes</h2><p>These terms may be updated. The date below shows the latest version.</p>'''),
        'privacy': ('Privacy', 'What this site collects and why.', f'''
<h2>What is collected</h2><p>Public pages do not use advertising or analytics trackers. If you have an AFQ Pro account, the site stores your username and a password hash so you can sign in.</p>
<h2>Cookies</h2><p>Signing in sets two cookies under /en: a session cookie (afq_en) that keeps you signed in for up to 30 days, and a flag (afq_in) that lets pages show your dashboards link. Signing out removes both.</p>
<h2>Hosting</h2><p>The site runs on Cloudflare, which processes standard request data such as IP addresses to deliver and protect the site.</p>
<h2>Your choices</h2><p>You can ask for your account to be closed and its details deleted at any time.</p>'''),
    }
    for k, (t, desc, txt) in docs.items():
        body = (f'<div class="wrap page"><div class="prose"><p class="kicker">Legal</p><h1>{E(t)}</h1>{txt}'
                f'<p class="source" style="margin-top:48px">Last updated {LEGAL_DATE}.</p></div></div>')
        page('/%s/' % k, '%s · AFQ Research' % t, desc, '', body, has)


def build_login(has):
    body = '''<div class="wrap page"><p class="kicker">AFQ Pro</p><h1>Sign in</h1>
<form class="form" method="post" action="/en/login/">
<p class="err" id="err" hidden>That username and password don't match. Try again.</p>
<label>Username<input name="username" autocomplete="username" autocapitalize="none" spellcheck="false" required></label>
<label>Password<input name="password" type="password" autocomplete="current-password" required></label>
<input type="hidden" name="next" id="next" value="/en/app/">
<button class="btn" type="submit">Sign in</button>
</form>
<p class="source" style="margin-top:24px">AFQ Pro accounts are issued individually. <a href="/en/pro/">What's in Pro</a></p>
<script>(function(){var q=new URLSearchParams(location.search);if(q.get('e'))document.getElementById('err').hidden=false;var n=q.get('next');if(n&&/^\\/en\\/app\\//.test(n))document.getElementById('next').value=n;})();</script>
</div>'''
    page('/login/', 'Sign in · AFQ Research', 'Sign in to AFQ Pro.', '', body, has)


# ---------------------------------------------------------------- charts
def chart_hero(c, link=False):
    src = ' · '.join(f'<a href="{E(s["url"])}">{E(s["name"])}</a>' if s.get('url') else E(s['name']) for s in c.get('source', []))
    img = f'<img src="{E(c["image"])}" width="1200" height="675" alt="{E(c.get("alt") or c["title"])}">'
    if link:
        img = f'<a href="/en/charts/{E(c["slug"])}/">{img}</a>'
    m = []
    if c.get('next_data'):
        m.append(('Next data', f'<p>{E(c["next_data"])}</p>'))
    if c.get('take'):
        m.append(('The take', f'<p class="pen">{E(c["take"])}</p>'))
    return (f'<p class="kicker">{E(c.get("kicker", ""))}<span class="date">{E(d_long(c["date"]))}</span></p><h1>{E(c["title"])}</h1>'
            + (f'<p class="sub">{E(c["subtitle"])}</p>' if c.get('subtitle') else '') +
            f'<div class="split" style="margin-top:32px"><figure class="chart">{img}<figcaption class="source">Source: {src}{" · Data through " + E(c["data_through"]) if c.get("data_through") else ""} · Not investment advice</figcaption></figure>'
            + (margin(m) if m else '<div></div>') + '</div>')


def chart_card(c):
    return (f'<a class="ccard" data-cat="{E(c.get("category", "Macro"))}" href="/en/charts/{E(c["slug"])}/"><img src="{E(c["image"])}" width="1200" height="675" alt="" loading="lazy">'
            f'<span class="kicker">{E(c.get("kicker", ""))}</span><h3>{E(c["title"])}</h3><span class="source">{E(d_long(c["date"]))}</span></a>')


def build_charts(CH):
    if not CH:
        # keep the archive URL valid even before the first chart
        body = '<div class="wrap page"><p class="kicker">Charts</p><h1>Charts start here soon.</h1><p class="sub">Meanwhile, the monitors are live.</p><p style="margin-top:24px"><a class="btn" href="/en/dashboards/">See the dashboards</a></p></div>'
        page('/charts/', 'Charts · AFQ Research', 'AFQ Research charts on US markets and the economy.', 'charts', body, False)
        return
    cats = sorted(set(c.get('category', 'Macro') for c in CH))
    flt = '<div class="filters"><button class="on" data-f="">All</button>' + ''.join(f'<button data-f="{E(x)}">{E(x)}</button>' for x in cats) + '</div>'
    js = ("<script>document.querySelectorAll('.filters button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.filters button').forEach(x=>x.classList.toggle('on',x===b));"
          "document.querySelectorAll('.ccard').forEach(c=>c.hidden=!!b.dataset.f&&c.dataset.cat!==b.dataset.f);});</script>")
    body = f'<div class="wrap page"><p class="kicker">Charts</p><h1>Every chart, newest first.</h1>{flt}<div class="ccards">{"".join(chart_card(c) for c in CH)}</div>{js}</div>'
    page('/charts/', 'Charts · AFQ Research', 'AFQ Research charts on US markets and the economy.', 'charts', body, True, proband=True)
    for i, c in enumerate(CH):
        qs = [('What changed', 'changed'), ('Compared to what', 'compared'), ('So what for prices', 'so_what'), ('What to watch', 'watch')]
        txt = ''.join(f'<h3>{q}</h3>' + ''.join(f'<p>{E(p)}</p>' for p in (c.get('body', {}).get(k) or '').split('\n\n') if p) for q, k in qs if c.get('body', {}).get(k))
        rel = [x for x in CH if x is not c][:3]
        body = '<div class="wrap page">' + chart_hero(c) + f'<div class="prose" style="max-width:820px">{txt}</div>'
        if c.get('pro_note'):
            body += locked(c['pro_note'], 'The full list is in AFQ Pro.', rows=4)
        if rel:
            body += '<section class="block"><h2>Related charts</h2><div class="ccards">' + ''.join(chart_card(x) for x in rel) + '</div></section>'
        body += '</div>'
        page('/charts/%s/' % c['slug'], '%s · AFQ Research' % c['title'], c.get('alt') or c['title'], 'charts', body, True,
             og=c.get('image_url'), proband=True)


# ---------------------------------------------------------------- signed-in monitors (paper skin over the translated pages)
# G1 (dark ink-and-gold) colors used in the monitors → paper palette. Order matters: longer strings first.
PAPER_MAP = [
    ('#100f0d', '#fbfaf7'), ('#17150f', '#f3f0e8'), ('#1f1c15', '#ece8de'), ('#1d1a15', '#fbfaf7'), ('#0e1729', '#f3f0e8'),
    ('#ece6d8', '#1c2b3a'), ('#9a9282', '#4a4a4a'), ('#6f685b', '#6e6a62'), ('#d8d1c2', '#1c2b3a'), ('#b8b0a0', '#6e6a62'),
    ('#c9a96a', '#a8823a'), ('#e8b45a', '#a8823a'), ('#8fb38a', '#4f7d5c'), ('#d27a5c', '#b5543c'), ('#7f9cb5', '#2f4f6f'), ('#8a8272', '#8a8a8a'),
    ('rgba(236,230,216,', 'rgba(28,43,58,'), ('rgba(201,169,106,', 'rgba(168,130,58,'), ('rgba(232,180,90,', 'rgba(168,130,58,'),
    ('rgba(210,122,92,', 'rgba(181,84,60,'), ('rgba(143,179,138,', 'rgba(79,125,92,'), ('rgba(127,156,181,', 'rgba(47,79,111,'),
    ('rgba(10,9,7,.8)', 'rgba(251,250,247,.92)'), ('rgba(5,9,18,.72)', 'rgba(251,250,247,.92)'), ('rgba(0,0,0,.5)', 'rgba(28,43,58,.12)'),
]
PAPER_CSS = r'''
/* AFQ Research paper skin for signed-in monitors (generated by build_en_site.py) */
:root{--bg:#fbfaf7;--bg-raise:#f3f0e8;--bg-hover:#ece8de;--ink:#1c2b3a;--ink-2:#4a4a4a;--ink-3:#6e6a62;--gold:#a8823a;--gold-line:#e9e5dc;--gold-faint:#e9e5dc;--grid:#e9e5dc;
--bull:#4f7d5c;--bear:#b5543c;--neutral:#8a8a8a;--f-title:"Inter",system-ui,sans-serif;--f-body:"Inter",system-ui,sans-serif;--f-hero:"Inter",system-ui,sans-serif;--f-num:"Inter",system-ui,sans-serif;--f-mono:"Inter",system-ui,sans-serif}
html,body{background:#fbfaf7!important}
body{font-family:"Inter",system-ui,sans-serif;font-feature-settings:"tnum"}
body::before,body::after{display:none!important}
.mast{position:fixed;left:0;top:0;bottom:0;width:240px;padding:24px 0;border-right:1px solid #e9e5dc;background:#fbfaf7;z-index:50}
.mast .wrap{flex-direction:column;align-items:stretch;gap:24px;padding:0 24px;background:none!important;min-height:0}
.mast .logo{flex-direction:column;gap:6px}
.mast .logo b{font:800 17px/1 "Inter",sans-serif;letter-spacing:.08em;color:#1c2b3a}
.mast .logo span{font:800 11px/1 "Inter",sans-serif;letter-spacing:.04em;color:#c0462b}
.mast nav{flex-direction:column;align-items:stretch;gap:2px;font:400 15px/1 "Inter",sans-serif;letter-spacing:0}
.mast nav>a{padding:10px 0;border-bottom:0;color:#4a4a4a;text-transform:none}
.mast nav>a.on{color:#1c2b3a;font-weight:700;border-bottom:0;box-shadow:inset 2px 0 0 #1c2b3a;padding-left:10px}
.mast nav>a.out{margin-top:18px;padding-top:14px;border-top:1px solid #e9e5dc;color:#6e6a62;font-size:14px}
body>main,body>.wrap,main.wrap{margin-left:240px!important;max-width:calc(100% - 240px)}
.lbl,.idx,.kicker{letter-spacing:.04em}
h1,h2,h3{font-family:"Inter",system-ui,sans-serif!important;letter-spacing:-.01em}
.g1f .wm b{color:#1c2b3a;font:800 15px/1 "Inter",sans-serif;letter-spacing:.08em}.g1f .wm span{color:#c0462b;font:800 11px/1 "Inter",sans-serif;letter-spacing:.04em}
h1 em,h2 em{color:#1c2b3a!important;font-style:normal}
p.kicker,.kicker{color:#c0462b!important;font-weight:800}
@media(max-width:900px){.mast{position:static;width:auto;border-right:0;border-bottom:1px solid #e9e5dc;padding:14px 0}
.mast .wrap{flex-direction:row;flex-wrap:wrap;align-items:center;gap:12px 20px}.mast nav{flex-direction:row;flex-wrap:wrap;gap:4px 16px}.mast nav>a{padding:6px 0}.mast nav>a.on{box-shadow:none;padding-left:0;text-decoration:underline}
.mast nav>a.out{margin:0;padding:6px 0;border:0}body>main,body>.wrap,main.wrap{margin-left:auto!important;max-width:none}}
'''
APP_NAV = [('', 'Overview'), ('macro', 'Cross-Asset'), ('liquidity', 'Liquidity'), ('inflation', 'Inflation'), ('record', 'Public Record')]


def app_nav(active):
    links = ''.join(f'<a{" class=\"on\"" if k == active else ""} href="/en/app/{k + "/" if k else ""}">{n}</a>' for k, n in APP_NAV)
    return f'<nav>{links}<a class="out" href="/en/">Public site</a><a class="out" style="margin-top:0;border-top:0;padding-top:4px" href="/en/logout">Sign out</a></nav>'


def skin(s, active):
    for a, b in PAPER_MAP:
        s = s.replace(a, b).replace(a.upper(), b)
    s = re.sub(r'<link href="https://fonts\.googleapis\.com/css2[^"]*" rel="stylesheet">',
               '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;700;800&family=Newsreader:ital,opsz,wght@1,6..72,600&display=swap" rel="stylesheet">', s)
    s = s.replace('href="/assets/g1.css"', 'href="/en/app/assets/g1.css"')
    s = re.sub(r'<nav>.*?</nav>', lambda m: app_nav(active), s, count=1, flags=re.S)
    s = re.sub(r'<a class="logo" href="[^"]*">.*?</a>', '<a class="logo" href="/en/app/"><b>AFQ RESEARCH</b><span>PRO</span></a>', s, count=1, flags=re.S)
    s = s.replace("'/en/", "'/en/app/").replace('"/en/', '"/en/app/').replace('/en/app/app/', '/en/app/')
    s = s.replace('afqresearch.com</span></footer>', 'Research by Grant Jiao, CFA. Views my own, not investment advice.</span></footer>')
    s = s.replace('<meta name="robots" content="noindex">', '<meta name="robots" content="noindex">', 1)
    s = s.replace('</head>', '<style>' + PAPER_CSS + '</style>\n</head>', 1)
    return s


def build_app():
    os.makedirs(os.path.join(APP, 'assets'), exist_ok=True)
    g1 = open(os.path.join(SITE, 'assets', 'g1.css'), encoding='utf-8').read()
    for a, b in PAPER_MAP:
        g1 = g1.replace(a, b)
    open(os.path.join(APP, 'assets', 'g1.css'), 'w', encoding='utf-8').write(g1)
    n = 0
    for k, _ in APP_NAV:
        src = os.path.join(EN, k, 'index.html') if k else os.path.join(EN, 'index.html')
        if not os.path.exists(src):
            continue
        d = os.path.join(APP, k) if k else APP
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'index.html'), 'w', encoding='utf-8').write(skin(open(src, encoding='utf-8').read(), k))
        dj = os.path.join(EN, k, 'data', 'latest.json')
        if k and os.path.exists(dj):
            os.makedirs(os.path.join(d, 'data'), exist_ok=True)
            s = open(dj, encoding='utf-8').read().replace('"/en/', '"/en/app/')
            for a, b in PAPER_MAP:
                s = s.replace(a, b)
            open(os.path.join(d, 'data', 'latest.json'), 'w', encoding='utf-8').write(s)
        n += 1
    return n


def main():
    R = readings()
    CH = charts()
    has = bool(CH)
    os.makedirs(OUT, exist_ok=True)
    build_home(R, CH)
    build_dashboards(R, has)
    build_pro(has)
    build_about(has)
    build_legal(has)
    build_login(has)
    build_charts(CH)
    n = len([k for k in ('macro', 'stress', 'liquidity', 'inflation', 'fed', 'labor') if os.path.exists(os.path.join(APP, k, 'index.html'))])
    print('en-site: public pages built (%d readings, %d charts); en-app: %d monitors' % (len(R), len(CH), n))
    return True


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
