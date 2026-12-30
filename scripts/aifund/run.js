/* AFQ AI 融资压力指数：静态构建
   用法：node scripts/aifund/run.js <输入目录> <输出 json> [截止日 YYYY-MM-DD，不含]
   输入目录：px_<代码>.json（FMP historical-price-eod-dividend-adjusted）、mc_<代码>.json（historical-market-cap）、
            bs_<代码>.json（季度资产负债表）、cf_<代码>.json（季度现金流量表）、cds_obs.json（可选，新闻实测点）
   计算与私有看板（claude-artifacts 2da30e30…）共用 engine.js，结果一致。 */
const fs = require('fs'), path = require('path');
require(path.join(__dirname, 'engine.js'));
const AFE = globalThis.AFE;
const [dir, out, cutoff] = process.argv.slice(2);
const rd = (k) => { const f = path.join(dir, k + '.json'); if (!fs.existsSync(f)) return []; let a = JSON.parse(fs.readFileSync(f, 'utf8')); if (cutoff) a = a.filter((r) => !r.date || String(r.date).slice(0, 10) < cutoff); return a; };
const P = {}; for (const s of ['spy','hyg','lqd','ief','bizd','bkln','owl','apo','ares','bx','kkr','arkk','nbis','crwv','iren','apld','corz','wulf','cifr']) P[s] = rd('px_' + s);
const grid = AFE.weekGrid(AFE.series(P.spy, 'adjClose'));
const dd = [];
for (const n of ['ORCL','META','MSFT','AMZN','GOOGL','CRWV']) {
  const lc = n.toLowerCase();
  for (const r of AFE.distToDefault(grid, rd('mc_' + lc), rd('bs_' + lc)))
    if (r.dd !== null) dd.push({ date: r.date, name: n, dd: +r.dd.toFixed(3), E_bn: +(r.E/1e9).toFixed(1), D_bn: +(r.D/1e9).toFixed(1) });
}
const I = { ...P, dd, cfMSFT: rd('cf_msft'), cfAMZN: rd('cf_amzn'), cfGOOGL: rd('cf_googl'), cfMETA: rd('cf_meta'), cfORCL: rd('cf_orcl') };
const comp = AFE.components(I);
const idx = AFE.index(comp);
if (!idx.length) { console.error('STOP 指数为空'); process.exit(1); }
const now = AFE.now(idx)[0];
const pillars = AFE.pillarsNow(idx);
const comps = AFE.compsNow(comp, idx);
const hist = idx.filter((r) => r.date >= '2020-01-01').map((r) => [r.date, r.idx, r.S1, r.S2, r.S3, r.S4, r.S5]);
// 2020 年以来的峰值与对应日期，作历史对照
const peaks = []; for (const [y0, y1, label] of [['2020-02-01','2020-06-30','2020 年疫情冲击'],['2022-01-01','2022-12-31','2022 年加息熊市']]) {
  const seg = idx.filter((r) => r.date >= y0 && r.date <= y1); if (!seg.length) continue;
  const m = seg.reduce((a, b) => (b.idx > a.idx ? b : a)); peaks.push({ label, date: m.date, idx: m.idx });
}
let cds = [];
const obsF = path.join(dir, 'cds_obs.json');
if (fs.existsSync(obsF)) {
  const obs = JSON.parse(fs.readFileSync(obsF, 'utf8')); const last = {};
  for (const o of obs) if (!last[o.name] || o.date > last[o.name].date) last[o.name] = o;
  const prev = {}; // 约一个月前最近的一条
  for (const o of obs) { const L = last[o.name]; const t = Date.parse(L.date) - 28 * 864e5; if (Date.parse(o.date) <= t && (!prev[o.name] || o.date > prev[o.name].date)) prev[o.name] = o; }
  cds = Object.values(last).sort((a, b) => b.bp - a.bp).map((o) => ({ name: o.name, date: o.date, bp: o.bp, approx: !!o.approx, src: o.src, prev_date: prev[o.name] ? prev[o.name].date : null, prev_bp: prev[o.name] ? prev[o.name].bp : null }));
}
const res = { board: 'aifund', built: new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC', asof: now.date, now, pillars, comps, peaks, hist, cds };
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(res));
console.log(`AI 融资压力 ${now.date}：${now.idx}（${now.band}）1周 ${now.d1w} 4周 ${now.d4w} 13周 ${now.d13w} 分位 ${now.pctl} 驱动 ${now.driver}；支柱 ` + pillars.map((p) => p.name + ' ' + p.score).join(' / '));
