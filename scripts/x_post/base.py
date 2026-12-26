"""X 帖图公共底版：米白新版（规格见项目文档《claude/帖图模板-米白新版》）。
page(标签, 标题, 导语, 主体 HTML, 来源, css="") 返回整页 HTML；shot(html, 输出.png) 用无头 Chrome 截成 1200×675（2 倍）。
主体区可用宽 1088px、高约 400px。标题只点名话题，全用墨色。"""
import base64, os, shutil, subprocess, tempfile

BG, INK, SUB, MUT = "#F4EFE6", "#24211E", "#4A433B", "#6E655A"
RED, GREEN, GOLD = "#A8412B", "#2E5A50", "#C9A24B"
GRID = "rgba(36,33,30,.12)"
BRAND = "谷哥财经观察"
AVATAR = "data:image/jpeg;base64," + base64.b64encode(
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatar.jpg"), "rb").read()).decode()


def page(tag, title, dek, body, source, css="", pill="数据"):
    return f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
*{{box-sizing:border-box}} body{{margin:0}} .serif{{font-family:"Noto Serif CJK SC",serif}}
.pg{{width:1200px;height:675px;padding:36px 56px 24px;background:{BG};color:{INK};font-family:"Noto Sans CJK SC",sans-serif;display:flex;flex-direction:column;position:relative;overflow:hidden}}
.hd{{display:flex;justify-content:space-between;align-items:center;font-size:16px;letter-spacing:3px;color:{MUT}}}
.pill{{background:{INK};color:{BG};font-size:15px;letter-spacing:1px;padding:4px 12px;border-radius:999px}}
h1{{font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:44px;line-height:1.2;margin:8px 0 0}}
.dek{{font-size:19px;line-height:1.55;color:{SUB};margin-top:8px}}
.bd{{flex:1;min-height:0;margin-top:16px}}
.wm{{position:absolute;left:50%;top:56%;transform:translate(-50%,-50%) rotate(-12deg);white-space:nowrap;font-family:"Noto Serif CJK SC",serif;font-weight:900;font-size:96px;letter-spacing:16px;color:rgba(36,33,30,.06);pointer-events:none}}
.ft{{display:flex;justify-content:space-between;align-items:center;border-top:1.5px solid {INK};padding-top:10px;font-size:13px;color:{MUT}}}
.sg{{display:flex;align-items:center;gap:10px;font-family:"Noto Serif CJK SC",serif;font-size:22px;color:{INK}}} .sg img{{width:34px;height:34px;border-radius:50%}}
{css}</style></head><body><div class="pg">
<div class="hd"><span>{tag}</span><span class="pill">{pill}</span></div><h1>{title}</h1><div class="dek">{dek}</div>
<div class="bd">{body}</div><div class="wm">{BRAND}</div>
<div class="ft"><div class="sg"><img src="{AVATAR}" alt="">{BRAND}</div><div>{source}｜不是投资建议</div></div>
</div></body></html>'''


def shot(html, out):
    out = os.path.abspath(out)
    chrome = next(c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c))
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "card.html")
        open(p, "w", encoding="utf-8").write(html)
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--virtual-time-budget=4000", "--force-device-scale-factor=2", "--window-size=1200,675",
                        f"--screenshot={out}", "file://" + p], check=True, capture_output=True, timeout=90)
    return out
