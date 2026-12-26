"""财报速评配图（米白新版）。用法：python3 earnings.py 数据.json 输出.png
数据.json：
{"ticker":"MU","date":"YYYY-MM-DD","title":"标题：点名公司和季度，例如 Micron 第一财季财报","dek":"一句导语，≤ 50 字",
 "est_by":"LSEG 一致预期",
 "rows":[{"name":"营收","actual":"…","est":"…","beat":1}, …],            最多 6 行；beat：1 超预期，-1 不及，0 持平或无预期
 "metric":{"name":"关键指标名","unit":"亿美元","points":[["25Q1",数字], …]},  4–8 个季度，最后一个是本季
 "cards":[{"n":"−3.2%","t":"盘后股价（17:05 美东）","tone":-1},{"n":"…","t":"…","tone":0}],   两张
 "source":"公司新闻稿、LSEG","quote_time":"17:05"}"""
import html, json, sys
from base import page, shot, INK, SUB, MUT, RED, GREEN, GRID

D = json.load(open(sys.argv[1], encoding="utf-8"))
esc = lambda s: html.escape(str(s))
tone = lambda k: {1: GREEN, -1: RED}.get(k, INK)
word = {1: "超预期", -1: "不及预期", 0: "—"}
rows = "".join(f'<tr><td class="k">{esc(r["name"])}</td><td class="a" style="color:{tone(r.get("beat", 0))}">{esc(r["actual"])}</td>'
               f'<td>{esc(r.get("est") or "—")}</td><td style="color:{tone(r.get("beat", 0))}">{word[r.get("beat", 0)]}</td></tr>' for r in D["rows"][:6])
m = D["metric"]; P = m["points"][-8:]; W, H, B, T = 540, 236, 28, 26
hi, lo = max(0, *(v for _, v in P)), min(0, *(v for _, v in P))
B += 22 if lo < 0 else 0  # 有负值时给下方数字留位置
y = lambda v: T + (H - T - B) * (hi - v) / ((hi - lo) or 1)
step = W / len(P); bw = min(54, step * .62); svg = ""
for i, (q, v) in enumerate(P):
    x, last = step * i + (step - bw) / 2, i == len(P) - 1
    top, h = min(y(v), y(0)), abs(y(v) - y(0))
    svg += (f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{INK if last else "#B9B0A2"}"/>'
            f'<text x="{x + bw / 2:.1f}" y="{(top - 7) if v >= 0 else (top + h + 17):.1f}" text-anchor="middle" font-size="16" font-weight="{700 if last else 400}" fill="{INK if last else SUB}">{f"{v:,g}".replace("-", "−")}</text>'
            f'<text x="{x + bw / 2:.1f}" y="{H - 6}" text-anchor="middle" font-size="15" fill="{MUT}">{esc(q)}</text>')
svg += f'<line x1="0" x2="{W}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="{INK}" stroke-width="1.5"/>'
cards = "".join(f'<div><div class="cn" style="color:{tone(c.get("tone", 0))}">{esc(c["n"])}</div><div class="ct">{esc(c["t"])}</div></div>' for c in D["cards"][:2])
css = f'''.g{{display:grid;grid-template-columns:500px 540px;column-gap:48px;height:100%}}
.s{{font-size:16px;font-weight:700;color:{INK};padding-bottom:8px;border-bottom:1.5px solid {INK}}} .s small{{font-size:15px;font-weight:400;color:{MUT};margin-left:8px}}
table{{border-collapse:collapse;width:100%;font-size:18px;color:{SUB}}} th{{font-size:15px;font-weight:400;color:{MUT};text-align:right;padding:8px 0 4px}}
td{{text-align:right;height:54px;border-bottom:1px solid {GRID};white-space:nowrap}} td.k,th:first-child{{text-align:left}} td.k{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:20px;color:{INK}}}
td.a{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:25px}}
.cs{{display:grid;grid-template-columns:1fr 1fr;column-gap:28px;border-top:1px solid {GRID};padding-top:12px;margin-top:8px}}
.cn{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:36px;line-height:1.15}} .ct{{font-size:16px;line-height:1.45;color:{SUB};margin-top:4px}}'''
body = (f'<div class="g"><div><div class="s">实际与预期<small>预期：{esc(D["est_by"])}</small></div><table><tr><th></th><th>实际</th><th>预期</th><th>对比</th></tr>{rows}</table></div>'
        f'<div><div class="s">{esc(m["name"])}<small>{esc(m["unit"])}</small></div><svg width="{W}" height="{H}" style="display:block;margin-top:6px;font-family:Noto Sans CJK SC">{svg}</svg><div class="cs">{cards}</div></div></div>')
shot(page(f'财报 · {esc(D["ticker"])} · {D["date"].replace("-", ".")}', esc(D["title"]), esc(D["dek"]), body,
          f'数据：{esc(D["source"])}｜盘后报价截至 {esc(D["quote_time"])} 美东', css), sys.argv[2])
print(sys.argv[2])
