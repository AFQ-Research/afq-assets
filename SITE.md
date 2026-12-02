# afqresearch.com 公开站点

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
