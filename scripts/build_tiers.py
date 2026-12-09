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
        more.append(dict(label='跨资产压力', value='%.1f/10' % v, sub='%s，%d 项在 7 分以上' % (s['level'], s['high']), href='/pro/stress/', color=c))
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

# ---------------- 两个版本：AFQ 投研看板 · 全景版（免费）/ 专业版（付费） ----------------
# 全景版：site/<看板>/（订阅者可看）；专业版：site/pro/<看板>/（门禁只放行专业版用户）。
# 菜单：全景版的看板平铺；“专业版 ▾”下拉列出专业版栏目。非专业版用户点下拉里的项目，弹出说明窗，不跳转。
FREE = [('macro', '宏观'), ('fed', '美联储'), ('labor', '劳动力'), ('week', '本周日历')]
PRO_ITEMS = [  # key, 栏目名, 一句话（仓库里已有的才列；新栏目逐项加在这里）
    ('macro', 'AFQ 跨资产看板', '四类资产逐项信号、得分依据与转向条件，周期钟摆 17 项清单与证据'),
    ('stress', 'AFQ 跨资产压力热力图', '信用、波动、趋势、周期四组 16 项指标在两年里的分位'),
    ('fed', '美联储观察 · 专业版', '每次讲话的鸽鹰评分与要点、决议与纪要、褐皮书、期货隐含利率曲线'),
    ('labor', '劳动力市场观察 · 专业版', '12 个分项读数与得分、调查与替代数据、换档条件'),
]
TITLE = {'macro': '本周读数', 'fed': '美联储观察', 'labor': '劳动力市场观察', 'stress': 'AFQ 跨资产压力热力图', 'week': '本周美股日历'}

def nav(active, pro):
    a = ['<a%s href="/%s/">%s</a>' % (' class="on"' if (k == active and not pro) else '', k, n) for k, n in FREE]
    items = ''.join('<a class="pi" href="/pro/%s/" data-k="%s"><b>%s</b><span>%s</span></a>' % (k, k, n, d) for k, n, d in PRO_ITEMS)
    a.append('<div class="prodd%s"><button type="button" class="pbtn" aria-expanded="false">专业版<i></i></button>'
             '<div class="pmenu"><p class="ph">AFQ 投研看板 · 专业版<small>该怎么理解、该警惕什么</small></p>%s'
             '<p class="pf">专业版即将开放</p></div></div>' % (' on' if pro else '', items))
    return '<nav>' + ''.join(a) + '</nav>'

PRO_CSS = r"""/*EDITION*/
html{--pro:#e8b45a}
.mast .wrap{position:relative}
.mast nav{align-items:center}
.prodd{position:relative}
.pbtn{display:inline-flex;align-items:center;gap:5px;background:none;border:1px solid rgba(232,180,90,.55);border-radius:999px;color:var(--pro);font:inherit;font-size:13px;padding:1px 10px;cursor:pointer;line-height:20px}
.pbtn i{width:0;height:0;border:4px solid transparent;border-top-color:currentColor;margin-top:4px}
.prodd.on .pbtn,.pbtn:hover{background:rgba(232,180,90,.12)}
.pmenu{display:none;position:absolute;right:0;top:calc(100% + 10px);width:340px;padding:8px;background:#0e1729;border:1px solid rgba(232,180,90,.35);border-radius:6px;box-shadow:0 14px 40px rgba(0,0,0,.5);z-index:50}
.prodd.open .pmenu{display:block}
@media(hover:hover){.prodd:hover .pmenu{display:block}.prodd:hover::after{content:"";position:absolute;left:0;right:0;top:100%;height:12px}}
.pmenu .ph{padding:6px 10px 8px;border-bottom:1px solid var(--rule);margin-bottom:4px;font-size:13px;color:var(--pro);font-weight:700}
.pmenu .ph small{display:block;font-size:11.5px;color:var(--dim);font-weight:400}
.pmenu .pi{display:block;padding:8px 10px;border-radius:4px;text-decoration:none}
.pmenu .pi:hover{background:rgba(232,180,90,.08)}
.pmenu .pi b{display:block;font-size:13.5px;color:var(--ink);font-weight:500}
.pmenu .pi span{display:block;font-size:12px;color:var(--mut);line-height:1.5}
.pmenu .pf{padding:8px 10px 4px;border-top:1px solid var(--rule);margin-top:4px;font-size:11.5px;color:var(--dim)}
html.t2 .pmenu .pf{display:none}
.kicker .ed{color:var(--mut);margin-right:8px}.kicker .ed b{font-weight:500;color:var(--cyan)}
html.is-pro .kicker .ed b{color:var(--pro)}
.pmodal{position:fixed;inset:0;background:rgba(5,9,18,.72);display:none;align-items:center;justify-content:center;z-index:100;padding:20px}
.pmodal.open{display:flex}
.pmodal .box{max-width:460px;width:100%;background:#0e1729;border:1px solid rgba(232,180,90,.45);border-radius:8px;padding:24px 24px 20px;position:relative}
.pmodal .tag{font-size:11.5px;color:var(--pro);border:1px solid rgba(232,180,90,.5);border-radius:999px;padding:1px 9px}
.pmodal h3{font-size:19px;color:var(--ink);margin:12px 0 4px}
.pmodal .what{font-size:13.5px;color:var(--ink2);line-height:1.7;margin-bottom:10px}
.pmodal .why{font-size:13px;color:var(--mut);line-height:1.7;border-top:1px solid var(--rule);padding-top:10px}
.pmodal .row{display:flex;gap:10px;align-items:center;margin-top:16px;flex-wrap:wrap}
.pmodal .soon{display:inline-flex;align-items:center;height:36px;padding:0 16px;border-radius:999px;background:rgba(232,180,90,.16);color:var(--pro);font-size:13.5px}
.pmodal .x{position:absolute;right:12px;top:8px;background:none;border:0;color:var(--mut);font-size:22px;cursor:pointer}
@media(max-width:680px){.mast .wrap{flex-wrap:wrap;row-gap:4px}.mast .logo span{display:none}
 .mast nav{display:flex!important;order:3;width:100%;margin-left:0;gap:16px;font-size:13px;padding:2px 0 8px;overflow-x:auto;scrollbar-width:none}
 .mast nav::-webkit-scrollbar{display:none}.mast nav>a,.pbtn{white-space:nowrap;flex:none}.pmenu .pi{white-space:normal}
 .pmenu{position:fixed;left:12px;right:12px;top:92px;width:auto}}
/*END EDITION*/"""

PRO_JS = r"""<script>/*EDITION*/
(()=>{const t2=/(?:^|; )afq_tier=2/.test(document.cookie);if(t2)document.documentElement.classList.add('t2');
const P=%s;
const dd=document.querySelector('.prodd'),b=dd&&dd.querySelector('.pbtn');
if(b){b.addEventListener('click',e=>{e.stopPropagation();const o=dd.classList.toggle('open');b.setAttribute('aria-expanded',o)});document.addEventListener('click',()=>dd.classList.remove('open'));}
const m=document.createElement('div');m.className='pmodal';m.innerHTML='<div class="box" role="dialog" aria-modal="true"><button class="x" aria-label="关闭">×</button><span class="tag">AFQ 投研看板 · 专业版</span><h3></h3><p class="what"></p><p class="why">全景版回答“市场现在什么状态”；专业版回答“该怎么理解、该警惕什么”：大师框架的逐项拆解、风险看板，以及之后陆续加入的栏目。</p><div class="row"><span class="soon">专业版即将开放</span><a href="https://newsletter.afqresearch.com/archive" target="_blank" rel="noopener" style="font-size:13px;color:var(--mut)">往期周报 ↗</a></div></div>';
document.body.appendChild(m);
const open=k=>{const x=P[k]||P.macro;m.querySelector('h3').textContent=x[0];m.querySelector('.what').textContent=x[1];m.classList.add('open');};
m.addEventListener('click',e=>{if(e.target===m||e.target.classList.contains('x'))m.classList.remove('open')});
addEventListener('keydown',e=>{if(e.key==='Escape')m.classList.remove('open')});
document.querySelectorAll('a[href^="/pro/"]').forEach(a=>a.addEventListener('click',e=>{if(t2)return;e.preventDefault();if(dd)dd.classList.remove('open');open(a.dataset.k||a.getAttribute('href').split('/')[2]);}));
const h=location.hash.match(/^#pro-(\w+)/);if(h&&!t2)open(h[1]);})();
/*END EDITION*/</script>"""

def dress(html, key, pro):
    html, n = re.subn(r'<nav>.*?</nav>', lambda m: nav(key, pro), html, count=1, flags=re.S)
    if not n: sys.exit('STOP: no <nav> in ' + key)
    html = re.sub(r'<script>/\*EDITION\*/.*?</script>\n?', '', html, flags=re.S)
    html = re.sub(r'<script></script>\n?', '', html)
    html = re.sub(r'/\*EDITION\*/.*?/\*END EDITION\*/\n?', '', html, flags=re.S)
    html = html.replace('</style>', PRO_CSS + '\n</style>', 1)
    js = PRO_JS % json.dumps({k: [n, d] for k, n, d in PRO_ITEMS}, ensure_ascii=False)
    html = html.replace('</body>', js + '\n</body>', 1)
    ed = '<span class="ed">AFQ 投研看板 · <b>%s</b></span>' % ('专业版' if pro else '全景版')
    html = re.sub(r'<p class="kicker">(?:<span class="ed">.*?</span>)?', '<p class="kicker">' + ed, html, count=1)
    if pro:
        html = html.replace('<html lang="zh-CN">', '<html lang="zh-CN" class="is-pro">', 1)
    return html

def editions():
    import shutil
    for k, n, d in PRO_ITEMS:
        src = os.path.join(PRO, k) if k != 'stress' else os.path.join(SITE, 'stress')
        dst = os.path.join(SITE, 'pro', k)
        os.makedirs(os.path.join(dst, 'data'), exist_ok=True)
        shutil.copyfile(os.path.join(src, 'data', 'latest.json'), os.path.join(dst, 'data', 'latest.json'))
        w(os.path.join(dst, 'index.html'), dress(open(os.path.join(src, 'index.html')).read(), k, True))
    for k, n in FREE:
        p = os.path.join(SITE, k, 'index.html')
        w(p, dress(open(p).read(), k, False))
    hub = os.path.join(SITE, 'index.html')  # 看板首页：只加说明窗，不改它自己的锚点菜单
    h = open(hub).read()
    h = re.sub(r'<script>/\*EDITION\*/.*?</script>\n?', '', h, flags=re.S)
    h = re.sub(r'<script></script>\n?', '', h)
    h = re.sub(r'/\*EDITION\*/.*?/\*END EDITION\*/\n?', '', h, flags=re.S)
    h = h.replace('</style>', re.sub(r'@media\(max-width:680px\).*?\}\}', '', PRO_CSS, flags=re.S) + '\n</style>', 1)
    w(hub, h.replace('</body>', PRO_JS % json.dumps({k: [n, d] for k, n, d in PRO_ITEMS}, ensure_ascii=False) + '\n</body>', 1))
    print('editions: 全景版 %d 页，专业版 %d 页' % (len(FREE), len(PRO_ITEMS)))

def main():
    for k, fn in LITE.items():
        w(os.path.join(SITE, k, 'index.html'), lite_html(open(os.path.join(PRO, k, 'index.html')).read()))
        data = json.dumps(fn(rd(os.path.join(PRO, k, 'data', 'latest.json'))), ensure_ascii=False, separators=(',', ':'))
        ch = w(os.path.join(SITE, k, 'data', 'latest.json'), data)
        print('tiers: %-5s 精简版%s' % (k, '已更新' if ch else '无变化'))
    editions()
    try:
        subprocess.run(['git', '-C', ROOT, 'add', 'pro', os.path.join('site', 'pro')] + [os.path.join('site', k) for k, _ in FREE], check=False, capture_output=True)
    except Exception:
        pass

if __name__ == '__main__':
    main()
