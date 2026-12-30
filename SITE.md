# afqresearch.com：一个域名，两个网站（2026-12-16 起）

| 地址 | 归属 | 文件 | 代码 |
|---|---|---|---|
| `afqresearch.com/` | 两个入口（左英文、右中文） | `site/root/index.html` | `worker/index.js` |
| `afqresearch.com/cn/` | 谷哥财经观察：周报订阅页 | `site/home/`（照旧由 build_home.py / build_tiers.py 生成） | `worker/cn.js` |
| `afqresearch.com/cn/dashboard/…` | 中文全景版看板（订阅者口令门禁） | `site/` 根下各看板（定时任务照旧写 `site/<看板>/`） | `worker/cn.js`：把 `/cn/dashboard/x` 映射到 `/x`，返回 HTML 时给站内绝对路径加前缀 |
| `afqresearch.com/en/…` | AFQ Research 英文站公开页 | `site/en-site/`（`scripts/build_en_site.py` 生成） | `worker/en.js` |
| `afqresearch.com/en/app/…` | 英文 Pro：登录后的完整看板 | `site/en-app/`（同上，英文全景页套纸色皮肤） | `worker/en.js`：用户名 + 密码 |
| `dashboard.afqresearch.com` | 旧中文看板地址 | — | 浏览器访问 302 到 `/cn/dashboard/`（带上已有 cookie 里的口令）；非浏览器请求（定时任务 WebFetch、日历 .ics 订阅）照旧直接服务；`/en/…` 301 到英文站对应公开页 |

- 两个站互不链接；cookie 分开：中文 `afq_sub`（Path=/cn/dashboard），英文 `afq_en`（Path=/en，HttpOnly）和 `afq_in`（只是显示用的标记）。
- 旧链接：主域名上的 `/macro/ /fed/ /labor/ …` 301 到 `/cn/dashboard/…`；`/floor.jpg` `/share.jpg` 仍指向订阅页的图（订阅页 HTML 里用的是根路径）。
- 以后的周报、欢迎信里的看板链接写 `https://afqresearch.com/cn/dashboard/<看板>/?k=<口令>`；旧的 dashboard 子域名链接也继续可用。

## 英文站 /en/（设计指引：Claude Doc "AFQ Research website design guidelines"）
- 英文站不设全景版：公开页只放专业版的切片，登录后（/en/app/）看完整的 AFQ Pro。2026-12-16 起英文内容不从中文翻译（原 build_en.py 和 scripts/en/*.tsv 已删除）。
- **AFQ Pro 页面**（手写的英文页面，直接改这些文件）：site/en-app/index.html（总览）、macro/、stress/、liquidity/、inflation/、fed/、labor/，公共样式和脚本在 site/en-app/assets/app.css、app.js（另引用公开站的 /en/assets/en.css）。
- **AFQ Pro 数据**：scripts/build_en_pro.py 把 pro/<看板>/data/latest.json 的数字 + 英文固定词（按字段 key 取，写在脚本里）+ content/en/text/<看板>.json 的英文文字，生成 site/en-app/<看板>/data/latest.json。输出里任何含中文的字符串一律去掉；缺英文文字的地方页面显示 "Update pending"。
- **英文文字** content/en/text/<看板>.json 由各看板的更新任务每次直接用英文写（不是翻译中文稿）：跨资产 macro、压力 stress、流动性 liquidity、通胀 inflation、美联储 fed、劳动力 labor。字段：headline、take，以及各看板自己的 panel / cycle / quad_note / fed_read / watch / turns / fund / pricing / people / speech（只给最近 12 条，键为 "日期|姓名"）/ meetings / beige / next_nfp。
- **公开页**：scripts/build_en_site.py 生成 site/en-site/（首页、/en/dashboards/ 六个切片页、Pro 介绍、About、法律页、登录页、图表），读数取自 site/en-app 的英文数据；读数公开记录取 site/record 的数字。
- 生成顺序：各更新任务 → build_tiers.py → build_en_pro.py → build_en_site.py，生成的 site/en-app、site/en-site 由 build_tiers 一并 git add。
- 图表：content/en/charts.json（最新在前），图片放 site/en-site/charts/img/。有图之后首页首屏自动换成最新一张图，导航出现 Charts。
- 账号：Cloudflare 机密变量 EN_USERS（python3 scripts/en_user.py <用户名> 生成一条）和 EN_SESSION_SECRET，都不进仓库。
- 本地预览：仓库根目录 .dev.vars（已在 .gitignore）写这两个变量，再 wrangler dev。
- 仓库公开时 site/en-app 在 GitHub 上谁都能看到；开始卖英文 Pro 之前要把仓库改成私有。

# 以下为 2026-12-16 之前的说明（中文看板部分仍然有效；地址以上表为准）


## 中文看板新增两页（2026-12-30）

- **AFQ AI 融资压力指数** `/cn/dashboard/aifund/`：`site/aifund/index.html` 手写页面，数据 `site/aifund/data/latest.json` 由 `node scripts/aifund/run.js <输入目录> site/aifund/data/latest.json [截止日]` 生成。计算引擎 `scripts/aifund/engine.js` 是私有看板（claude-artifacts 2da30e30…）`files/engine.js` 的原样拷贝，两边结果一致；改引擎时两处同步。输入目录放 36 个 FMP 文件（px_/mc_/bs_/cf_ 前缀，见 run.js 开头）和 cds_obs.json（私有看板同名数据集全文）。每周日由“AI融资压力看板”定时任务生成并提交。
- **AFQ 大模型六维体检** `/cn/dashboard/trust/`：`site/trust/index.html` 手写页面，数据由 `python3 scripts/build_trust.py` 从 `content/trust/calc.py` 生成（与私有看板 fc280e66… 的 calc.py 同一份，每周日的“六维体检”任务更新后拷进来）。不合成总分、不排名；页面必须保留“利益冲突”一段。
- 两页都在 `build_tiers.py` 的 FREE 菜单里（AI 融资、AI 体检），由 `dress()` 套菜单；`worker/cn.js` 的 DIRS 已加入 aifund、trust、track。
- 各看板页右上角入口从“往期周报”改为 YouTube 频道（`dress()` 统一替换）；看板首页“长文专栏”“策略研究”两节换成“YouTube 节目”（嵌入频道上传列表，自动显示最新一期），`build_home.py` 不再改看板首页。

## 主域名 afqresearch.com（2026-12-06 起由本 Worker 提供）
- `site/home/index.html`：周报免费订阅页（单页）。设计稿在 Claude 画布"谷哥看美股 · 订阅页改版"（改名前的画布名），改版时先改画布再转成这个文件。
- Worker 按域名分流：`afqresearch.com` 读 `site/home/`，不经过门禁；`www` 301 到主域名；主域名上的 /dashboard /macro /stress /labor /week 旧链接 301 到 dashboard 子域名。
- 订阅表单直接 POST 到 `https://newsletter.afqresearch.com/api/v1/free?nojs=true`（字段 email）。
- 动态部分由 `scripts/build_home.py` 生成（两个页面里 `<!-- BEGIN:x -->…<!-- END:x -->` 之间的内容，不要手改）：
  - `content/issues.json`：已发布周报，最新在前。订阅页首屏下方"最新一期 · 第 N 期《标题》"取第一条（2026-12-06 第二版改为极简风格后，不再展示样张和往期列表）。每周日定时任务"订阅页：周报发布后更新样张"自动追加新一期。
  - `content/columns.json`：长文专栏清单（博弈、投资人物、策略研究）。订阅页页脚的专栏链接和 dashboard 首页的专栏卡片都从这里生成，各指向最新一篇。新文章加在对应专栏 `articles` 末尾，再运行脚本。
  - 改完 json 运行 `python3 scripts/build_home.py`，提交 json 和两个 html。
- 看板门禁页的"免费订阅周报"按钮指向 afqresearch.com/#join。
- 前提：Cloudflare 后台把 afqresearch.com（和 www）作为自定义域名加到本 Worker（afq-dashboard）上。

## 地址规则
每个看板一个路径：`dashboard.afqresearch.com/<看板>/`，模块用 `#<id>` 直达（如 `/macro/#cycle`、`/labor/#index`）。新看板照此放在 `site/<看板>/`，数据在 `site/<看板>/data/latest.json`，并在首页 `site/index.html` 和各页顶栏 nav 里加入口。
- `index.html`：首页，所有看板的导航和最新读数。
- `dashboard/`：旧地址，`_redirects` 301 到 `/macro/`（页面内也有带 # 的跳转兜底），不要再往里放内容。

## 宏观看板 /macro/
- `macro/index.html`：AFQ 宏观看板公开版（静态页面，读取 `macro/data/latest.json`）。模块：#panel #cycle #quad #fed #turns。
- `macro/data/latest.json`：由定时任务从私有看板导出的派生结果（得分、档位、钟摆读数、利率路径），不含原始行情。

部署：Cloudflare Pages 连接本仓库，构建命令留空，输出目录 `site`，自定义域名 afqresearch.com（或子路径）。

## 每日更新
`scripts/build_latest.py <输入目录>`：从私有看板导出的 history / fed_market / fed_view / cycle_view / macro 五个数据集，加上本次写好的公开文案 text.json，生成 `site/macro/data/latest.json`。由定时任务每个交易日美东 16:47 运行并推送（上游四类得分和美联储两个任务 16:23 运行），Cloudflare 自动重新部署。

## 每周日历
- `week/`：本周美股日历（网页、.ics 下载与订阅、X 用竖图），公开地址 https://dashboard.afqresearch.com/week/ 。主域名 afqresearch.com 未接入本仓库部署，所有链接都用子域名。
- `scripts/build_week.py <events.json> <输出目录>`：由每周一 6:00（美东）的定时任务运行，产出放进 `site/week/`，图和 events.json 另存 `weekly/<周一>/`。网页版式在脚本里（BASE_CSS 与 /macro/、/labor/ 共用同一套样式，改其中一处时同步另两处）。

## 劳动力市场观察
- `labor/`：AFQ 劳动力冷热指数公开页，公开地址 https://dashboard.afqresearch.com/labor/ ，读取 `labor/data/latest.json`。模块：#index #readings #surveys #payrolls #turns。
- `scripts/build_labor.py <输入目录>`：输入为私有看板劳动力页的四个数据集（lab_m / lab_w / lab_q / lab_alt）、FRED 申领月均 wm.csv 和本次公开文案 text.json。由定时任务每个工作日美东 8:47 和 10:47 运行（紧跟 8:30 和 10:00 的数据发布），只有数据有变化才提交；`updated` 是最近一次有新数据的日期。

## 跨资产压力热力图 /stress/
- `stress/index.html` 读取 `stress/data/latest.json`。模块：#heat #score #trend #groups。
- `scripts/build_stress.py <输入目录>`：输入为 24 个行情序列的原始回答（每个一份 <key>.json，或 <key>_close.txt），输出只含分数、档位和派生读数，不含行情序列。计算逐行移植自私有看板 heat.js 的 rbStress()，两边规则改动时要同步。由定时任务每个交易日美东 17:07 运行并推送。

## 订阅者门禁（2026-12-06 起）
- `worker/index.js` 在所有静态文件前运行（wrangler.jsonc `run_worker_first`）。周报里的看板链接带 `?k=<口令>`；口令正确就写 30 天 cookie `afq_sub` 并去掉 `?k` 跳回；没有有效 cookie 的访客看到"订阅者专属"说明页（403），数据 JSON 返回 403。
- 口令不进仓库：`wrangler.jsonc` 的 `SUB_KEY_HASHES` 只存 SHA-256，逗号分隔，可同时有效多个。换口令：生成新口令 → 把新哈希加在前面 → 周报改用新口令 → 下一期发出后删掉旧哈希（旧 cookie 随之失效，读者从新一期链接重新进入）。
- 带口令的非浏览器请求（没有 `Sec-Fetch-Mode: navigate`，例如定时任务的 WebFetch）直接返回内容，不跳转。
- 过渡期（`GRACE_UNTIL`，现为 2026-12-20）：第 2 期邮件在加口令前已发出，网址带 `utm_source=substack` 的访问放行并写入过渡 cookie `afq_sub=grace`，截止日后自动失效；之后可删掉这段逻辑。
- 不需要口令的路径：`/week/*.ics`（手机日历订阅）、`/favicon.ico`、`/robots.txt`。
- 定时任务推送数据不受影响：门禁只管访问，不管部署。

## 美联储观察 /fed/
- `fed/index.html` 读取 `fed/data/latest.json`。模块：#index（AFQ 鸽鹰指数）#rates（市场定价的利率路径）#officials（官员光谱）#speeches #meetings #beige。
- `scripts/build_fed.py <输入目录>`：输入为私有看板美联储页的九个数据集（fed_speech / fed_fomc / fed_market / fed_fut / fed_view / fed_officials / fed_meetings / fed_beige / fed_cal，各一份 read_asset 原文）和本次公开文案 text.json（read，可选 headline、watch、asof）。text.json 的 asof 是加更文字的日期（议息或纪要日 14:07 加更时写当天），计入页面的“数据更新”日期。鸽鹰指数逐行移植自私有看板 fdh.js 的 fed_dh，两边规则改动时要同步；唯一差别是离开 FOMC 的人离任后的言论不计入（脚本里的 DEPARTED）。输出不含数据供应商名称和原始行情。
- 由定时任务每个工作日美东 16:53 运行（私有看板的美联储任务 16:23 更新之后），数据有变化就提交。

## 精简版与完整版（2026-12-08 起）
- 线上的 /macro/、/fed/、/labor/ 是精简版，由 `scripts/build_tiers.py` 从完整版生成：完整版页面和数据在仓库根目录的 `pro/<看板>/`（不部署）。
- 要改页面，改 `pro/<看板>/index.html`（唯一的手工维护源），再跑 `python3 scripts/build_tiers.py`；不要直接改 `site/<看板>/index.html`。页面里 `<!--L2-->…<!--/L2-->` 只在完整版，`<!--L1: … -->` 只在精简版。
- build_latest.py / build_labor.py / build_fed.py 现在写 `pro/<看板>/data/latest.json`，随后自动生成 `site/<看板>/data/latest.json`（裁掉了页面上不显示的内容），并把两处文件都 git add 进暂存区。更新任务必须显式 `git add pro/<看板>/data/latest.json`（以及 content/en/text/<看板>.json）再提交：别的任务跑 build_tiers 时会从 pro/ 重新生成 site/，pro/ 没入库会让页面退回旧数据（2026-12-16 劳动力页出过一次）。

## AFQ 投研看板：全景版 / 专业版（2026-12-09 上线；2026-12-13 起专业版暂不公开，收费未实施）
- 现状：SHOW_PRO = False（scripts/build_tiers.py）。菜单、首页、说明窗都不出现专业版；/pro/<看板>/ 照常生成和部署，只有专业版口令能看。
- 分层总表（全景版 = 周报订阅者；专业版 = 全景版全部内容 + 下列专业版内容）：
  | 看板 | 全景版 | 只在专业版 |
  |---|---|---|
  | 美联储 /fed/ | 利率路径、官员光谱（无评分数字）、近一年议息决定、讲话与褐皮书原文链接、鸽鹰指数读数 | 鸽鹰指数拆解（每人评分）、一年走势、讲话要点、纪要与褐皮书摘要、期货隐含利率曲线 |
  | 流动性 /liquidity/ | 松紧指数与档位、六个读数、指数走势（2021-09 起）、美联储与财政部的事实和节点 | 三个分项得分、转向条件、解读、各条标签与点评、货币基金一条 |
  | 通胀 /inflation/ | 一屏：方向指数与档位、核心 PCE 离 2%、发布日期、温度读数 | 下一次数据（实时预测、历史误差、调查偏离预警）、方向指数分项与子项、走势、转向条件 |
  | 劳动力 /labor/ | 全部内容 | 四个分项的换档条件（<!--P-->段） |
  | 跨资产 /macro/ | 四类资产周度得分、压力平均分与四组、钟摆读数、宏观象限 | 逐项信号与得分依据、转向条件、钟摆 17 项清单与证据、象限分项与解读、历史走势 |
  | 压力（并入跨资产） | 平均分、档位、四组读数 | /pro/stress/：16 个指标、走势、5/20 日变化、分位、解读 |
  | 日历 /week/、记录 /record/ | 全部 | — |
  不上线（只在私有看板）：行业看板（sectors）、Soros 反身性矩阵（reflex）、交易策略择时看板。
- 公开专业版的步骤：① build_tiers.py 里 SHOW_PRO = True（菜单出现“专业版 ▾”和说明窗，栏目清单 = PRO_ITEMS）；② 定收费方式后把说明窗按钮接上付费入口，发放专业版口令（哈希加进 wrangler.jsonc 的 PREMIUM_KEY_HASHES）；③ python3 scripts/build_tiers.py 后提交推送。专业版页面和数据不需要另做。
- 菜单：全景版平铺，右侧“专业版 ▾”下拉（电脑悬停、手机点按）。非专业版用户点下拉或首页专业版卡片：弹出说明窗，不跳转、不提价格。专业版栏目清单在 scripts/build_tiers.py 的 PRO_ITEMS，新栏目逐项加在那里。
- 门禁：worker/index.js 的 tierOf / serve；专业版口令哈希放 wrangler.jsonc 的 PREMIUM_KEY_HASHES（留空 = 没有人是专业版）。非专业版访问 /pro/ 页面会被转回对应的全景版并弹出说明窗；专业版数据文件返回 403。
- 本地预览：node scripts/preview_server.mjs（测试口令 sub-test 订阅者、pro-test 专业版）。
- 生成：build_latest / build_fed / build_labor / build_stress 结束时自动调用 build_tiers；build_week 只生成到输出目录，本周日历任务把页面复制进 site/week/ 后要再跑 python3 scripts/build_tiers.py。
- 专业版口令：wrangler.jsonc 的 PREMIUM_KEY_HASHES（目前一个，Grant 自用，周报初稿任务读压力数据也用它）。收费方式定下来后把说明窗按钮接上付费入口。

## 英文版 /en/（2026-12-13）
- 由全景版生成：scripts/build_en.py（build_tiers.main() 末尾自动调用）。页面 = 全景版 HTML 按 scripts/en/<看板>.tsv、common.tsv 整句替换（左中文、右英文），数据 = build_en.py 里的 en_<看板>() 用数字重新组句。首页是手写的 scripts/en/hub.html。
- 第一批：/en/（首页）、/en/macro/、/en/liquidity/（不含美联储与财政部条目，那部分由定时任务用中文写）、/en/inflation/、/en/record/。不放周报按钮。
- 检查：输出里只要有一个中文字或全角标点，这一页不覆盖、保留上一版，并打印 WARN(en)。改了中文页面文字后，在对应 tsv 里补一行。
- 门禁同中文版（订阅者口令通用）；/en/ 下的说明页是英文（worker 的 GATE_EN）。英文用户的入口：dashboard.afqresearch.com/en/?k=<订阅者口令>。

## 墨金 G1 设计（2026-12-09 全站上线）
- 规范见项目文档《看板设计指引-墨金G1》。宏观页（pro/macro/index.html）是完整按 G1 重写的页面，<html class="g1">。
- 其余页面（美联储、劳动力、压力、本周日历、看板首页、afqresearch.com 订阅页）由 scripts/build_tiers.py 统一套 G1：G1_MAP 把旧配色逐个换成 G1 配色（只换颜色和图表字体），G1_SKIN 是外观层，G1_MENU 是专业版菜单与说明窗，HOME_SKIN 给订阅页。源文件仍是旧配色，生成时换掉；各定时任务不用改。
- 本周日历：数据分类灰蓝、财报金、事件藕紫（dress 里对 week 先换色）。X 用的日历竖图 PNG 不在此列，由帖图模板管。
- 口令页在 worker/index.js 的 GATE，已改为 G1。
- 宏观页两版都一屏看完：顶部四类资产指标条，下面三栏；专业版第三栏是转向条件，全景版是其他读数。专业版不放美联储利率路径（由美联储观察页覆盖）。

## X 帖图脚本 scripts/x_post/（2026-12-25）
- 米白新版（规格见项目文档《claude/帖图模板-米白新版》），不属于网站，不部署。`base.py` 是公共底版（署名、水印、头像 avatar.jpg），`assets_signal.py` 出四类资产信号周图，`earnings.py` 出财报速评图；用法写在各文件开头。对应的两个定时任务只读克隆本仓库后直接运行。
