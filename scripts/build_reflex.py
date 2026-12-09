"""Build site/reflex/data/latest.json（反身性矩阵 · 全景版）for dashboard.afqresearch.com/reflex/.

Usage: python3 scripts/build_reflex.py <input_dir>
<input_dir> holds JSON copies of the private 大师框架看板 datasets（Soros 反身性矩阵）:
  sr_themes.json  sr_view.json  sr_stage.json
全景版只发布各主题当前所处的阶段、进入时间、融资窗口和一句话判断，以及各阶段走过的时间；
环节状态、证据、观察清单和阶段变更依据留在专业版（不公开）。没有任何第三方行情或报表数值。"""
import datetime as dt, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'site/reflex/data/latest.json')
IN = sys.argv[1]
ld = lambda n: json.load(open(os.path.join(IN, n), encoding='utf-8'))
rows = lambda x: x['rows'] if isinstance(x, dict) else x
TH, VW, ST = rows(ld('sr_themes.json')), {r['theme']: r for r in rows(ld('sr_view.json'))}, rows(ld('sr_stage.json'))
old = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}

stages = {}
for r in ST:
    s = stages.setdefault(r['n'], dict(n=r['n'], name=r['name'], soros=r['soros'], when={}))
    s['when'][r['theme']] = r.get('ai_when') or r.get('when') or ''
themes = []
for t in TH:
    v = VW.get(t['theme'])
    if not v: sys.exit('STOP: no sr_view row for ' + t['theme'])
    if v.get('window') not in ('敞开', '收窄', '关闭'): sys.exit('STOP: bad window for ' + t['theme'])
    themes.append(dict(key=t['theme'], name=t['name'], type=t.get('type_name', ''), stage=int(v['stage']), stage_name=v['stage_name'],
                       since=v.get('since', ''), window=v['window'], headline=v.get('headline', '')))
asof = max(VW[t['key']]['asof'] for t in themes)

# 阶段变化记录（只记全景版可见的：主题、旧阶段、新阶段、日期）
log = old.get('log', [])
prev = {t['key']: t['stage'] for t in old.get('themes', [])}
for t in themes:
    if t['key'] in prev and prev[t['key']] != t['stage']:
        log.append(dict(date=asof, theme=t['key'], name=t['name'], frm=prev[t['key']], to=t['stage']))

out = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), asof=asof,
           stages=[stages[n] for n in sorted(stages)], themes=themes, log=log[-20:])
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('reflex %s · ' % asof + ' · '.join('%s 第 %d 阶段（%s）' % (t['name'], t['stage'], t['window']) for t in themes))

if len(sys.argv) <= 2:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_tiers
    build_tiers.main()
