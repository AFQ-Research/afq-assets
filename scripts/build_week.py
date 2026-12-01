"""谷哥看美股 · 本周市场日历生成器。
用法：python3 build_week.py events.json 输出目录
产出：
  calendar_<周一>.png        X 用竖图 1080x1350（2 倍清晰度）
  afq-week-<周一>.ics         本周日历（存档，供下载）
  afq-sub-<令牌>.ics          同内容，固定文件名（自动更新订阅用，只在周报和欢迎邮件里给出，不放网页）
  index.html                 网站 /week/ 页面（列表 + 下载 + 订阅 + 单条加入 Google 日历）
所有时间按美东（America/New_York）。网站地址：dashboard.afqresearch.com/week"""
import datetime as dt, hashlib, html, json, os, subprocess, sys, tempfile, urllib.parse

src, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
W = json.load(open(src, encoding="utf-8"))
EV = W["events"]
WD = "一二三四五六日"
HOST = "dashboard.afqresearch.com"
SITE = f"https://{HOST}/week/"
BRAND = "谷哥看美股 · afqresearch.com"
monday = W["week_start"]
SUB_FILE = "afq-sub-64277ad0.ics"  # 订阅文件名固定不变，改了会让已订阅的读者失效；只在周报和欢迎邮件里给出，不放网页
TH = W.get("themes", {})


def d(s): return dt.date.fromisoformat(s)
def md(s): x = d(s); return f"{x.month}/{x.day}"
def wd(s): return "周" + WD[d(s).weekday()]
def esc(s): return html.escape(str(s), quote=True)


def key(e): return (e["date"], "00:00" if e.get("allday") else e["time"])
EV.sort(key=key)
days = []
for e in EV:
    if not days or days[-1][0] != e["date"]:
        days.append((e["date"], []))
    days[-1][1].append(e)

# ---------- ICS ----------
def ics_text(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    b, out = line.encode("utf-8"), []
    while len(b) > 73:
        cut = 73
        while (b[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(b[:cut].decode()); b = b[cut:]
    out.append(b.decode())
    return "\r\n ".join(out)


stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AFQ Research//谷哥看美股 本周市场日历//ZH", "CALSCALE:GREGORIAN",
     "METHOD:PUBLISH", f"X-WR-CALNAME:谷哥看美股 · 本周美股日历", "X-WR-TIMEZONE:America/New_York",
     f"X-WR-CALDESC:{ics_text('每周一更新：美股本周的宏观数据、财报与重大事件。' + BRAND)}",
     "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H",
     "BEGIN:VTIMEZONE", "TZID:America/New_York",
     "BEGIN:STANDARD", "DTSTART:19701101T020000", "RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU", "TZOFFSETFROM:-0400", "TZOFFSETTO:-0500", "TZNAME:EST", "END:STANDARD",
     "BEGIN:DAYLIGHT", "DTSTART:19700308T020000", "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU", "TZOFFSETFROM:-0500", "TZOFFSETTO:-0400", "TZNAME:EDT", "END:DAYLIGHT",
     "END:VTIMEZONE"]
for i, e in enumerate(EV):
    uid = f"{e['date']}-" + hashlib.sha1(e["title"].encode()).hexdigest()[:12] + "@afqresearch.com"
    L += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}"]
    if e.get("allday"):
        end = d(e.get("end", e["date"])) + dt.timedelta(days=1)
        L += [f"DTSTART;VALUE=DATE:{d(e['date']):%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}", "TRANSP:TRANSPARENT"]
    else:
        h, m = map(int, e["time"].split(":"))
        st = dt.datetime.combine(d(e["date"]), dt.time(h, m)); en = st + dt.timedelta(minutes=30)
        L += [f"DTSTART;TZID=America/New_York:{st:%Y%m%dT%H%M%S}", f"DTEND;TZID=America/New_York:{en:%Y%m%dT%H%M%S}",
              "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{ics_text(e['title'])}", "TRIGGER:-PT15M", "END:VALARM"]
    L += ["SUMMARY:" + ics_text(("★ " if e.get("star") else "") + "【谷哥看美股】" + e["title"]),
          "DESCRIPTION:" + ics_text(f"{e['cat']}｜{e['why']}\n\n本周日历：{SITE}\n{BRAND}"),
          f"CATEGORIES:{ics_text(e['cat'])}", f"URL:{SITE}", "END:VEVENT"]
L.append("END:VCALENDAR")
ics = "\r\n".join(fold(x) for x in L) + "\r\n"
for name in (f"afq-week-{monday}.ics", SUB_FILE):
    open(os.path.join(outdir, name), "w", encoding="utf-8", newline="").write(ics)

# ---------- 共用样式 ----------
CAT = {"数据": "#22d3ee", "财报": "#e8b45a", "事件": "#a78bfa"}
RANGE = f"{md(W['week_start'])}–{md(W['week_end'])}"


def tlabel(e):
    if e.get("tl"):
        return e["tl"]
    if e.get("allday"):
        return "全天" if not e.get("end") else f"至{wd(e['end'])}"
    return e["time"]

# ---------- PNG（X 竖图）----------
rows = ""
for date, es in days:
    rows += f'<div class="dayblk"><div class="dl2"><b>{wd(date)}</b><span>{md(date)}</span></div><div class="evs">' + (f'<div class="th">{esc(TH[date])}</div>' if TH.get(date) else "")
    for e in es:
        rows += (f'<div class="ev{" star" if e.get("star") else ""}"><div class="t">{esc(tlabel(e))}</div>'
                 f'<div class="c" style="--c:{CAT.get(e["cat"], "#94a3b8")}">{esc(e["cat"])}</div>'
                 f'<div class="x"><div class="ti">{esc(e["title"])}</div><div class="w">{esc(e["why"])}</div></div></div>')
    rows += '</div></div>'
png_html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1080px;height:1350px;overflow:hidden;background:#080e1a;color:#e2e8f0;font-family:"Noto Sans CJK SC",sans-serif;position:relative}}
.grid{{position:absolute;inset:0;background-image:linear-gradient(rgba(148,163,184,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.05) 1px,transparent 1px);background-size:64px 64px}}
.glow{{position:absolute;inset:0;background:radial-gradient(600px circle at 6% 6%,rgba(0,229,255,.08),transparent 60%),radial-gradient(560px circle at 96% 98%,rgba(232,180,90,.06),transparent 60%)}}
.site{{position:absolute;right:36px;top:20px;font-size:17px;color:#64748b}}
h1{{position:absolute;left:36px;right:36px;top:44px;font-size:44px;line-height:1.2;font-weight:900;color:#f8fafc;letter-spacing:.5px;white-space:nowrap}}
.sub{{position:absolute;left:36px;top:110px;display:flex;gap:14px;align-items:center;font-size:18px;color:#94a3b8}}
.pill{{border:1.5px solid #22d3ee;color:#67e8f9;border-radius:999px;padding:2px 14px;font-size:17px;box-shadow:0 0 12px rgba(34,211,238,.35)}}
.lg{{display:flex;gap:16px;margin-left:6px}} .lg i{{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:6px}}
.list{{--s:1;position:absolute;left:36px;right:36px;top:156px;border:1.5px solid rgba(148,163,184,.2);border-radius:14px;background:linear-gradient(180deg,rgba(30,41,59,.5),rgba(15,23,42,.75));padding:4px 22px}}
.dayblk{{display:grid;grid-template-columns:96px 1fr;border-bottom:1px solid rgba(148,163,184,.22)}} .dayblk:last-child{{border-bottom:0}}
.dl2{{padding-top:calc(14px*var(--s))}} .dl2 b{{display:block;font-size:calc(26px*var(--s));color:#f8fafc;line-height:1.2}} .dl2 span{{font:600 calc(18px*var(--s)) "DejaVu Sans",sans-serif;color:#64748b}}
.ev{{display:grid;grid-template-columns:84px 56px 1fr;gap:12px;align-items:start;padding:calc(11px*var(--s)) 0;border-bottom:1px solid rgba(148,163,184,.08)}} .evs .ev:last-child{{border-bottom:0}}
.t{{font:700 calc(20px*var(--s)) "DejaVu Sans","Noto Sans CJK SC",sans-serif;color:#cbd5e1;padding-top:3px;white-space:nowrap}}
.c{{font-size:calc(15px*var(--s));color:var(--c);border:1.5px solid var(--c);border-radius:6px;text-align:center;padding:1px 0;margin-top:4px}}
.ti{{font-size:calc(25px*var(--s));font-weight:700;color:#f1f5f9;line-height:1.3}} .w{{font-size:calc(19px*var(--s));color:#a3b0c2;margin-top:3px;line-height:1.4}}
.star{{background:linear-gradient(90deg,rgba(255,90,78,.15),transparent 75%);margin-left:-12px;padding-left:9px;border-left:3px solid #ff5a4e}}
.star .ti{{color:#ff8a80}}
.th{{font-size:calc(17px*var(--s));color:#7fa6c4;padding:calc(14px*var(--s)) 0 0;line-height:1.3}} .th+.ev{{padding-top:calc(7px*var(--s))}}
.take{{position:absolute;left:36px;right:36px;bottom:82px;font-size:21px;line-height:1.45;color:#e2e8f0}}
.take em{{font-style:normal;color:#e8b45a;font-weight:700}}
.dl{{position:absolute;left:36px;bottom:44px;font-size:19px;font-weight:700;color:#67e8f9}}
.foot{{position:absolute;left:36px;right:36px;bottom:12px;display:flex;justify-content:space-between;font-size:15px}}
.foot span:first-child{{color:#3c5069;letter-spacing:.5px}} .foot span:last-child{{color:#78879b}}
.wm{{position:absolute;inset:-400px;transform:rotate(-18deg);display:flex;flex-wrap:wrap;gap:80px 130px;align-content:flex-start;padding:40px;pointer-events:none}}
.wm span{{font-size:24px;color:rgba(255,255,255,.035);white-space:nowrap}}
</style></head><body><div class="grid"></div><div class="glow"></div>
<div class="site">afqresearch.com</div>
<h1>{esc(W["headline"])}</h1>
<div class="sub"><span class="pill">THIS WEEK / {RANGE}</span><span>美东时间</span>
<span class="lg"><span><i style="background:#22d3ee"></i>数据</span><span><i style="background:#e8b45a"></i>财报</span><span><i style="background:#a78bfa"></i>事件</span><span><i style="background:#ff5a4e"></i>重点</span></span></div>
<div class="list">{rows}</div>
<div class="take">{esc(W["takeaway"])}<br><em>{esc(W.get("next", ""))}</em></div>
<div class="dl">▸ 一键存入日历：{HOST}/week</div>
<div class="foot"><span>AFQ RESEARCH · 这是框架观察，不是投资建议</span><span>{BRAND}</span></div>
<div class="wm">{"".join("<span>谷哥看美股  afqresearch.com</span>" for _ in range(70))}</div>
<script>{{const h=document.querySelector('h1');let f=44;while(h.scrollWidth>h.clientWidth&&f>30){{f-=1;h.style.fontSize=f+'px'}}}}{{const l=document.querySelector('.list'),tk=document.querySelector('.take');let s=1;while(l.getBoundingClientRect().bottom>tk.getBoundingClientRect().top-14&&s>0.72){{s-=0.02;l.style.setProperty('--s',s)}}document.body.dataset.s=s.toFixed(2)}}</script>
</body></html>'''

png = os.path.join(outdir, f"calendar_{monday}.png")
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "c.html"); open(p, "w", encoding="utf-8").write(png_html)
    chrome = next(c for c in ("google-chrome", "chromium", "chromium-browser") if subprocess.run(["which", c], capture_output=True).returncode == 0)
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    "--window-size=1080,1350", f"--screenshot={png}", "file://" + p], check=True, capture_output=True, timeout=60)
# 检查列表是否超出画面
probe = png_html.replace("</body>", "<script>document.title=Math.round(document.querySelector('.list').getBoundingClientRect().bottom)+'/'+document.body.dataset.s</script></body>")
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "c.html"); open(p, "w", encoding="utf-8").write(probe)
    r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--window-size=1080,1350", "--dump-dom", "file://" + p], capture_output=True, text=True, timeout=60)
    import re
    m = re.search(r"<title>([\d./]+)</title>", r.stdout)
    bottom = m.group(1) if m else "?"

# ---------- 网站页面 ----------
def gcal(e):
    if e.get("allday"):
        end = d(e.get("end", e["date"])) + dt.timedelta(days=1)
        dates = f"{d(e['date']):%Y%m%d}/{end:%Y%m%d}"
    else:
        h, m_ = map(int, e["time"].split(":")); st = dt.datetime.combine(d(e["date"]), dt.time(h, m_))
        dates = f"{st:%Y%m%dT%H%M%S}/{st + dt.timedelta(minutes=30):%Y%m%dT%H%M%S}"
    q = {"action": "TEMPLATE", "text": "【谷哥看美股】" + e["title"], "dates": dates, "ctz": "America/New_York",
         "details": f"{e['why']}\n\n{SITE}\n{BRAND}"}
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(q)

items = ""
for date, es in days:
    items += f'<h3><b>{wd(date)}</b> {md(date)}' + (f'<span class="th">{esc(TH[date])}</span>' if TH.get(date) else "") + '</h3><ul>'
    for e in es:
        items += (f'<li class="{"star" if e.get("star") else ""}"><span class="t">{esc(tlabel(e))}</span>'
                  f'<span class="c" style="--c:{CAT.get(e["cat"], "#94a3b8")}">{esc(e["cat"])}</span>'
                  f'<span class="x"><b>{esc(e["title"])}</b><i>{esc(e["why"])}</i></span>'
                  f'<a class="g" href="{esc(gcal(e))}" target="_blank" rel="noopener">+ Google 日历</a></li>')
    items += "</ul>"
page = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>本周美股日历 {RANGE} · 谷哥看美股</title>
<meta name="description" content="{esc(W['headline'])}">
<meta property="og:title" content="本周美股日历 {RANGE} · 谷哥看美股"><meta property="og:description" content="{esc(W['headline'])}">
<meta property="og:image" content="{SITE}calendar_{monday}.png"><meta name="twitter:card" content="summary_large_image">
<style>
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:#080e1a;color:#e2e8f0;font:16px/1.55 "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;
background-image:linear-gradient(rgba(148,163,184,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(148,163,184,.05) 1px,transparent 1px);background-size:64px 64px}}
main{{max-width:860px;margin:0 auto;padding:28px 18px 48px}}
.top{{display:flex;justify-content:space-between;color:#64748b;font-size:14px}} .top a{{color:#94a3b8;text-decoration:none}}
h1{{font-size:clamp(26px,4.4vw,38px);line-height:1.2;margin:18px 0 10px;color:#f8fafc}}
.sub{{color:#94a3b8;font-size:15px}} .pill{{display:inline-block;border:1.5px solid #22d3ee;color:#67e8f9;border-radius:999px;padding:1px 12px;font-size:13px;margin-right:8px}}
.btns{{display:flex;flex-wrap:wrap;gap:12px;margin:22px 0 8px}}
.btn{{display:inline-flex;align-items:center;min-height:46px;padding:0 20px;border-radius:10px;font-weight:700;text-decoration:none}}
.b1{{background:#22d3ee;color:#04202a}} .b2{{border:1.5px solid #22d3ee;color:#67e8f9}} .b3{{border:1.5px solid rgba(148,163,184,.45);color:#e2e8f0}}
.hint{{font-size:13px;color:#64748b}}
.card{{margin-top:22px;border:1.5px solid rgba(148,163,184,.2);border-radius:12px;background:linear-gradient(180deg,rgba(30,41,59,.45),rgba(15,23,42,.72));padding:4px 20px 14px}}
h3{{margin:16px 0 4px;padding-bottom:6px;border-bottom:1px solid rgba(148,163,184,.22);font-size:15px;color:#64748b;font-weight:600}} h3 b{{font-size:19px;color:#f8fafc;margin-right:6px}} h3 .th{{margin-left:12px;color:#7fa6c4;font-weight:400}}
ul{{list-style:none;margin:0;padding:0}}
li{{display:grid;grid-template-columns:64px 48px minmax(0,1fr) auto;gap:10px;align-items:start;padding:10px 0;border-bottom:1px solid rgba(148,163,184,.08)}}
.t{{font-weight:600;color:#cbd5e1;white-space:nowrap}} .c{{font-size:12px;color:var(--c);border:1px solid var(--c);border-radius:5px;text-align:center;margin-top:3px}}
.x b{{display:block;color:#f1f5f9;font-size:17px}} .x i{{display:block;font-style:normal;color:#94a3b8;font-size:14.5px}}
.g{{font-size:13px;color:#67e8f9;text-decoration:none;white-space:nowrap;border:1px solid rgba(34,211,238,.4);border-radius:8px;padding:4px 10px;margin-top:2px}}
li.star{{border-left:3px solid #ff5a4e;padding-left:10px;margin-left:-13px;background:linear-gradient(90deg,rgba(255,90,78,.12),transparent 70%)}} li.star .x b{{color:#ff8a80}}
.take{{margin-top:22px;font-size:17px}} .take em{{font-style:normal;color:#e8b45a;font-weight:700}}
.img{{margin-top:26px}} .img img{{width:100%;max-width:540px;border-radius:10px;border:1px solid rgba(148,163,184,.2)}}
footer{{margin-top:36px;display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;font-size:13px;color:#64748b}} footer a{{color:#94a3b8}}
@media(max-width:600px){{li{{grid-template-columns:54px minmax(0,1fr)}} .c{{display:none}} .g{{grid-column:2;justify-self:start}}}}
</style></head><body><main>
<div class="top"><a href="https://afqresearch.com">谷哥看美股 · AFQ Research</a><a href="https://afqresearch.com">afqresearch.com</a></div>
<h1>{esc(W["headline"])}</h1>
<div class="sub"><span class="pill">THIS WEEK / {RANGE}</span>美东时间 · 每周一更新</div>
<div class="btns"><a class="btn b1" href="afq-week-{monday}.ics" download>⬇ 下载本周日历（.ics）</a>
<a class="btn b2" href="https://newsletter.afqresearch.com/subscribe">订阅周报，获取自动更新日历</a>
<a class="btn b3" href="https://x.com/intent/follow?screen_name=GrantJiao" target="_blank" rel="noopener">关注 @GrantJiao</a></div>
<div class="hint">苹果日历、Outlook：打开下载的 .ics 即可一次加入全部。Google 日历：在电脑网页版"设置 → 导入和导出"中导入 .ics，可一次加入全部；手机上可用每条右侧的按钮单独加入。不想每周回来下载？免费订阅《谷哥看美股》周报，欢迎邮件里有一次订阅、每周自动更新的日历链接。</div>
<div class="card">{items}</div>
<p class="take">{esc(W["takeaway"])} <em>{esc(W.get("next", ""))}</em></p>
<footer><span>AFQ RESEARCH · 这是框架观察，不是投资建议</span><span>谷哥看美股 · <a href="https://x.com/GrantJiao">@GrantJiao</a> · <a href="https://newsletter.afqresearch.com">Newsletter</a></span></footer>
</main></body></html>'''
open(os.path.join(outdir, "index.html"), "w", encoding="utf-8").write(page)
print(json.dumps({"png": png, "list_bottom_px": bottom, "limit_px": "take-14", "events": len(EV)}, ensure_ascii=False))
