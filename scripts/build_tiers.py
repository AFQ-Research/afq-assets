"""由完整版（pro/<看板>/，不部署）生成线上的精简版（site/<看板>/）。

build_latest.py / build_labor.py / build_fed.py 写完 pro/<看板>/data/latest.json 之后会自动调用这里；
改了 pro/<看板>/index.html 之后手工跑一次：python3 scripts/build_tiers.py

- 完整版页面是唯一手工维护的源。页面里用注释标出两个版本的差别：
    <!--L2--> … <!--/L2-->     只在完整版，生成精简版时整段删掉
    <!--L1: … -->               只在精简版（完整版里只是一段注释）
- 精简版数据由 LITE 里的函数从完整版数据裁出来：页面上不显示的内容，数据文件里也不带。
- 结束时把 pro/ 和 site/ 下生成的文件 git add 进暂存区，这样各更新任务原有的提交步骤会把完整版数据一并提交
  （否则仓库里的完整版数据会过期，下一次运行读到旧值）。
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE, PRO = os.path.join(ROOT, 'site'), os.path.join(ROOT, 'pro')

def lite_html(html):
    html = re.sub(r'<!--L2-->.*?<!--/L2-->\n?', '', html, flags=re.S)
    return re.sub(r'<!--L1:(.*?)-->', lambda m: m.group(1).strip('\n'), html, flags=re.S)

def rd(path):
    return json.load(open(path))

def pick(d, keys):
    return {k: d[k] for k in keys if k in d}

def lite_fed(d):
    o = pick(d, ['updated', 'built', 'asof_market', 'asof_speech', 'policy', 'index', 'hist', 'fomc', 'tally26', 'tally27', 'effr', 'path', 'read', 'headline', 'watch'])
    o['cycles'] = d['cycles'][-2:]
    o['cal'] = d['cal'][:4]
    o['people'] = [pick(p, ['name', 'role', 'v26', 'v27', 'score', 'date', 'stale']) for p in d['people']]
    return o

def lite_labor(d):
    o = {k: v for k, v in d.items() if k not in ('alt', 'turns', 'pillars')}
    o['pillars'] = [pick(p, ['key', 'name', 'score', 'tone']) for p in d['pillars']]
    return o

def lite_macro(d):
    o = pick(d, ['asof', 'built', 'quad', 'next'])
    o['panel'] = [pick(p, ['key', 'name', 'score', 'stance', 'tone', 'hist', 'text']) for p in d['panel']]
    o['cycle'] = {k: v for k, v in d['cycle'].items() if k != 'turn'}
    o['fed'] = {'range': d['fed'].get('range'), 'stance': d['fed'].get('stance'), 'path': d['fed']['path'][:1]}
    more = []  # 其他看板的当前读数，取自各自已发布的数据
    try:
        s = rd(os.path.join(SITE, 'stress', 'data', 'latest.json'))['summary']; v = s['avg']
        c = '#ff5a4e' if v >= 8.5 else '#ff8a5c' if v >= 6.5 else '#e8b45a' if v >= 4.5 else '#7ec8f0' if v >= 2.5 else '#3ddc97'
        more.append(dict(label='跨资产压力', value='%.1f/10' % v, sub='%s，%d 项在 7 分以上' % (s['level'], s['high']), href='/stress/', color=c))
    except Exception as e: print('  (no stress summary: %s)' % e)
    try:
        f = rd(os.path.join(PRO, 'fed', 'data', 'latest.json'))['index']; v = f['value']
        more.append(dict(label='鸽鹰指数', value='%.1f' % v, sub=f['stance'], href='/fed/', color='#ff8a4c' if v > 60 else '#7eb0f0' if v < 40 else '#b9bdc6'))
    except Exception as e: print('  (no fed index: %s)' % e)
    try:
        l = rd(os.path.join(PRO, 'labor', 'data', 'latest.json'))['index']; v = l['value']
        more.append(dict(label='劳动力冷热', value=('+' if v > 0 else '−' if v < 0 else '') + str(abs(v)), sub=l['band'], href='/labor/',
                         color='#ff7a45' if v >= 50 else '#e8b45a' if v >= 20 else '#94a3b8' if v > -20 else '#7ec8f0' if v > -50 else '#5b8def'))
    except Exception as e: print('  (no labor index: %s)' % e)
    o['more'] = more
    return o

LITE = {'macro': lite_macro, 'fed': lite_fed, 'labor': lite_labor}

def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = open(path).read() if os.path.exists(path) else None
    if old != text: open(path, 'w').write(text)
    return old != text

def main():
    for k, fn in LITE.items():
        w(os.path.join(SITE, k, 'index.html'), lite_html(open(os.path.join(PRO, k, 'index.html')).read()))
        data = json.dumps(fn(rd(os.path.join(PRO, k, 'data', 'latest.json'))), ensure_ascii=False, separators=(',', ':'))
        ch = w(os.path.join(SITE, k, 'data', 'latest.json'), data)
        print('tiers: %-5s 精简版%s' % (k, '已更新' if ch else '无变化'))
    try:
        subprocess.run(['git', '-C', ROOT, 'add', 'pro'] + [os.path.join('site', k) for k in LITE], check=False, capture_output=True)
    except Exception:
        pass

if __name__ == '__main__':
    main()
