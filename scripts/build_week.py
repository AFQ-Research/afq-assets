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
# 版式与 /macro/、/labor/ 一致：深蓝夜底、细线分隔、角标卡片、14px 正文
BASE_CSS = """:root{--bg:#0a1120;--ink:#eef2f7;--ink2:#c9d3e0;--mut:#8a98ad;--dim:#5d6b80;--rule:rgba(148,163,184,.16);--rule2:rgba(148,163,184,.28);--red:#ff5a4e;--green:#3ddc97;--cyan:#22d3ee;--amber:#e8b45a}
*{box-sizing:border-box;margin:0;padding:0;min-width:0}
body{background:var(--bg);color:var(--ink2);font:14px/1.6 "Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;overflow-x:clip}
.num{font-family:"DejaVu Sans","SF Pro Text","Segoe UI",system-ui,sans-serif;font-variant-numeric:tabular-nums}
.serif{font-family:"Noto Serif SC","Songti SC",serif}
a{color:inherit}
.wrap{max-width:1360px;margin:0 auto;padding:0 28px}
.mast{border-bottom:1px solid var(--rule2)}
.mast .wrap{display:flex;align-items:center;gap:18px;height:46px}
.logo{display:flex;align-items:baseline;gap:8px;text-decoration:none;white-space:nowrap}
.logo b{font-size:16px;color:var(--ink)}
.logo span{font-size:12px;color:var(--mut)}
.mast nav{display:flex;gap:16px;margin-left:auto;font-size:13px}
.mast nav a{color:var(--mut);text-decoration:none}
.mast nav a:hover{color:var(--ink)}
.mast nav{margin-left:28px}.mast nav a.on{color:var(--ink)}
.cta{margin-left:auto;padding:4px 12px;border:1px solid var(--cyan);border-radius:999px;color:#7ee8f8;text-decoration:none;font-size:13px;white-space:nowrap}
.cta:hover{background:rgba(34,211,238,.1)}
.lead{padding:16px 0 12px;border-bottom:1px solid var(--rule);display:grid;grid-template-columns:1fr auto;gap:6px 32px;align-items:end}
.kicker{font-size:12px;color:var(--cyan)}
.lead h1{font-size:clamp(20px,2vw,26px);line-height:1.35;color:var(--ink);font-weight:700;text-wrap:balance}
.lead h1 .r{color:var(--red)}.lead h1 .a{color:var(--amber)}.lead h1 .c{color:var(--cyan)}
.deck{grid-column:1;color:var(--mut);font-size:13px}
.stamp{grid-row:1/span 3;grid-column:2;text-align:right;font-size:12px;color:var(--dim);line-height:1.7}
.stamp b{display:block;font-size:20px;color:var(--ink);font-weight:500}
.cols{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr) minmax(0,1fr);gap:14px;margin-top:14px}
.stack{display:flex;flex-direction:column;gap:14px}
.card{--c:var(--cyan);--k:14px;--t:1.5px;position:relative;display:flex;flex-direction:column;padding:14px 18px 14px;border-radius:3px;
 border:1px solid rgba(148,163,184,.07);
 background:
  linear-gradient(var(--c),var(--c)) top left/var(--k) var(--t) no-repeat,
  linear-gradient(var(--c),var(--c)) top left/var(--t) var(--k) no-repeat,
  linear-gradient(var(--c),var(--c)) top right/var(--k) var(--t) no-repeat,
  linear-gradient(var(--c),var(--c)) top right/var(--t) var(--k) no-repeat,
  linear-gradient(var(--c),var(--c)) bottom left/var(--k) var(--t) no-repeat,
  linear-gradient(var(--c),var(--c)) bottom left/var(--t) var(--k) no-repeat,
  linear-gradient(var(--c),var(--c)) bottom right/var(--k) var(--t) no-repeat,
  linear-gradient(var(--c),var(--c)) bottom right/var(--t) var(--k) no-repeat,
  radial-gradient(120% 60% at 0 0,color-mix(in srgb,var(--c) 7%,transparent),transparent 70%),
  rgba(148,163,184,.025)}
.card .idx{position:absolute;top:-8px;right:18px;padding:0 6px;background:var(--bg);font:500 10.5px/16px "DejaVu Sans Mono",ui-monospace,monospace;letter-spacing:.12em;color:var(--c)}
.card.c1{--c:#22d3ee}.card.c2{--c:#e8b45a}.card.c3{--c:#3ddc97}.card.c4{--c:#ff7a70}.card.c5{--c:#94a3b8}
.sec{display:flex;align-items:baseline;justify-content:space-between;gap:10px;margin-bottom:8px}
.sec h2{font-size:15px;color:var(--ink);font-weight:700}
.sec h2 small{font-size:12px;color:var(--mut);font-weight:400;margin-left:8px}
.subs{border-top:1px solid var(--rule);display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding:16px 0;border-bottom:1px solid var(--rule)}
.subs b{color:var(--ink);font-size:15px}
.subs span{color:var(--mut);font-size:13px;margin-left:10px}
details{padding:12px 0;color:var(--mut);font-size:12.5px;border-bottom:1px solid var(--rule)}
summary{cursor:pointer;color:var(--ink2);font-size:13px}
details p{margin-top:8px;max-width:980px}
footer{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:12px 0 28px;font-size:12px;color:var(--dim)}
"""
WEEK_CSS = """
.cols{grid-template-columns:minmax(0,1.85fr) minmax(0,1fr)}
.side>.card:last-child{flex:1}
.pic{display:block;flex:1;min-height:200px;position:relative;margin-top:2px}
.pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;object-position:center top}
.side{display:flex;flex-direction:column;gap:14px}
.day{display:grid;grid-template-columns:64px minmax(0,1fr);gap:0 14px;padding:10px 0;border-top:1px solid var(--rule)}
.day:first-of-type{border-top:0;padding-top:2px}
.dh b{display:block;font-size:15px;color:var(--ink);font-weight:700;line-height:1.3}
.dh span{font-size:12px;color:var(--mut)}
.th{font-size:12.5px;color:#7fa6c4;margin-bottom:2px}
.ev{display:grid;grid-template-columns:50px 40px minmax(0,1fr) auto;gap:2px 10px;align-items:start;padding:5px 0}
.ev .t{font-size:13px;color:var(--ink2);padding-top:1px;white-space:nowrap}
.tag{font-size:11.5px;line-height:1.6;color:var(--c);border:1px solid color-mix(in srgb,var(--c) 55%,transparent);border-radius:4px;text-align:center;margin-top:1px}
.ev .x b{display:block;font-size:14px;color:var(--ink);font-weight:500;line-height:1.45}
.ev .x i{display:block;font-style:normal;font-size:12.5px;color:var(--mut);line-height:1.5}
.ev .g{font-size:11.5px;color:#7ee8f8;text-decoration:none;white-space:nowrap;border:1px solid rgba(34,211,238,.35);border-radius:999px;padding:0 8px;margin-top:2px;line-height:1.7}
.ev .g:hover{background:rgba(34,211,238,.1)}
.ev.star{margin-left:-10px;padding-left:8px;border-left:2px solid var(--red);background:linear-gradient(90deg,rgba(255,90,78,.09),transparent 70%)}
.ev.star .x b{color:#ff8a80}
.btn{display:flex;align-items:center;justify-content:center;min-height:38px;border-radius:999px;font-size:13.5px;font-weight:500;text-decoration:none;margin-top:8px}
.b1{background:var(--cyan);color:#04202a;font-weight:700}.b2{border:1px solid var(--cyan);color:#7ee8f8}.b3{border:1px solid var(--rule2);color:var(--ink2)}
.btn:hover{filter:brightness(1.1)}
.hint{font-size:12px;color:var(--dim);margin-top:10px;line-height:1.6}
.keys{list-style:none}
.keys li{display:grid;grid-template-columns:72px minmax(0,1fr);gap:0 10px;padding:6px 0;border-top:1px solid var(--rule);font-size:13px}
.keys li:first-child{border-top:0;padding-top:0}
.keys li b{color:var(--red);font-weight:500;font-size:12.5px}
.keys li span{color:var(--ink)}
.keys li i{grid-column:2;font-style:normal;font-size:12px;color:var(--mut)}
.nx{margin-top:10px;padding-left:10px;border-left:2px solid var(--amber);font-size:12.5px;color:var(--ink2)}
.legend{display:flex;gap:12px;font-size:12px;color:var(--mut);flex-wrap:wrap}
.legend i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:0}
@media(max-width:980px){.cols{grid-template-columns:1fr}.pic{min-height:0}.pic img{position:static;height:auto;max-width:420px}}
@media(max-width:680px){.wrap{padding:0 16px}.mast nav{display:none}.logo span{display:none}.lead{grid-template-columns:1fr}.stamp{grid-row:auto;grid-column:1;text-align:left}.stamp b{display:inline;font-size:14px;margin:0 4px}.card{padding:14px}
 .day{grid-template-columns:1fr}.dh{display:flex;gap:8px;align-items:baseline}.ev{grid-template-columns:46px minmax(0,1fr)}.ev .tag{display:none}.ev .g{grid-column:2;justify-self:start}.legend{display:none}}
"""
days_html = ""
for date, es in days:
    days_html += f'<div class="day"><div class="dh"><b>{wd(date)}</b><span class="num">{md(date)}</span></div><div>'
    if TH.get(date):
        days_html += f'<div class="th">{esc(TH[date])}</div>'
    for e in es:
        days_html += (f'<div class="ev{" star" if e.get("star") else ""}"><span class="t num">{esc(tlabel(e))}</span>'
                      f'<span class="tag" style="--c:{CAT.get(e["cat"], "#94a3b8")}">{esc(e["cat"])}</span>'
                      f'<span class="x"><b>{esc(e["title"])}</b><i>{esc(e["why"])}</i></span>'
                      f'<a class="g" href="{esc(gcal(e))}" target="_blank" rel="noopener" title="加入 Google 日历">+ 日历</a></div>')
    days_html += "</div></div>"
stars = [e for e in EV if e.get("star")]
keys_html = "".join(f'<li><b class="num">{wd(e["date"])} {esc(tlabel(e))}</b><span>{esc(e["title"])}</span><i>{esc(e["why"])}</i></li>' for e in stars)
legend = "".join(f'<span><i style="background:{c}"></i>{k}</span>' for k, c in CAT.items()) + '<span><i style="background:#ff5a4e"></i>重点</span>'
page = ('<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<title>本周美股日历 {RANGE} · 谷哥看美股</title>\n<meta name="description" content="{esc(W["headline"])}">\n'
        f'<meta property="og:title" content="本周美股日历 {RANGE} · 谷哥看美股"><meta property="og:description" content="{esc(W["headline"])}">\n'
        f'<meta property="og:image" content="{SITE}calendar_{monday}.png"><meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;700&display=swap" rel="stylesheet">\n'
        '<style>\n' + BASE_CSS + WEEK_CSS + '</style>\n</head>\n<body>\n'
        '<header class="mast"><div class="wrap">\n'
        '  <a class="logo" href="/"><b>谷哥看美股</b><span>AFQ Research · 用大师的眼光看宏观</span></a>\n'
        '  <nav><a href="/macro/">宏观</a><a href="/labor/">劳动力</a><a class="on" href="/week/">本周日历</a></nav>\n'
        '  <a class="cta" href="https://newsletter.afqresearch.com" target="_blank" rel="noopener">订阅周报</a>\n'
        '</div></header>\n<main class="wrap">\n'
        '  <section class="lead">\n    <p class="kicker">本周美股日历 · 美东时间</p>\n'
        f'    <h1 class="serif">{esc(W["headline"])}</h1>\n'
        f'    <p class="deck">{esc(W["takeaway"])}</p>\n'
        f'    <div class="stamp">本周<b class="num">{RANGE}</b>每周一早上更新</div>\n  </section>\n'
        '  <div class="cols">\n'
        f'    <section class="card c1" id="events"><span class="idx">01</span>\n      <div class="sec"><h2>本周事件<small>时间为美东，红色为本周重点</small></h2><div class="legend">{legend}</div></div>\n'
        f'      {days_html}\n    </section>\n'
        '    <div class="side">\n'
        '      <section class="card c2" id="save"><span class="idx">02</span>\n        <div class="sec"><h2>存入日历</h2></div>\n'
        f'        <a class="btn b1" href="afq-week-{monday}.ics" download>下载本周日历（.ics）</a>\n'
        '        <a class="btn b2" href="https://newsletter.afqresearch.com/subscribe" target="_blank" rel="noopener">订阅周报，获取自动更新的日历</a>\n'
        '        <a class="btn b3" href="https://x.com/intent/follow?screen_name=GrantJiao" target="_blank" rel="noopener">关注 @GrantJiao</a>\n'
        '        <p class="hint">苹果日历、Outlook：打开下载的 .ics 即可一次加入全部。Google 日历：在电脑网页版"设置 → 导入和导出"中导入 .ics；手机上可用每条右侧的「+ 日历」单独加入。不想每周回来下载？免费订阅《谷哥看美股》周报，欢迎邮件里有一次订阅、每周自动更新的日历链接。</p>\n'
        '      </section>\n'
        f'      <section class="card c4" id="keys"><span class="idx">03</span>\n        <div class="sec"><h2>本周重点</h2></div>\n        <ul class="keys">{keys_html}</ul>\n'
        + (f'        <p class="nx">{esc(W["next"])}</p>\n' if W.get("next") else "") +
        '      </section>\n'
        f'      <section class="card c3" id="image"><span class="idx">04</span>\n        <div class="sec"><h2>本周日历图<small>竖版，适合手机保存和转发</small></h2></div>\n'
        f'        <a class="pic" href="calendar_{monday}.png" target="_blank" rel="noopener"><img src="calendar_{monday}.png" alt="本周美股日历 {RANGE}" loading="lazy"></a>\n'
        '        <p class="hint">点图查看原图；长按或右键即可保存。</p>\n'
        '      </section>\n    </div>\n  </div>\n'
        '  <div class="subs" style="margin-top:14px"><div><b>每周日早上，一封邮件讲清这一周</b><span>《谷哥看美股》周报：只写看板上真正变了的东西。</span></div><a class="cta" href="https://newsletter.afqresearch.com" target="_blank" rel="noopener">免费订阅</a></div>\n'
        '  <footer><span>AFQ RESEARCH · 这是框架观察，不是投资建议</span><span>谷哥看美股 · <a href="https://x.com/GrantJiao">@GrantJiao</a> · <a href="https://newsletter.afqresearch.com">Newsletter</a></span></footer>\n'
        '</main>\n</body>\n</html>\n')
open(os.path.join(outdir, "index.html"), "w", encoding="utf-8").write(page)
print(json.dumps({"png": png, "list_bottom_px": bottom, "limit_px": "take-14", "events": len(EV)}, ensure_ascii=False))
