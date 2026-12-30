"""Build pro/fed/data/latest.json (美联储观察) from the private dashboard's Fed datasets.

Usage: python3 scripts/build_fed.py <input dir> [<out file>]
Input dir holds one file per dataset, as read_asset returns it ({"rows": [...], "meta": ...}):
  fed_speech.json   every 2026 remark by an FOMC participant, with Claude's 0-100 dove-hawk score
  fed_fomc.json     meeting dates and decisions
  fed_market.json   post-meeting implied rate, hike probability, cumulative bp (meta: asof, effr)
  fed_fut.json      30-day fed funds futures by contract month (implied average rate)
  fed_view.json     current range, effr, chair, last/next meeting (only structured fields are used)
  fed_officials.json  current roster of 19 participants, 2026/2027 voter flags
  fed_meetings.json last two decisions: vote, dissent, statement/minutes gist
  fed_beige.json    latest Beige Book summary by topic (meta: asof, url)
  fed_cal.json      upcoming FOMC events
plus text.json written for this run: {"read": "...", "headline": "..." (optional), "watch": [["M/D","..."],...] (optional), "asof": "YYYY-MM-DD" (optional; text-update day, counts toward updated)}

The dove-hawk index is a line-for-line port of dash.calc('fed_dh') in the private dashboard's fdh.js:
each day, take every participant's most recent scored remark within 120 days, weight 2026 voters 1 and
non-voters 0.6, and average; lo/hi are the 20th/80th percentiles of those scores; skip days with < 3 people.
One difference: remarks made after a participant left the FOMC are dropped (DEPARTED below).
Public output carries no vendor names and no raw price series.
"""
import json, re, os, sys, datetime as dt

DEPARTED = {"Stephen Miran": "2026-05-21"}  # resigned from the Board (federalreserve.gov, effective 2026-05-21)
WIN, VW, NW, MINN = 120, 1.0, 0.6, 3

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pro', 'fed', 'data', 'latest.json')

def ld(name, need=True):
    p = os.path.join(src, name + '.json')
    if not os.path.exists(p):
        if need: sys.exit('STOP: missing ' + p)
        return {'rows': [], 'meta': {}}
    d = json.load(open(p))
    if isinstance(d, list): d = {'rows': d, 'meta': {}}
    m = d.get('meta')
    if isinstance(m, list):  # [{label, value}] style meta → dict
        m = {x.get('label'): x.get('value') for x in m if isinstance(x, dict)}
    d['meta'] = m or {}
    return d

T = json.load(open(os.path.join(src, 'text.json'))) if os.path.exists(os.path.join(src, 'text.json')) else {}
SP, FO, MK, FU, VW_, OF, MT, BG, CA = (ld(n) for n in ('fed_speech', 'fed_fomc', 'fed_market', 'fed_fut', 'fed_view', 'fed_officials', 'fed_meetings', 'fed_beige', 'fed_cal'))
today = dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).date()
D = lambda s: dt.date.fromisoformat(str(s)[:10])

# ---- speeches ----
speech = []
for r in SP['rows']:
    d, n = str(r['date'])[:10], str(r['name'])
    if n in DEPARTED and d > DEPARTED[n]: continue
    sc = r.get('score')
    pol = int(r.get('policy', 1)) == 1 and sc is not None
    speech.append(dict(date=d, name=n, seat=r.get('seat', ''), voter=int(r.get('voter', 0)), score=(float(sc) if pol else None),
                       kind=r.get('kind', ''), gist=r.get('gist', ''), url=r.get('url', '') if str(r.get('url', '')).startswith('https://') else ''))
speech.sort(key=lambda r: (r['date'], r['name']))
if len(speech) < 10: sys.exit('STOP: fed_speech has only %d rows' % len(speech))

# ---- dove-hawk index (daily) ----
scored = [r for r in speech if r['score'] is not None]
hist, last, j = [], {}, 0
t = D(scored[0]['date'])
while t <= today:
    while j < len(scored) and D(scored[j]['date']) <= t:
        last[scored[j]['name']] = scored[j]; j += 1
    cur = [r for r in last.values() if (t - D(r['date'])).days <= WIN]
    if len(cur) >= MINN:
        w = sum(VW if r['voter'] else NW for r in cur)
        idx = sum((VW if r['voter'] else NW) * r['score'] for r in cur) / w
        vs = sorted(r['score'] for r in cur)
        def q(p):
            x = p * (len(vs) - 1); i = int(x); k = min(i + 1, len(vs) - 1)
            return vs[i] + (vs[k] - vs[i]) * (x - i)
        hist.append([t.isoformat(), round(idx, 1), round(q(.2), 1), round(q(.8), 1), len(cur)])
    t += dt.timedelta(days=1)
L = hist[-1]
cut = (D(L[0]) - dt.timedelta(days=30)).isoformat()
P = [h for h in hist if h[0] <= cut]
P = P[-1] if P else None
stance = lambda v: '偏鹰' if v > 60 else '偏鸽' if v < 40 else '中性'
index = dict(value=L[1], lo=L[2], hi=L[3], n=L[4], date=L[0], stance=stance(L[1]),
             prev30=P[1] if P else None, chg30=round(L[1] - P[1], 1) if P else None)

# ---- meetings and cycles ----
fomc = sorted(({'date': str(r['date'])[:10], 'decision': r.get('decision'), 'upper': r.get('upper'), 'lower': r.get('lower')} for r in FO['rows']), key=lambda r: r['date'])
past = [m for m in fomc if m['date'] < today.isoformat() and m['decision']]
cycles = []
for i, m in enumerate(fomc):
    if m['date'] >= today.isoformat(): break
    st = (D(m['date']) + dt.timedelta(days=1)).isoformat()
    en = fomc[i + 1]['date'] if i + 1 < len(fomc) and fomc[i + 1]['date'] <= today.isoformat() else today.isoformat()
    rs = [r for r in speech if st <= r['date'] <= en]
    pol = [r for r in rs if r['score'] is not None]
    op = next((h[1] for h in hist if st <= h[0] <= en), None)
    cycles.append(dict(start=st, end=en, open=op, n=len(rs), people=len({r['name'] for r in rs}), pol=len(pol),
                       avg=round(sum(r['score'] for r in pol) / len(pol), 1) if pol else None))

# ---- roster: latest view of each current participant ----
people = []
for o in OF['rows']:
    n = o['name']
    mine = [r for r in speech if r['name'] == n]
    ls = next((r for r in reversed(mine) if r['score'] is not None), None)
    people.append(dict(name=n, role=o.get('role', ''), v26=int(o.get('v26', 0)), v27=int(o.get('v27', 0)),
                       score=ls['score'] if ls else None, date=ls['date'] if ls else (mine[-1]['date'] if mine else ''),
                       gist=ls['gist'] if ls else (mine[-1]['gist'] if mine else '暂无可归类的利率表态'), url=ls['url'] if ls else '',
                       stale=bool(ls) and (today - D(ls['date'])).days > WIN))
people.sort(key=lambda p: (p['score'] is None, p['score'] if p['score'] is not None else 0))
def tally(flag):
    ps = [p for p in people if p[flag]]
    ok = [p for p in ps if p['score'] is not None and not p['stale']]  # only views inside the 120-day window
    return dict(n=len(ps), hawk=sum(1 for p in ok if p['score'] > 60), mid=sum(1 for p in ok if 40 <= p['score'] <= 60),
                dove=sum(1 for p in ok if p['score'] < 40), none=len(ps) - len(ok))

# ---- market pricing ----
mm = MK['meta']
effr = mm.get('effr')
path = [dict(meeting=str(r['meeting'])[:10], implied=round(float(r['implied']), 3), step=round(float(r['step_bp']), 1),
             cum=round(float(r['cum_bp']), 1), hikes=round(float(r['hikes']), 2), prob=int(round(float(r['prob']))))
        for r in MK['rows'] if str(r['meeting'])[:10] >= today.isoformat()]
fut = [[str(r['month'])[:7], round(float(r['implied']), 3)] for r in FU['rows']]
if len(path) < 2 or len(fut) < 4: sys.exit('STOP: market pricing too short (path %d, fut %d)' % (len(path), len(fut)))

v = VW_['rows'][-1]
nxt = next((c for c in sorted(CA['rows'], key=lambda c: c['date']) if str(c['date'])[:10] >= today.isoformat()), None)
policy = dict(range=v.get('range'), effr=(('%.2f%%' % effr) if effr else v.get('effr')), chair=v.get('chair'),
              last_meeting=past[-1]['date'] if past else v.get('last_meeting'), last_action=v.get('last_action'),
              last_hike=next((m['date'] for m in reversed(past) if '加息' in str(m['decision'])), None),
              next_meeting=path[0]['meeting'], next_event=nxt['event'] if nxt and str(nxt['date'])[:10] == path[0]['meeting'] else 'FOMC 决议')

meet = [dict(date=str(r['date'])[:10], decision=r.get('decision', ''), range=r.get('range', ''), vote=r.get('vote', ''), dissent=r.get('dissent', ''),
             gist=r.get('gist', ''), url=r.get('url', ''), minutes=r.get('minutes_url', '')) for r in MT['rows']]
meet.sort(key=lambda r: r['date'], reverse=True)
beige = dict(date=BG['meta'].get('asof', ''), url=BG['meta'].get('url', ''),
             rows=[[r['topic'], int(r.get('tilt', 0)), r['text']] for r in BG['rows']])
cal = [[str(c['date'])[:10], c['event']] for c in sorted(CA['rows'], key=lambda c: c['date']) if str(c['date'])[:10] >= today.isoformat()][:6]

asof_mkt = mm.get('asof') or v.get('asof')
# text.json may carry "asof" (YYYY-MM-DD): the day the public text was updated for a new statement or minutes;
# it counts toward `updated` so the page date moves on text-only update days (Grant 2026-12-30).
t_asof = str(T.get('asof') or '')[:10]
if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', t_asof) or t_asof > today.isoformat(): t_asof = ''
upd = max(x for x in [asof_mkt, speech[-1]['date'], beige['date'], meet[0]['date'] if meet else '', t_asof] if x)
res = dict(updated=upd, built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), asof_market=asof_mkt,
           asof_speech=speech[-1]['date'], policy=policy, index=index, hist=hist, cycles=cycles,
           fomc=[[m['date'], m['decision'], m['upper']] for m in fomc],
           speech=[[r['date'], r['name'], r['seat'], r['voter'], r['score'], r['kind'], r['gist'], r['url']] for r in speech],
           people=people, tally26=tally('v26'), tally27=tally('v27'), effr=effr, path=path, fut=fut,
           meet=meet, beige=beige, cal=cal, read=T.get('read', ''), headline=T.get('headline', ''), watch=T.get('watch', []))
for k in ('range', 'next_meeting'):
    if not policy.get(k): sys.exit('STOP: policy.%s missing' % k)
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
json.dump(res, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
p0 = path[0]
print('index %.1f %s (30d %+.1f, n=%d) | next %s prob %d%% cum %+.0fbp | to %s %.1f hikes | speeches %d (last %s) | %s' % (
    index['value'], index['stance'], index['chg30'] or 0, index['n'], p0['meeting'], p0['prob'], p0['cum'],
    path[-1]['meeting'], path[-1]['hikes'], len(speech), speech[-1]['date'], os.path.relpath(out)))
if len(sys.argv) <= 2:
    # 生成线上的精简版（site/fed/），见 scripts/build_tiers.py
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_tiers
    build_tiers.main()
