# afqresearch.com 公开站点

- `dashboard/index.html`：AFQ 宏观看板公开版（静态页面，读取 `dashboard/data/latest.json`）。
- `dashboard/data/latest.json`：由定时任务从私有看板导出的派生结果（得分、档位、钟摆读数、利率路径），不含原始行情。

部署：Cloudflare Pages 连接本仓库，构建命令留空，输出目录 `site`，自定义域名 afqresearch.com（或子路径）。

## 每日更新
`scripts/build_latest.py <输入目录>`：从私有看板导出的 history / fed_market / fed_view / cycle_view / macro 五个数据集，加上本次写好的公开文案 text.json，生成 `site/dashboard/data/latest.json`。由定时任务每个交易日美东 16:47 运行并推送（上游四类得分和美联储两个任务 16:23 运行），Cloudflare 自动重新部署。

## 每周日历
- `week/`：本周美股日历（网页、.ics 下载与订阅、X 用竖图），公开地址 https://dashboard.afqresearch.com/week/ 。主域名 afqresearch.com 未接入本仓库部署，所有链接都用子域名。
- `scripts/build_week.py <events.json> <输出目录>`：由每周一 6:00（美东）的定时任务运行，产出放进 `site/week/`，图和 events.json 另存 `weekly/<周一>/`。

## 劳动力市场观察
- `labor/`：AFQ 劳动力冷热指数公开页，公开地址 https://dashboard.afqresearch.com/labor/ ，读取 `labor/data/latest.json`。
- `scripts/build_labor.py <输入目录>`：输入为私有看板劳动力页的四个数据集（lab_m / lab_w / lab_q / lab_alt）、FRED 申领月均 wm.csv 和本次公开文案 text.json。由每周五 8:47（美东）的定时任务运行并推送，紧跟 8:30 的非农和周四的申领数据。
