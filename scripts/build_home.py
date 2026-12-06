"""从 content/columns.json 和 content/issues.json 生成两个页面里的动态部分。

用法：python3 scripts/build_home.py            （在仓库根目录运行）
      python3 scripts/build_home.py --check    （只检查标记是否齐全，不写文件）

改动的地方（两个文件里 <!-- BEGIN:x --> 与 <!-- END:x --> 之间的内容整块替换）：
- site/home/index.html（afqresearch.com 订阅页）：
    issue-sample  首屏"本期样张"的期数、日期、标题、本周一句话
    issue-conds   样张里的"我等的确认条件"
    issue-list    "往期周报"列表（最新 4 期）
    columns       "长文专栏（X）"卡片（全部专栏，各显示最新一篇）
- site/index.html（dashboard 首页）：
    dash-long      "长文专栏"一节（group = long）
    dash-strategy  "策略研究"一节（group = strategy）
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape


def load(name):
    return json.load(open(os.path.join(ROOT, 'content', name), encoding='utf-8'))


def latest_label(s):
    a = s['articles'][-1]
    pre = '第一篇' if len(s['articles']) == 1 else f'最新（共 {len(s["articles"])} 篇）'
    return a, pre


def home_sample(iss):
    i = iss[0]
    return f'''<div style="display: flex; justify-content: space-between; align-items: center; padding: 14px 22px; border-bottom: 1px solid rgba(148,163,184,.14); font-size: 12px; color: #8a98ad; font-family: 'Space Grotesk', sans-serif; letter-spacing: .04em">
<span>谷哥看美股周报 · 第 {i['no']} 期</span><span>{E(i['date'])}</span>
</div>
<div style="padding: 24px 22px 8px">
<h2 style="margin: 0 0 12px; font-size: 26px; line-height: 1.3; color: #f8fafc; font-weight: 900">{E(i['title'])}</h2>
<p style="margin: 0; padding: 12px 14px; border-radius: 8px; background: rgba(34,211,238,.07); font-size: 14.5px; line-height: 1.7; color: #d5dde8">{E(i.get('oneliner', ''))}</p>
</div>'''


def home_conds(iss):
    rows = ''.join(f'<span style="display: flex; gap: 8px"><span style="color: #22d3ee">□</span>{E(c)}</span>\n'
                   for c in iss[0].get('conditions', []))
    return f'<div style="display: flex; flex-direction: column; gap: 6px; font-size: 13.5px; color: #d5dde8">\n{rows}</div>'


def home_list(iss):
    out = []
    for n, i in enumerate(iss[:4]):
        last = n == len(iss[:4]) - 1
        bb = ' border-bottom: 1px solid rgba(148,163,184,.18);' if last else ''
        out.append(f'''<a href="{E(i['url'])}" style="display: block; border-top: 1px solid rgba(148,163,184,.18);{bb} padding: 16px 0">
<span style="font-size: 12px; color: #8a98ad; font-family: 'Space Grotesk', sans-serif">第 {i['no']} 期 · {E(i['date'])}</span>
<span style="display: block; margin-top: 4px; font-size: 18px; color: #f1f5f9; font-weight: 700">{E(i['title'])}</span>
</a>''')
    return '\n'.join(out)


def home_columns(series):
    out = []
    for s in series:
        a, pre = latest_label(s)
        out.append(f'''<a class="card" href="{E(a['url'])}" style="display: block; border: 1px solid rgba(148,163,184,.2); border-radius: 12px; padding: 18px 20px; background: rgba(8,14,26,.6); transition: border-color .2s">
<span style="font-size: 13px; color: #22d3ee; font-weight: 700">{E(s['name'])}</span>
<span style="display: block; margin-top: 6px; font-size: 16px; color: #f1f5f9">{pre}：{E(a['title'])} ↗</span>
<span style="display: block; margin-top: 4px; font-size: 14px; color: #b8c4d4">{E(s['blurb'])}</span>
</a>''')
    return '\n'.join(out)


def dash_cards(series, group):
    out = []
    for s in series:
        if s['group'] != group:
            continue
        a, pre = latest_label(s)
        tag_style = ' style="color:var(--cyan);border-color:rgba(34,211,238,.45)"' if group == 'strategy' else ''
        out.append(f'''      <section class="card {E(s['card'])} col"><span class="idx">{E(s['idx'])}</span>
        <span class="tag"{tag_style}>{E(s['tag'])}</span>
        <h3>{E(s['headline'])}</h3>
        <p>{E(s['desc'])}</p>
        <a href="{E(a['url'])}" target="_blank" rel="noopener">{pre}：{E(a['title'])} ↗</a>
      </section>''')
    return '\n'.join(out)


def put(text, key, block, path):
    pat = re.compile(r'(<!-- BEGIN:%s -->)(.*?)(<!-- END:%s -->)' % (key, key), re.S)
    if not pat.search(text):
        sys.exit(f'STOP: {path} 里找不到标记 {key}')
    return pat.sub(lambda m: m.group(1) + '\n' + block + '\n' + m.group(3), text, count=1)


def main():
    check = '--check' in sys.argv
    series = load('columns.json')['series']
    iss = load('issues.json')['issues']
    if not iss or not iss[0].get('oneliner') or not iss[0].get('conditions'):
        sys.exit('STOP: issues.json 第一条缺 oneliner 或 conditions')
    jobs = {
        'site/home/index.html': {'issue-sample': home_sample(iss), 'issue-conds': home_conds(iss),
                                 'issue-list': home_list(iss), 'columns': home_columns(series)},
        'site/index.html': {'dash-long': dash_cards(series, 'long'), 'dash-strategy': dash_cards(series, 'strategy')},
    }
    for rel, blocks in jobs.items():
        p = os.path.join(ROOT, rel)
        t = open(p, encoding='utf-8').read()
        for k, b in blocks.items():
            t = put(t, k, b, rel)
        if not check:
            open(p, 'w', encoding='utf-8').write(t)
    print(f'ok：样张第 {iss[0]["no"]} 期，往期 {min(4, len(iss))} 条，专栏 {len(series)} 个' + ('（仅检查）' if check else ''))


if __name__ == '__main__':
    main()
