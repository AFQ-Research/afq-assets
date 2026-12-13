"""从 content/columns.json 和 content/issues.json 生成两个页面里的动态部分。

用法：python3 scripts/build_home.py            （在仓库根目录运行）
      python3 scripts/build_home.py --check    （只检查标记是否齐全，不写文件）

改动的地方（两个文件里 <!-- BEGIN:x --> 与 <!-- END:x --> 之间的内容整块替换）：
- site/home/index.html（afqresearch.com 订阅页）：
    issue-latest  首屏下方"最新一期 · 第 N 期《标题》"一行
    columns       页脚的专栏链接（各链到该专栏最新一篇）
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


def home_latest(iss):
    i = iss[0]
    return (f'<p style="margin: 56px 0 0; padding-top: 22px; border-top: 1px solid rgba(236,230,216,.12); max-width: 480px; font-size: 13px; color: #8a8272">'
            f'最新一期 · 第 {i["no"]} 期　<a class="ul" href="{E(i["url"])}" style="color: #d8d1c2">{E(i["title"])}</a></p>')


def home_columns(series):
    return '\n'.join(f'<a class="ul" href="{E(s["articles"][-1]["url"])}">{E(s["name"])}</a>' for s in series)


def dash_cards(series, group):
    out = []
    for s in series:
        if s['group'] != group:
            continue
        a, pre = latest_label(s)
        tag_style = ' style="color:var(--cyan);border-color:rgba(201,169,106,.45)"' if group == 'strategy' else ''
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
    if not iss or not iss[0].get('title') or not iss[0].get('url'):
        sys.exit('STOP: issues.json 第一条缺 title 或 url')
    jobs = {
        'site/home/index.html': {'issue-latest': home_latest(iss), 'columns': home_columns(series)},
        'site/index.html': {'dash-long': dash_cards(series, 'long'), 'dash-strategy': dash_cards(series, 'strategy')},
    }
    for rel, blocks in jobs.items():
        p = os.path.join(ROOT, rel)
        t = open(p, encoding='utf-8').read()
        for k, b in blocks.items():
            t = put(t, k, b, rel)
        if not check:
            open(p, 'w', encoding='utf-8').write(t)
    print(f'ok：最新一期第 {iss[0]["no"]} 期，专栏 {len(series)} 个' + ('（仅检查）' if check else ''))


if __name__ == '__main__':
    main()
