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
    # 期货隐含的各月利率曲线不放（只给概率和累计幅度这类衍生读数）。
    # 2026-12-09 分层表：全景版 = 利率路径、官员光谱、讲话与褐皮书原文链接（加上指数当前读数和决议事实）；
    # 鸽鹰指数的拆解（每人评分数字、区间、人数）、历史、解读、讲话要点、纪要摘要和褐皮书摘要都在专业版。
    o = pick(d, ['updated', 'built', 'asof_market', 'asof_speech', 'policy', 'fomc', 'tally26', 'tally27', 'effr', 'path', 'headline', 'watch'])
    o['index'] = pick(d['index'], ['value', 'stance', 'date'])
    o['speech'] = [r[:4] + [None, r[5], '', r[7] if len(r) > 7 else None] for r in d['speech'][-6:]]
    o['meet'] = [{k: v for k, v in m.items() if k != 'gist'} for m in d['meet']]
    o['beige'] = dict(pick(d['beige'], ['date', 'url']), rows=[])
    o['noscore'] = True
    o['cal'] = d['cal'][:6]
    o['people'] = [pick(p, ['name', 'role', 'v26', 'v27', 'score', 'date', 'stale']) for p in d['people']]
    return o

def lite_labor(d):
    o = {k: v for k, v in d.items() if k not in ('alt', 'turns', 'pillars')}
    o['pillars'] = [pick(p, ['key', 'name', 'score', 'tone']) for p in d['pillars']]
    return o

def lite_macro(d):
    o = pick(d, ['asof', 'built'])  # “接下来的看点”与日历页重复，不放（2026-12-09）
    # 2026-12-09 分层表：全景版只给事实与现状——周度得分（与 X 周图同口径）、钟摆读数、所处象限；
    # 得分依据、钟摆特征与转向条件、象限的分项信号和解读、历史走势都在专业版
    q = d.get('quad') or {}
    if q: o['quad'] = pick(q, ['month', 'code', 'quadrant', 'cells'])
    # 全景版只给周度得分（每周最后一个交易日收盘，与 X 周图同口径）；评述去掉提到日度得分的半句，避免和周度得分打架
    def st(k, v):
        if v >= 30: return ('风险偏低' if k == 'equity' else '偏多'), 1
        if v <= -30: return ('风险偏高' if k == 'equity' else '偏空'), -1
        return '中性', 0
    o['panel'] = []
    for p in d['panel']:
        wk = p.get('weekly') or [[d['asof'], p['score']]]
        v = wk[-1][1]; sn, tn = st(p['key'], v)
        o['panel'].append(dict(key=p['key'], name=p['name'], score=v, stance=sn, tone=tn, hist=[[x[0][5:], x[1]] for x in wk[-2:]]))
    o['wasof'] = (d['panel'][0].get('weekly') or [[d['asof']]])[-1][0]
    o['cycle'] = pick(d['cycle'], ['reading', 'label', 'posture', 'asof'])
    more = []  # 其他看板的当前读数，取自各自已发布的数据
    try:
        s = rd(os.path.join(SITE, 'stress', 'data', 'latest.json'))['summary']; v = s['avg']
        c = '#ff5a4e' if v >= 8.5 else '#ff8a5c' if v >= 6.5 else '#e8b45a' if v >= 4.5 else '#7ec8f0' if v >= 2.5 else '#3ddc97'
        x = rd(os.path.join(SITE, 'stress', 'data', 'latest.json'))
        o['stress'] = dict(avg=v, level=s['level'], asof=x['asof'], groups=x['groups'])  # 2026-12-09：压力并入跨资产看板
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

def lite_stress(d):
    # 2026-12-09 分层表：全景版只给平均分、档位和四组读数；16 个指标、走势、5/20 日变化、分位和解读都在专业版
    o = pick(d, ['built', 'asof', 'groups'])
    o['summary'] = pick(d['summary'], ['avg', 'level', 'n'])
    return o

def full_labor(d):
    # 劳动力：全景版是完整版，只有换档条件留在专业版（2026-12-09 Grant）
    return {k: v for k, v in d.items() if k != 'turns'}

def lite_liquidity(d):
    # 全景版（2026-12-13）：指数读数与档位、六个关键读数、美联储与财政部的事实和接下来的节点；
    # 分项得分、指数走势、转向条件、解读，以及各条的标签和点评都在专业版。货币基金一条（Crane 数据）不放
    o = pick(d, ['built', 'asof', 'asof_week', 'asof_day', 'iorb', 'tiles', 'hist'])  # 指数走势 2026-12-13 起放进全景版
    o['index'] = pick(d['index'], ['value', 'level'])
    o['headline'] = re.sub(r'：.*$', '', d['headline']) + '：' + '，'.join(
        '%s %s %s' % (t['label'], t['value'], t['unit']) for t in d['tiles'] if t['k'] in ('res', 'rrp'))
    o['fund'] = [pick(x, ['id', 'topic', 'reading', 'date', 'src', 'url']) for x in d['fund'] if x['id'] in ('rmp', 'refund', 'buyback', 'dates')]
    return o

def lite_inflation(d):
    # 全景版（2026-12-13 Grant：一屏显示，预测放专业版）：方向指数读数与档位、离 2% 目标多远、温度读数、接下来的发布日期；
    # 下一次数据的实时预测与误差、调查预警、方向指数分项、走势、转向条件和解读都在专业版。series.json（原始序列）不复制到线上
    o = pick(d, ['built', 'asof', 'asof_m', 'target', 'gap', 'groups', 'cal'])
    o['headline'] = d.get('headline_lite') or d['headline']
    o['index'] = pick(d['index'], ['value', 'level'])
    return o

LITE = {'inflation': lite_inflation, 'liquidity': lite_liquidity, 'stress': lite_stress, 'fed': lite_fed, 'labor': full_labor, 'macro': lite_macro}  # macro 最后：它的“其他读数”引用其余看板
FULL_HTML = {'labor'}  # 这些看板的全景版页面 = 完整版页面（只去掉版本注释）

def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = open(path).read() if os.path.exists(path) else None
    if old != text: open(path, 'w').write(text)
    return old != text

# ---------------- 两个版本：AFQ 投研看板 · 全景版（免费）/ 专业版（付费） ----------------
# 全景版：site/<看板>/（订阅者可看）；专业版：site/pro/<看板>/（门禁只放行专业版用户）。
# 菜单：全景版的看板平铺；“专业版 ▾”下拉列出专业版栏目。非专业版用户点下拉里的项目，弹出说明窗，不跳转。
SHOW_PRO = False  # 2026-12-09 Grant：专业版暂不公开——菜单、首页、说明窗都不出现专业版；/pro/ 门禁照旧，只有专业版口令能看
FREE = [('fed', '美联储'), ('liquidity', '流动性'), ('inflation', '通胀'), ('labor', '劳动力'), ('macro', '跨资产'), ('aifund', 'AI 融资'), ('trust', 'AI 体检'), ('week', '日历'), ('record', '记录')]  # 菜单顺序（2026-12-09 Grant；2026-12-30 加 AI 融资压力、大模型六维体检）
REDIRECT = {'stress': '/macro/#stress'}  # 2026-12-09：压力并入跨资产看板；/stress/ 只留数据（给跨资产页、记录页、首页用），页面转过去
PRO_ITEMS = [  # key, 栏目名, 一句话（仓库里已有的才列；新栏目逐项加在这里）
    ('macro', 'AFQ 跨资产看板', '四类资产逐项信号、得分依据与转向条件，周期钟摆 17 项清单与证据'),
    ('stress', 'AFQ 跨资产压力热力图', '信用、波动、趋势、周期四组 16 项指标在两年里的分位'),
    ('fed', '美联储观察 · 专业版', '鸽鹰指数一年走势、每次讲话的评分、本轮会议周期统计、期货隐含利率曲线'),
    ('liquidity', 'AFQ 流动性观察 · 专业版', '三个分项得分、转向条件，以及美联储与财政部各条的点评'),
    ('inflation', 'AFQ 通胀观察 · 专业版', '下一次 CPI、PCE 的实时预测与历史误差、调查偏离预警，方向指数的分项、走势与转向条件'),
    ('labor', '劳动力市场观察 · 专业版', '全景版全部内容，加上四个分项的换档条件'),
]
TITLE = {'aifund': 'AFQ AI 融资压力指数', 'trust': 'AFQ 大模型六维体检', 'macro': 'AFQ 跨资产看板', 'fed': '美联储观察', 'labor': '劳动力市场观察', 'stress': 'AFQ 跨资产压力热力图', 'week': '本周美股日历', 'liquidity': 'AFQ 流动性观察', 'inflation': 'AFQ 通胀观察'}

def nav(active, pro):
    a = ['<a%s href="/%s/">%s</a>' % (' class="on"' if (k == active and not pro) else '', k, n) for k, n in FREE]
    if not SHOW_PRO:
        return '<nav>' + ''.join(a) + '</nav>'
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


# ---------------- 墨金 G1（2026-12-09 定稿，见项目文档《看板设计指引-墨金G1》） ----------------
# 已按 G1 重写的页面在 <html> 上带 class="g1"（例如宏观页），不再套外观层。
# 其余页面：生成时先把旧配色逐个换成 G1 配色（G1_MAP，只换颜色和图表字体，不动数据和逻辑），再追加 G1_SKIN 外观层。
G1_FONTS = '<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;700;900&family=Noto+Sans+SC:wght@400;500&family=Bodoni+Moda:ital,wght@1,900&family=Playfair+Display:ital,wght@0,700;0,900;1,700&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">'
G1_MAP = [
    ('#0a1120', '#100f0d'), ('#080e1a', '#100f0d'), ('#0d0f14', '#100f0d'), ('#111318', '#100f0d'), ('#15171c', '#100f0d'),
    ('#0e1729', '#17150f'), ('#111c31', '#17150f'), ('#23262e', '#1f1c15'), ('#04202a', '#100f0d'),
    ('#eef2f7', '#ece6d8'), ('#f8fafc', '#ece6d8'), ('#e2e8f0', '#ece6d8'), ('#f3f4f6', '#ece6d8'),
    ('#c9d3e0', '#c8c0b0'), ('#d6d6d2', '#d8d1c2'), ('#b9bdc6', '#b8b0a0'), ('#b9bcc6', '#b8b0a0'), ('#a4a8b3', '#a39a89'),
    ('#8a98ad', '#9a9282'), ('#8b8f9a', '#8a8272'), ('#94a3b8', '#8a8272'), ('#7d818c', '#7a7365'),
    ('#5d6b80', '#6f685b'), ('#64748b', '#6f685b'), ('#6c6f77', '#6f685b'), ('#4a4d55', '#4a453b'),
    ('#ff5a4e', '#d27a5c'), ('#ff6b5e', '#d27a5c'), ('#ff7a70', '#d27a5c'), ('#ff8a5c', '#d27a5c'), ('#ff8a4c', '#d27a5c'), ('#ff7a45', '#d27a5c'),
    ('#3ddc97', '#8fb38a'),
    ('#22d3ee', '#c9a96a'), ('#7ee8f8', '#c9a96a'), ('#1f9bb0', '#c9a96a'), ('#e8b45a', '#c9a96a'),
    ('#a78bfa', '#b08ca8'), ('#7ec8f0', '#7f9cb5'), ('#7eb0f0', '#7f9cb5'), ('#5b8def', '#7f9cb5'),
    ('#f4f4f2', '#ece6d8'), ('#ecece9', '#ece6d8'), ('#e5e7eb', '#ece6d8'), ('#d6d8de', '#d8d1c2'), ('#9a9ea9', '#9a9282'),
    ('rgba(255,255,255,', 'rgba(236,230,216,'),
    ('rgba(148,163,184,', 'rgba(236,230,216,'), ('rgba(226,232,240,', 'rgba(236,230,216,'),
    ('rgba(34,211,238,', 'rgba(201,169,106,'), ('rgba(232,180,90,', 'rgba(201,169,106,'),
    ('rgba(255,90,78,', 'rgba(210,122,92,'), ('rgba(255,138,92,', 'rgba(210,122,92,'), ('rgba(61,220,151,', 'rgba(143,179,138,'),
    ('rgba(9,13,22,', 'rgba(16,15,13,'), ('rgba(9,14,24,', 'rgba(16,15,13,'), ('rgba(9,16,28,', 'rgba(16,15,13,'), ('rgba(5,9,18,', 'rgba(10,9,7,'),
    ("'DejaVu Sans,Noto Sans SC,system-ui'", "'IBM Plex Mono,Noto Sans SC,monospace'"), ("'DejaVu Sans,system-ui'", "'IBM Plex Mono,monospace'"),
    ("'Noto Sans SC,system-ui'", "'Noto Sans SC,sans-serif'"),
    # 鸽鹰色阶：鸽 = 灰蓝，中性 = 暖灰，鹰 = 金到陶红
    ('rgba(74,120,201,', 'rgba(127,156,181,'), ('rgba(185,189,198,', 'rgba(138,130,114,'), ('rgba(214,93,56,', 'rgba(210,122,92,'),
    ('[[0,[74,120,201]],[35,[142,178,234]],[50,[185,189,198]],[68,[227,154,69]],[100,[214,93,56]]]',
     '[[0,[95,125,160]],[35,[127,156,181]],[50,[138,130,114]],[68,[201,169,106]],[100,[210,122,92]]]'),
]
G1_SKIN = r"""/*EDITION*/
:root{--bg:#100f0d;--bg-raise:#17150f;--bg-hover:#1f1c15;--ink:#ece6d8;--ink-2:#9a9282;--ink-3:#6f685b;--gold:#c9a96a;--gold-line:rgba(201,169,106,.45);--gold-faint:rgba(201,169,106,.18);--grid:rgba(236,230,216,.08);--bull:#8fb38a;--bear:#d27a5c;--neutral:#8a8272;
 --f-title:"Noto Serif SC","Noto Serif CJK SC","Songti SC",serif;--f-body:"Noto Sans SC","Noto Sans CJK SC","PingFang SC",sans-serif;--f-num:"Playfair Display",serif;--f-hero:"Bodoni Moda","Playfair Display",serif;--f-mono:"IBM Plex Mono",ui-monospace,monospace;
 --ink2:#b8b0a0;--mut:#9a9282;--dim:#6f685b;--rule:rgba(236,230,216,.08);--rule2:rgba(201,169,106,.18);--red:#d27a5c;--green:#8fb38a;--cyan:#c9a96a;--amber:#c9a96a;--pro:#c9a96a}
html{background:var(--bg)}
body{background:radial-gradient(ellipse at 15% 0%,#1d1a15 0%,var(--bg) 50%) fixed;color:var(--ink);font-family:var(--f-body)}
body::before,body::after{content:"";position:fixed;pointer-events:none;z-index:60}
body::before{inset:12px;border:1px solid var(--gold-line)}body::after{inset:17px;border:1px solid var(--gold-faint)}
.num{font-family:var(--f-mono)!important;font-variant-numeric:tabular-nums}
.serif,h1,h2,h3{font-family:var(--f-title)}
.wrap{padding-left:52px;padding-right:52px}
.mast{border-bottom:0;padding-top:14px}
.mast .wrap{min-height:44px;height:auto;gap:28px;background:linear-gradient(var(--gold-line),var(--gold-line)) bottom/calc(100% - 104px) 1px no-repeat}
.logo{align-items:baseline;gap:12px}
.logo b{font:900 17px/1 var(--f-title);letter-spacing:4px;color:var(--ink)}
.logo span{font:400 11px/1 var(--f-mono);letter-spacing:3px;color:var(--gold);text-transform:uppercase}
.mast nav{gap:22px;font:400 12px/1 var(--f-mono);letter-spacing:2px;align-items:center}
.mast nav>a{color:var(--ink-2);padding:6px 0;border-bottom:1px solid transparent}
.mast nav>a.on{color:var(--gold);border-bottom-color:var(--gold)}
.cta{display:inline-flex;align-items:center;height:30px;padding:0 14px;border:1px solid var(--gold);border-radius:2px;color:var(--gold);font:400 11px/1 var(--f-mono);letter-spacing:2px}
.cta:hover{background:var(--gold);color:var(--bg)}
.lead{border-bottom:1px solid var(--gold-line);padding:14px 0 12px}
.kicker{font:400 11px/1.6 var(--f-mono)!important;letter-spacing:2px;text-transform:uppercase;color:var(--gold)!important}
.kicker .ed{color:var(--ink-2);margin-right:14px}.kicker .ed b{font-weight:400;color:var(--ink)}html.is-pro .kicker .ed b{color:var(--gold)}
.lead h1{font:700 20px/1.45 var(--f-title)!important;color:var(--ink);letter-spacing:.5px}
.deck{color:var(--ink-2);font-size:12.5px}
.stamp{font:400 11px/1.8 var(--f-mono);letter-spacing:1.5px;color:var(--ink-2)}
.stamp b{font:400 14px/1.4 var(--f-mono)!important;color:var(--ink)!important;letter-spacing:1px}
/* 卡片 → 无底色无圆角，顶部一条金线 */
.card{background:none!important;border:0!important;border-top:1px solid var(--gold-line)!important;border-radius:0!important;box-shadow:none!important;padding:12px 0 10px!important}
.cols,.cols2,.cols3,.grid4{column-gap:32px!important}
.card .idx{position:static!important;display:block;background:none!important;padding:0!important;margin-bottom:4px;font:400 11px/1 var(--f-mono)!important;letter-spacing:2px;color:var(--gold)!important}
.sec{border-bottom:1px solid var(--grid);padding-bottom:6px;margin-bottom:10px}
.sec h2{font:700 16px/1.4 var(--f-title)!important;color:var(--ink)}
.sec h2 small{font:400 10.5px/1.6 var(--f-mono)!important;letter-spacing:.5px;color:var(--ink-2)!important}
.sec a{font-family:var(--f-mono)!important;letter-spacing:1px;color:var(--gold)!important}
.st{border-radius:2px!important;font:400 11px/1.6 var(--f-mono)!important;letter-spacing:1px;background:transparent!important}
.foot-note{color:var(--ink-3)!important;font-size:11px!important}
.nextl li b{font-family:var(--f-mono);font-weight:400;color:var(--gold)!important}
.subs{border-top:1px solid var(--gold-line)!important;border-bottom:0!important;padding:12px 0!important}
.subs b{font:700 15px/1.5 var(--f-title)}
details{border-top:1px solid var(--gold-faint);border-bottom:0!important;padding:8px 0!important}
summary{font:400 11px/1.8 var(--f-mono);letter-spacing:2px;color:var(--ink-2)}
footer{border-top:1px solid var(--gold-line);padding:14px 0 40px!important;font:400 11px/1.6 var(--f-body)!important;color:var(--ink-3)!important;letter-spacing:.5px}
.tip{background:var(--bg-raise)!important;border:1px solid var(--gold-line)!important;border-radius:0!important;font-family:var(--f-mono)!important;color:var(--ink)!important}
.ibig b,.big,.lv b{font-family:var(--f-num)!important;font-weight:900!important;font-variant-numeric:lining-nums}
/* 按钮、胶囊 → 细边框直角 */
.btn,.xlink,.excl,.tag,.bcard .go b,.sh i,.st,.pill,button{border-radius:2px!important}
.btn{min-height:36px!important;font:400 12px/1 var(--f-mono)!important;letter-spacing:2px}
.b1{background:transparent!important;border:1px solid var(--gold)!important;color:var(--gold)!important}.b1:hover{background:var(--gold)!important;color:var(--bg)!important}
.card{--c:var(--gold)!important}
.bcard:hover,.bcard:focus-visible{transform:none!important;box-shadow:none!important;background:var(--bg-hover)!important}
.sh i{font-family:var(--f-mono)!important}
@media(min-width:1281px){.grid4{grid-template-columns:repeat(4,minmax(0,1fr))!important}}
/* 美联储：官员光谱行距收紧，全景版一屏 */
.ppl li{padding:1px 0!important}
svg text{font-family:var(--f-mono)}
@media(max-width:680px){.wrap{padding-left:18px;padding-right:18px}.mast .wrap{background-size:calc(100% - 36px) 1px;flex-wrap:wrap}}
@media(max-width:480px){body::before{inset:0 0 auto 0;height:0;border:0;border-top:2px solid var(--gold)}body::after{display:none}.lead h1{font-size:17px!important}}
footer.g1f{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:10px 24px}
footer.g1f .wm{display:flex;align-items:baseline;gap:14px}
footer.g1f .wm b{font:900 16px/1 var(--f-title);letter-spacing:4px;color:var(--ink)}
footer.g1f .wm span{font:400 11px/1 var(--f-mono);letter-spacing:3px;color:var(--gold)}
footer.g1f .fr{font-size:11px;color:var(--ink-3)}
/*END EDITION*/"""
G1_MENU = r"""/*EDITION*/
.pbtn{border-radius:2px!important;border-color:var(--gold-line)!important;font:400 12px/20px var(--f-mono)!important;letter-spacing:2px;padding:2px 10px!important}
.prodd.on .pbtn,.pbtn:hover{background:var(--gold)!important;color:var(--bg)!important}
.pmenu{background:var(--bg-raise)!important;border:1px solid var(--gold-line)!important;border-radius:0!important;box-shadow:none!important;text-transform:none;letter-spacing:0}
.pmenu .ph{font:700 15px/1.5 var(--f-title)!important;border-bottom-color:var(--gold-line)!important}
.pmenu .ph small{font:400 10px/1.8 var(--f-mono)!important;letter-spacing:2px;color:var(--ink-2)!important}
.pmenu .pi{border-radius:0!important;border-left:2px solid transparent}
.pmenu .pi:hover{background:var(--bg-hover)!important;border-left-color:var(--gold)}
.pmenu .pi b{font:700 14px/1.6 var(--f-title)!important}
.pmenu .pi span{font:400 12px/1.6 var(--f-body)!important;color:var(--ink-2)!important}
.pmenu .pf{font:400 10px/1.8 var(--f-mono)!important;letter-spacing:2px;border-top-color:var(--gold-faint)!important}
.pmodal{background:rgba(10,9,7,.8)!important}
.pmodal .box{background:var(--bg-raise)!important;border:1px solid var(--gold-line)!important;border-radius:0!important;outline:1px solid var(--gold-faint);outline-offset:-6px;padding:28px 28px 24px!important}
.pmodal .tag{border-radius:0!important;border:0!important;padding:0!important;font:400 11px/1 var(--f-mono)!important;letter-spacing:2px}
.pmodal h3{font:900 22px/1.4 var(--f-title)!important}
.pmodal .why{border-top-color:var(--gold-faint)!important}
.pmodal .soon{border-radius:2px!important;background:transparent!important;border:1px solid var(--gold);font:400 11px/1 var(--f-mono)!important;letter-spacing:2px;height:32px!important}
/*END EDITION*/"""

G1_FOOT = '<footer class="g1f"><div class="wm"><b>谷哥财经观察</b></div><span class="fr">框架观察，不是投资建议 · afqresearch.com</span></footer>'

def g1(html):
    """非 G1 页面：换色、加字体、追加外观层（可重复运行，结果不变）。"""
    if 'class="g1' in html[:400]:
        return html
    for a, b in G1_MAP:
        html = html.replace(a, b)
    if 'family=IBM+Plex+Mono' not in html:
        html = html.replace('</head>', G1_FONTS + '\n</head>', 1)
    html = re.sub(r'(<a class="logo"[^>]*><b>谷哥财经观察</b>)<span>[^<]*</span>', r'\1', html, count=1)
    html = re.sub(r'<footer>.*?</footer>', G1_FOOT, html, count=1, flags=re.S)
    return html.replace('</style>', G1_SKIN + '\n</style>', 1)

YT = 'https://www.youtube.com/@gugecaijing'  # 2026-12-30：各看板页右上角入口改为 YouTube 频道

def dress(html, key, pro):
    html, n = re.subn(r'<nav>.*?</nav>', lambda m: nav(key, pro), html, count=1, flags=re.S)
    html = re.sub(r'<a class="cta" href="[^"]*"[^>]*>[^<]*</a>', '<a class="cta" href="%s" target="_blank" rel="noopener">YouTube ↗</a>' % YT, html, count=1)
    if not n: sys.exit('STOP: no <nav> in ' + key)
    html = re.sub(r'<script>/\*EDITION\*/.*?</script>\n?', '', html, flags=re.S)
    html = re.sub(r'<script></script>\n?', '', html)
    html = re.sub(r'/\*EDITION\*/.*?/\*END EDITION\*/\n?', '', html, flags=re.S)
    html = html.replace('</style>', PRO_CSS + '\n</style>', 1)
    html = html.replace('</style>', G1_MENU + '\n</style>', 1)
    if key == 'week':  # 日历分类：数据用灰蓝，和财报的金色分开
        html = html.replace('#22d3ee', '#7f9cb5')
    html = g1(html)
    if SHOW_PRO or pro:
        js = PRO_JS % json.dumps({k: [n, d] for k, n, d in PRO_ITEMS}, ensure_ascii=False)
        html = html.replace('</body>', js + '\n</body>', 1)
    ed = '<span class="ed">AFQ 投研看板 · <b>%s</b></span>' % ('专业版' if pro else '全景版')
    html = re.sub(r'<p class="kicker">(?:<span class="ed">.*?</span>)?', '<p class="kicker">' + ed, html, count=1)
    if pro:
        html = html.replace('<html lang="zh-CN">', '<html lang="zh-CN" class="is-pro">', 1)
    return html


HOME_SKIN = r"""/*EDITION*/
:root{--bg:#100f0d;--ink:#ece6d8;--ink-2:#9a9282;--gold:#c9a96a;--gold-line:rgba(201,169,106,.45);--gold-faint:rgba(201,169,106,.18);
 --f-title:"Noto Serif SC","Noto Serif CJK SC","Songti SC",serif;--f-body:"Noto Sans SC","Noto Sans CJK SC","PingFang SC",sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,monospace}
body{background:#100f0d!important;font-family:var(--f-body)}
body::before,body::after{content:"";position:fixed;pointer-events:none;z-index:60}
body::before{inset:12px;border:1px solid var(--gold-line)}body::after{inset:17px;border:1px solid var(--gold-faint)}
.serif{font-family:var(--f-title)!important;font-weight:900!important;letter-spacing:1px}
.tick{font-family:var(--f-mono)!important}
input[type=email]{background:transparent!important;color:var(--ink)!important;border:0!important;border-bottom:1px solid var(--gold)!important;padding:0 4px!important}
input[type=email]::placeholder{color:#6f685b}
input:focus{outline:0!important;border-bottom-width:2px!important}
button[type=submit]{background:transparent!important;border:1px solid var(--gold)!important;color:var(--gold)!important;border-radius:2px!important;font:400 13px/1 var(--f-mono)!important;letter-spacing:3px;margin-left:12px}
button[type=submit]:hover{background:var(--gold)!important;color:var(--bg)!important}
@media(max-width:480px){body::before{inset:0 0 auto 0;height:0;border:0;border-top:2px solid var(--gold)}body::after{display:none}}
/*END EDITION*/"""

def home():
    """afqresearch.com 订阅页（site/home/）：换 G1 配色、字体和外框。叙事线金色，真相线象牙白。"""
    p = os.path.join(SITE, 'home', 'index.html')
    h = open(p).read()
    h = re.sub(r'/\*EDITION\*/.*?/\*END EDITION\*/\n?', '', h, flags=re.S)
    h = h.replace('#22d3ee', '#ece6d8').replace('rgba(34,211,238,', 'rgba(236,230,216,')
    for a, b in G1_MAP:
        h = h.replace(a, b)
    if 'family=IBM+Plex+Mono' not in h:
        h = h.replace('</head>', G1_FONTS + '\n</head>', 1)
    w(p, h.replace('</style>', HOME_SKIN + '\n</style>', 1))

def editions():
    import shutil
    for k, n, d in PRO_ITEMS:
        src = os.path.join(PRO, k)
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
    h = g1(h.replace('</style>', G1_MENU + '\n</style>', 1))
    if SHOW_PRO:
        h = h.replace('</body>', PRO_JS % json.dumps({k: [n, d] for k, n, d in PRO_ITEMS}, ensure_ascii=False) + '\n</body>', 1)
    w(hub, h)
    home()
    print('editions: 全景版 %d 页，专业版 %d 页' % (len(FREE), len(PRO_ITEMS)))


# ---------------- 读数公开记录 /record/ ----------------
# 每周一行（周 = 跨资产周度得分的周末日期），第一次生成时写入，之后不再改写；
# 各项读数取生成那一刻各看板已发布的最新值，并记下各自的数据日期。
REC = os.path.join(SITE, 'record', 'data', 'latest.json')

def record():
    try:
        m = rd(os.path.join(SITE, 'macro', 'data', 'latest.json'))
    except Exception as e:
        print('  (record: no macro data: %s)' % e); return
    wk = m.get('wasof')
    if not wk: return
    R = rd(REC) if os.path.exists(REC) else {'rows': []}
    if any(r['week'] == wk for r in R['rows']):
        return
    row = dict(week=wk, xa={p['key']: p['score'] for p in m['panel']}, made=__import__('datetime').date.today().isoformat())
    c = m.get('cycle') or {}
    if c.get('reading') is not None: row['cycle'] = dict(v=c['reading'], asof=c.get('asof'))
    for key, path, get in (
            ('stress', ('stress',), lambda d: (d['summary']['avg'], d['asof'])),
            ('fed', ('fed',), lambda d: (d['index']['value'], d['index'].get('date'))),
            ('labor', ('labor',), lambda d: (d['index']['value'], d.get('asof_week')))):
        try:
            v, a = get(rd(os.path.join(SITE, *path, 'data', 'latest.json'))); row[key] = dict(v=v, asof=a)
        except Exception as e:
            print('  (record: no %s: %s)' % (key, e))
    try:
        x = rd(os.path.join(SITE, 'liquidity', 'data', 'latest.json'))
        row['liq'] = dict(v=x['index']['value'], asof=x['asof'])
    except Exception as e:
        print('  (record: no liquidity: %s)' % e)
    try:  # 通胀方向指数（2026-12-13 上线）
        x = rd(os.path.join(SITE, 'inflation', 'data', 'latest.json'))
        row['infl'] = dict(v=x['index']['value'], asof=x['asof'])
    except Exception as e:
        print('  (record: no inflation: %s)' % e)
    # 反身性阶段暂不公开（2026-12-09），不进公开记录
    R['rows'].append(row); R['rows'].sort(key=lambda r: r['week'])
    R['built'] = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')
    w(REC, json.dumps(R, ensure_ascii=False, separators=(',', ':')))
    print('record: 新增 %s 一行' % wk)

def main():
    for k, fn in LITE.items():
        src = open(os.path.join(PRO, k, 'index.html')).read()
        if k in FULL_HTML:  # 全景版 = 完整版：保留 L2 段，去掉只在精简版的 L1 段
            src = re.sub(r'<!--P-->.*?<!--/P-->\n?', '', src, flags=re.S)  # <!--P--> 段只在专业版
            src = re.sub(r'<!--L1:.*?-->\n?', '', src, flags=re.S).replace('<!--L2-->', '').replace('<!--/L2-->', '')
        else:
            src = lite_html(src)
        if k in REDIRECT:
            u = REDIRECT[k]
            src = ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
                   '<meta http-equiv="refresh" content="0; url=%s"><link rel="canonical" href="%s"><title>AFQ 跨资产看板</title></head>'
                   '<body><p><a href="%s">跨资产压力已并入 AFQ 跨资产看板 →</a></p><script>location.replace("%s"+location.search+"%s")</script></body></html>\n') % (u, u, u, u.split('#')[0], '#' + u.split('#')[1] if '#' in u else '')
        w(os.path.join(SITE, k, 'index.html'), src)
        data = json.dumps(fn(rd(os.path.join(PRO, k, 'data', 'latest.json'))), ensure_ascii=False, separators=(',', ':'))
        ch = w(os.path.join(SITE, k, 'data', 'latest.json'), data)
        print('tiers: %-5s 精简版%s' % (k, '已更新' if ch else '无变化'))
    editions()
    record()
    try:  # 英文站 AFQ Pro（2026-12-16 起）：由专业版数据 + content/en/text 英文文字生成，不从中文翻译；出错只报告，不影响中文版发布
        import build_en_pro, build_en_site
        build_en_pro.main()
        build_en_site.main()
    except Exception as e:
        print('WARN(en): 英文站生成出错：%s' % e)
    try:
        subprocess.run(['git', '-C', ROOT, 'add', 'pro', os.path.join('site', 'pro')] + [os.path.join('site', k) for k, _ in FREE] + [os.path.join('site', k) for k in REDIRECT] + [os.path.join('site', 'en-site'), os.path.join('site', 'en-app')], check=False, capture_output=True)
    except Exception:
        pass

if __name__ == '__main__':
    main()
