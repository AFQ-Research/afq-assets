"""AFQ 大模型六维体检：中文全景版静态数据。
用法：python3 scripts/build_trust.py
读 content/trust/calc.py（与私有看板 fc280e66… 的 calc.py 同一份，每周任务更新），在临时目录运行，
把结果换成六维（安全记录/安全评级/公众信任度/回答可靠度/企业采用率/消费者使用率）写到 site/trust/data/latest.json。
不合成总分、不排名（2026-12-21 Grant 定）。"""
import json, math, os, subprocess, sys, tempfile, shutil, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CALC = os.path.join(ROOT, 'content/trust/calc.py')
OUT = os.path.join(ROOT, 'site/trust/data/latest.json')
NAME = {'Anthropic': 'Anthropic', 'OpenAI': 'OpenAI', 'Google': 'Google', 'Meta': 'Meta', 'xAI': 'xAI', 'Microsoft': 'Microsoft', 'DeepSeek': 'DeepSeek', 'Alibaba': '阿里巴巴'}
PROD = {'Anthropic': 'Claude', 'OpenAI': 'ChatGPT', 'Google': 'Gemini', 'Meta': 'Meta AI', 'xAI': 'Grok', 'Microsoft': 'Copilot', 'DeepSeek': 'DeepSeek', 'Alibaba': '通义千问'}
US = ['Anthropic', 'OpenAI', 'Google', 'Meta', 'xAI', 'Microsoft']; CN = ['DeepSeek', 'Alibaba']
DIMS = [('inc', '安全记录'), ('safe', '安全评级'), ('pub', '公众信任度'), ('tech', '回答可靠度'), ('ent', '企业采用率'), ('con', '消费者使用率')]

def main():
    tmp = tempfile.mkdtemp()
    shutil.copy(CALC, os.path.join(tmp, 'calc.py'))
    r = subprocess.run([sys.executable, 'calc.py'], cwd=tmp, capture_output=True, text=True)
    if r.returncode: print('STOP calc.py 出错\n' + r.stderr); sys.exit(1)
    d = json.load(open(os.path.join(tmp, 'ti_v1.json')))
    f = lambda s: round(100 * math.log(1 + s) / math.log(61), 1)
    rows = []
    for x in d['rows']:
        c = x['co']
        v = {'inc': x['inc'], 'safe': x['safe'], 'pub': x['pub'], 'tech': x['tech'], 'ent': f(d['ent'][c]), 'con': f(d['con'][c])}
        rows.append({'co': c, 'name': NAME[c], 'prod': PROD[c], 'grp': 'us' if c in US else 'cn', **v,
                     'raw': {'ent_share': d['ent'][c], 'con_use': d['con'][c], 'fli': d['fli'].get(c), 'aa': d['aa'].get(c), 'pub': d['pubraw'].get(c), 'inc_pts': x['inc_pts'], 'inc_ceil': x['inc_ceil']}})
    order = {c: i for i, c in enumerate(US + CN)}
    rows.sort(key=lambda r: order[r['co']])
    full = [r for r in rows if r['grp'] == 'us' and all(r[k] is not None for k, _ in DIMS)]
    bal = min(full, key=lambda r: max(r[k] for k, _ in DIMS) - min(r[k] for k, _ in DIMS)) if full else None
    low = min(((r, k) for r in rows for k, _ in DIMS if r[k] is not None), key=lambda t: t[0][t[1]])
    lede = {'balanced': bal and {'name': bal['name'], 'range': round(max(bal[k] for k, _ in DIMS) - min(bal[k] for k, _ in DIMS), 1)},
            'weakest': {'name': low[0]['name'], 'dim': dict(DIMS)[low[1]], 'v': low[0][low[1]]}}
    led = sorted(d['ledger'], key=lambda e: e['date'], reverse=True)
    for e in led: e['name'] = NAME[e['co']]
    out = {'board': 'trust', 'built': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 'asof': d['asof'], 'dims': DIMS, 'rows': rows, 'lede': lede, 'ledger': led}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('六维体检', d['asof'], '；'.join(f"{r['name']} " + '/'.join('—' if r[k] is None else str(round(r[k])) for k, _ in DIMS) for r in rows))
    print('最均衡', lede['balanced'], '最深短板', lede['weakest'])

if __name__ == '__main__':
    main()
