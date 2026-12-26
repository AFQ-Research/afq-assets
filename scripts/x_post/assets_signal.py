"""四类资产信号周图（米白新版）。
用法：python3 assets_signal.py YYYY-MM-DD 股票 债券 商品 美元 [--prev 股票,债券,商品,美元] [输出.png]"""
import sys
from base import page, shot, BG, INK, SUB, MUT, RED, GREEN, GRID

args, prev = sys.argv[1:], None
if "--prev" in args:
    i = args.index("--prev"); prev = [round(float(x)) for x in args[i + 1].split(",")]; del args[i:i + 2]
date, scores = args[0], [round(float(x)) for x in args[1:5]]
out = args[5] if len(args) > 5 else f"assets_signal_{date}.png"
NAMES = ["股票", "债券", "大宗商品", "美元"]


def stance(i, s):
    if s >= 30: return ("风险偏低" if i == 0 else "偏多"), GREEN
    if s <= -30: return ("风险偏高" if i == 0 else "偏空"), RED
    return "中性", INK


fmt = lambda v: f"+{v}" if v > 0 else str(v).replace("-", "−")
pos = lambda v: (max(-100, min(100, v)) + 100) / 2  # −100…100 → 0…100%
rows, n = "", {RED: 0, INK: 0, GREEN: 0}
for i, s in enumerate(scores):
    lab, c = stance(i, s); n[c] += 1
    a, b = sorted((pos(0), pos(s)))
    mark = chg = ""
    if prev:
        p = prev[i]; plab = stance(i, p)[0]
        mark = f'<i class="pv" style="left:{pos(p)}%"></i>'
        chg = ("较上周持平" if s == p else f"较上周 {fmt(s - p)}") + (f"<br>上周为{plab}" if plab != lab else "")
    rows += (f'<div class="r"><div class="nm">{NAMES[i]}</div><div class="n" style="color:{c}">{fmt(s)}</div>'
             f'<div class="tr"><b style="left:{a}%;width:{b - a}%;background:{c}"></b>{mark}</div>'
             f'<div class="tg" style="color:{c};border-color:{c}">{lab}</div><div class="ch">{chg}</div></div>')
ticks = "".join(f'<span style="left:{pos(v)}%">{fmt(v)}</span>' for v in (-100, -30, 0, 30, 100))
lines = "".join(f'<i style="left:{pos(v)}%;border-left:{st}"></i>' for v, st in
                ((-30, f"1.5px dashed {MUT}"), (0, f"1.5px solid {INK}"), (30, f"1.5px dashed {MUT}")))
G = "grid-template-columns:112px 96px 1fr 104px 132px;column-gap:20px"
css = f'''.r{{display:grid;{G};align-items:center;height:76px;border-bottom:1px solid {GRID}}}
.nm{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:25px}}
.n{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:40px;line-height:1;text-align:right}}
.tr{{position:relative;height:24px}} .tr b{{position:absolute;top:0;height:24px}}
.pv{{position:absolute;top:-6px;height:36px;width:4px;margin-left:-2px;background:{BG};border:1.5px solid {INK}}}
.tg{{border:1.5px solid;text-align:center;font-size:17px;font-weight:700;padding:3px 0}}
.ch{{font-size:16px;line-height:1.45;color:{SUB}}}
.wrap{{position:relative}} .ax{{display:grid;{G};height:26px}} .ax div{{position:relative;grid-column:3;font-size:15px;color:{MUT}}}
.ax span{{position:absolute;transform:translateX(-50%)}}
.ov{{position:absolute;inset:26px 0 0;display:grid;{G};pointer-events:none}} .ov div{{grid-column:3;position:relative}} .ov i{{position:absolute;top:0;bottom:0}}
.nt{{font-size:15px;line-height:1.6;color:{SUB};margin-top:10px}} .key{{display:inline-block;width:4px;height:14px;border:1.5px solid {INK};margin:0 5px -2px 0;box-sizing:content-box}}'''
body = (f'<div class="wrap"><div class="ax"><div>{ticks}</div></div><div class="ov"><div>{lines}</div></div>{rows}</div>'
        f'<div class="nt">' + ('<i class="key"></i>为上周位置。' if prev else "") +
        '得分是该类全部指标信号的平均值 ×100：+30 以上偏多，−30 以下偏空，中间为中性。股票得分只对波动和回撤有区分度，不判断涨跌方向，所以写作风险偏高、风险偏低。</div>')
dek = "，".join(f"{n[c]} 类{w}" for c, w in ((RED, "偏空或风险偏高"), (INK, "中性"), (GREEN, "偏多或风险偏低")) if n[c]) + "。"
shot(page(f"周度 · 跨资产 · {date.replace('-', '.')}", "四类资产信号", dek, body,
          f"数据：AFQ 跨资产看板，截至 {date} 收盘", css), out)
print(out, dek)
