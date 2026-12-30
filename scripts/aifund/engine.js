/* AFQ AI 融资压力指数：计算引擎（页面与本地测试共用） */
(function (root) {
  const AFE = {};
  const num = (v) => (v === null || v === undefined || v === '' ? null : +v);
  const ok = (v) => v !== null && v !== undefined && isFinite(v);
  AFE.ok = ok;

  /* 日频序列：[{d:'YYYY-MM-DD', v}] 升序去重，只留正数 */
  AFE.series = (rows, field) => {
    const out = [];
    for (const r of rows || []) {
      const v = num(r[field]);
      if (r && r.date && ok(v) && v > 0) out.push({ d: String(r.date).slice(0, 10), v });
    }
    out.sort((a, b) => (a.d < b.d ? -1 : a.d > b.d ? 1 : 0));
    return out.filter((x, i) => i === 0 || x.d !== out[i - 1].d);
  };

  const weekKey = (d) => Math.floor((Math.floor(Date.parse(d + 'T00:00:00Z') / 864e5) + 3) / 7);

  /* 周网格：每周最后一个交易日（最新一周取最新交易日） */
  AFE.weekGrid = (daily) => {
    const g = [];
    let k0 = null;
    for (const x of daily) {
      const k = weekKey(x.d);
      if (k !== k0) { g.push(x.d); k0 = k; } else g[g.length - 1] = x.d;
    }
    return g;
  };

  /* 按网格取值：取日期 ≤ 网格日的最近一个非空值 */
  AFE.sampleAt = (grid, ser) => {
    const out = new Array(grid.length).fill(null);
    let j = 0, last = null;
    for (let i = 0; i < grid.length; i++) {
      while (j < ser.length && ser[j].d <= grid[i]) { if (ok(ser[j].v)) last = ser[j].v; j++; }
      out[i] = last;
    }
    return out;
  };

  /* 两序列同日相除 */
  AFE.ratio = (a, b) => {
    const m = new Map(b.map((x) => [x.d, x.v]));
    return a.filter((x) => m.has(x.d)).map((x) => ({ d: x.d, v: x.v / m.get(x.d) }));
  };

  /* 距 win 个交易日内最高点的回撤（%，越大越紧） */
  AFE.drawdown = (ser, win = 252) => {
    const out = [];
    const dq = []; // 单调队列存下标
    for (let i = 0; i < ser.length; i++) {
      while (dq.length && ser[dq[dq.length - 1]].v <= ser[i].v) dq.pop();
      dq.push(i);
      while (dq[0] <= i - win) dq.shift();
      out.push({ d: ser[i].d, v: i >= win - 1 ? 100 * (1 - ser[i].v / ser[dq[0]].v) : null });
    }
    return out;
  };

  /* 等权篮子：每日对当日有价的成分取平均日收益，链式累乘 */
  AFE.basket = (cal, sers, start) => {
    const maps = sers.map((s) => new Map(s.map((x) => [x.d, x.v])));
    const out = [];
    let lvl = 100, prev = null;
    for (const d of cal) {
      if (start && d < start) continue;
      if (prev) {
        let s = 0, n = 0;
        for (const m of maps) {
          const a = m.get(prev), b = m.get(d);
          if (a && b) { s += b / a - 1; n++; }
        }
        if (n) lvl *= 1 + s / n;
      }
      out.push({ d, v: lvl });
      prev = d;
    }
    return out;
  };

  /* 扩展窗口 z 分数（只用当期及以前的数据，不偷看未来） */
  AFE.zExp = (arr, minN = 52, clip = 4) => {
    let n = 0, mean = 0, m2 = 0;
    return arr.map((v) => {
      if (!ok(v)) return null;
      n++;
      const d = v - mean;
      mean += d / n;
      m2 += d * (v - mean);
      if (n < minN) return null;
      const sd = Math.sqrt(m2 / n);
      if (!(sd > 1e-12)) return 0;
      return Math.max(-clip, Math.min(clip, (v - mean) / sd));
    });
  };

  AFE.phi = (z) => {
    const t = 1 / (1 + 0.2316419 * Math.abs(z));
    const p = 0.3989423 * Math.exp((-z * z) / 2) * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return z >= 0 ? 1 - p : p;
  };

  const avail = (r) => {
    const f = r.filingDate || (r.acceptedDate ? String(r.acceptedDate).slice(0, 10) : null);
    if (f) return String(f).slice(0, 10);
    const t = Date.parse(String(r.date).slice(0, 10) + 'T00:00:00Z') + 45 * 864e5;
    return new Date(t).toISOString().slice(0, 10);
  };
  AFE.avail = avail;

  /* Bharath–Shumway 简化 Merton 违约距离（周频） */
  AFE.distToDefault = (grid, mcRows, bsRows) => {
    const E = AFE.sampleAt(grid, AFE.series(mcRows, 'marketCap'));
    const debt = (bsRows || [])
      .map((r) => ({ d: avail(r), v: num(r.totalDebt) }))
      .filter((x) => ok(x.v) && x.v > 0)
      .sort((a, b) => (a.d < b.d ? -1 : 1));
    const D = AFE.sampleAt(grid, debt);
    const lr = grid.map((_, i) => (i > 0 && E[i] && E[i - 1] ? Math.log(E[i] / E[i - 1]) : null));
    return grid.map((d, i) => {
      if (!E[i] || !D[i]) return { date: d, E: E[i], D: D[i], sigma: null, mu: null, dd: null };
      const w = lr.slice(Math.max(0, i - 51), i + 1).filter(ok);
      if (w.length < 26) return { date: d, E: E[i], D: D[i], sigma: null, mu: null, dd: null };
      const m = w.reduce((s, x) => s + x, 0) / w.length;
      const sigE = Math.sqrt(w.reduce((s, x) => s + (x - m) * (x - m), 0) / (w.length - 1)) * Math.sqrt(52);
      const mu = i >= 52 && E[i - 52] ? Math.max(-0.5, Math.min(0.5, Math.log(E[i] / E[i - 52]))) : 0;
      const V = E[i] + D[i];
      const sigD = 0.05 + 0.25 * sigE;
      const sigV = (E[i] / V) * sigE + (D[i] / V) * sigD;
      const dd = (Math.log(V / D[i]) + mu - 0.5 * sigV * sigV) / sigV;
      return { date: d, E: E[i], D: D[i], sigma: sigE, mu, dd };
    });
  };

  /* 资本开支 / 经营现金流（TTM，按公告日取数，多家合计） */
  AFE.capexRatio = (grid, cfList) => {
    const prep = cfList.map((rows) =>
      (rows || [])
        .map((r) => ({ a: avail(r), q: String(r.date).slice(0, 10), capex: Math.abs(num(r.capitalExpenditure) || 0), ocf: num(r.operatingCashFlow) }))
        .filter((x) => ok(x.ocf))
        .sort((a, b) => (a.q < b.q ? -1 : 1))
    );
    return grid.map((g) => {
      let cx = 0, oc = 0;
      for (const qs of prep) {
        const seen = qs.filter((x) => x.a <= g);
        if (seen.length < 4) return null;
        const last4 = seen.slice(-4);
        for (const x of last4) { cx += x.capex; oc += x.ocf; }
      }
      return oc > 0 ? (100 * cx) / oc : null;
    });
  };

  /* 指数结构：5 个支柱，12 个分项 */
  AFE.PILLARS = [
    { id: 'P1', name: 'AI 发行人信用', en: 'Issuer credit' },
    { id: 'P2', name: '公开债市场', en: 'Public bonds' },
    { id: 'P3', name: '私募信贷', en: 'Private credit' },
    { id: 'P4', name: '股权融资窗口', en: 'Equity window' },
    { id: 'P5', name: '资本开支缺口', en: 'Capex gap' },
  ];
  AFE.COMPS = [
    { id: 'c_orcl', p: 'P1', name: '甲骨文违约距离（取负）', unit: 'σ' },
    { id: 'c_big4', p: 'P1', name: '四大云厂商违约距离均值（取负）', unit: 'σ' },
    { id: 'c_crwv', p: 'P1', name: 'CoreWeave 违约距离（取负）', unit: 'σ', minN: 26 },
    { id: 'c_hy', p: 'P2', name: '高收益债相对国债回撤（HYG/IEF）', unit: '%' },
    { id: 'c_ig', p: 'P2', name: '投资级债相对国债回撤（LQD/IEF）', unit: '%' },
    { id: 'c_bdc', p: 'P3', name: 'BDC 回撤（BIZD）', unit: '%' },
    { id: 'c_loan', p: 'P3', name: '杠杆贷款回撤（BKLN）', unit: '%' },
    { id: 'c_alt', p: 'P3', name: '另类资管篮子相对标普回撤', unit: '%' },
    { id: 'c_arkk', p: 'P4', name: '高估值成长股回撤（ARKK）', unit: '%' },
    { id: 'c_neo', p: 'P4', name: '新云厂商篮子回撤', unit: '%' },
    { id: 'c_cx4', p: 'P5', name: '四大云厂商资本开支/经营现金流（TTM）', unit: '%' },
    { id: 'c_cxo', p: 'P5', name: '甲骨文资本开支/经营现金流（TTM）', unit: '%' },
  ];

  /* 各分项的周频原始值 */
  AFE.components = (I) => {
    const spy = AFE.series(I.spy, 'adjClose');
    const cal = spy.map((x) => x.d);
    const grid = AFE.weekGrid(spy);
    const px = (k) => AFE.series(I[k], 'adjClose');
    const at = (ser) => AFE.sampleAt(grid, ser);
    const ddOf = (name) => {
      const m = new Map();
      for (const r of I.dd || []) if (r.name === name && ok(r.dd)) m.set(r.date, r.dd);
      return grid.map((g) => (m.has(g) ? -m.get(g) : null));
    };
    const big4 = ['META', 'MSFT', 'AMZN', 'GOOGL'].map(ddOf);
    const alt = AFE.basket(cal, ['owl', 'apo', 'ares', 'bx', 'kkr'].map(px));
    const neo = AFE.basket(cal, ['nbis', 'crwv', 'iren', 'apld', 'corz', 'wulf', 'cifr'].map(px), '2024-01-02');
    const col = {
      c_orcl: ddOf('ORCL'),
      c_big4: grid.map((_, i) => { const v = big4.map((a) => a[i]).filter(ok); return v.length >= 3 ? v.reduce((s, x) => s + x, 0) / v.length : null; }),
      c_crwv: ddOf('CRWV'),
      c_hy: at(AFE.drawdown(AFE.ratio(px('hyg'), px('ief')))),
      c_ig: at(AFE.drawdown(AFE.ratio(px('lqd'), px('ief')))),
      c_bdc: at(AFE.drawdown(px('bizd'))),
      c_loan: at(AFE.drawdown(px('bkln'))),
      c_alt: at(AFE.drawdown(AFE.ratio(alt, spy))),
      c_arkk: at(AFE.drawdown(px('arkk'))),
      c_neo: at(AFE.drawdown(neo)),
      c_cx4: AFE.capexRatio(grid, [I.cfMSFT, I.cfAMZN, I.cfGOOGL, I.cfMETA]),
      c_cxo: AFE.capexRatio(grid, [I.cfORCL]),
    };
    return grid.map((d, i) => {
      const r = { date: d };
      for (const c of AFE.COMPS) r[c.id] = ok(col[c.id][i]) ? +col[c.id][i].toFixed(4) : null;
      return r;
    });
  };

  /* z 分数 → 支柱 → 合成指数（0–100） */
  AFE.index = (comp) => {
    const z = {};
    for (const c of AFE.COMPS) z[c.id] = AFE.zExp(comp.map((r) => r[c.id]), c.minN || 52);
    const rows = comp.map((r, i) => {
      const o = { date: r.date };
      const ps = [];
      for (const p of AFE.PILLARS) {
        const v = AFE.COMPS.filter((c) => c.p === p.id).map((c) => z[c.id][i]).filter(ok);
        const pz = v.length ? v.reduce((s, x) => s + x, 0) / v.length : null;
        o[p.id] = ok(pz) ? +pz.toFixed(3) : null;
        o['S' + p.id.slice(1)] = ok(pz) ? +(100 * AFE.phi(pz)).toFixed(1) : null;
        if (ok(pz)) ps.push(pz);
      }
      for (const c of AFE.COMPS) o['z_' + c.id] = ok(z[c.id][i]) ? +z[c.id][i].toFixed(3) : null;
      o.raw = ps.length >= 3 ? ps.reduce((s, x) => s + x, 0) / ps.length : null;
      return o;
    });
    const cz = AFE.zExp(rows.map((r) => r.raw), 52);
    for (let i = 0; i < rows.length; i++) {
      rows[i].cz = ok(cz[i]) ? +cz[i].toFixed(3) : null;
      rows[i].idx = ok(cz[i]) ? +(100 * AFE.phi(cz[i])).toFixed(1) : null;
      rows[i].raw = ok(rows[i].raw) ? +rows[i].raw.toFixed(3) : null;
    }
    return rows.filter((r) => ok(r.idx));
  };

  AFE.band = (v) => (v >= 90 ? '极度紧张' : v >= 75 ? '紧张' : v >= 50 ? '偏紧' : v >= 25 ? '中性偏松' : '宽松');

  /* 最新读数与变化 */
  AFE.now = (idx) => {
    if (!idx.length) return [];
    const n = idx.length - 1, L = idx[n];
    const back = (k) => (n - k >= 0 ? idx[n - k].idx : null);
    const since = idx.filter((r) => r.date >= '2020-01-01');
    const pct = since.length ? (100 * since.filter((r) => r.idx <= L.idx).length) / since.length : null;
    const p13 = n >= 13 ? idx[n - 13] : null;
    let top = null, topd = -Infinity;
    for (const p of AFE.PILLARS) {
      if (!p13 || !ok(L[p.id]) || !ok(p13[p.id])) continue;
      const d = L[p.id] - p13[p.id];
      if (d > topd) { topd = d; top = p.name; }
    }
    return [{
      date: L.date, idx: L.idx, band: AFE.band(L.idx), cz: L.cz,
      d1w: ok(back(1)) ? +(L.idx - back(1)).toFixed(1) : null,
      d4w: ok(back(4)) ? +(L.idx - back(4)).toFixed(1) : null,
      d13w: ok(back(13)) ? +(L.idx - back(13)).toFixed(1) : null,
      pctl: ok(pct) ? +pct.toFixed(0) : null,
      driver: top,
    }];
  };

  AFE.pillarsNow = (idx) => {
    if (!idx.length) return [];
    const n = idx.length - 1, L = idx[n], P = n >= 13 ? idx[n - 13] : null;
    return AFE.PILLARS.map((p, k) => {
      const s = L['S' + (k + 1)];
      const s0 = P ? P['S' + (k + 1)] : null;
      return { pillar: p.id, name: p.name, score: s, z: L[p.id], chg13: ok(s) && ok(s0) ? +(s - s0).toFixed(1) : null, band: ok(s) ? AFE.band(s) : null };
    });
  };

  AFE.compsNow = (comp, idx) => {
    if (!comp.length || !idx.length) return [];
    const L = comp[comp.length - 1], Z = idx[idx.length - 1];
    const Zb = idx.length > 13 ? idx[idx.length - 14] : null;
    const pn = Object.fromEntries(AFE.PILLARS.map((p) => [p.id, p.name]));
    return AFE.COMPS.map((c) => ({
      comp: c.id, pillar: pn[c.p], name: c.name, unit: c.unit,
      value: ok(L[c.id]) ? +L[c.id].toFixed(2) : null,
      z: Z['z_' + c.id],
      dz13: Zb && ok(Z['z_' + c.id]) && ok(Zb['z_' + c.id]) ? +(Z['z_' + c.id] - Zb['z_' + c.id]).toFixed(2) : null,
    }));
  };

  /* 用新闻实测点校准：ln(bp) = a_名称 + b × 违约距离（共用斜率） */
  AFE.CDS_NAMES = ['ORCL', 'CRWV', 'META'];
  AFE.cdsFit = (dd, obs) => {
    const byName = {};
    for (const r of dd || []) if (ok(r.dd)) (byName[r.name] = byName[r.name] || []).push(r);
    const pts = [];
    for (const o of obs || []) {
      const s = byName[o.name];
      const bp = num(o.bp);
      if (!s || !ok(bp) || bp <= 0) continue;
      let hit = null;
      for (const r of s) if (r.date <= o.date) hit = r; else break;
      if (!hit || (Date.parse(o.date) - Date.parse(hit.date)) / 864e5 > 10) continue;
      pts.push({ name: o.name, date: o.date, bp, y: Math.log(bp), x: hit.dd });
    }
    const groups = {};
    for (const p of pts) (groups[p.name] = groups[p.name] || []).push(p);
    const names = Object.keys(groups).filter((k) => groups[k].length >= 2);
    let sxy = 0, sxx = 0;
    const mean = {};
    for (const k of names) {
      const g = groups[k];
      const mx = g.reduce((s, p) => s + p.x, 0) / g.length, my = g.reduce((s, p) => s + p.y, 0) / g.length;
      mean[k] = { mx, my };
      for (const p of g) { sxy += (p.x - mx) * (p.y - my); sxx += (p.x - mx) * (p.x - mx); }
    }
    if (!(sxx > 0)) return [];
    const b = sxy / sxx;
    let sse = 0, sst = 0, n = 0;
    const out = [];
    for (const k of names) {
      const a = mean[k].my - b * mean[k].mx;
      const g = groups[k];
      let e2 = 0;
      for (const p of g) { const e = p.y - (a + b * p.x); e2 += e * e; sse += e * e; sst += (p.y - mean[k].my) ** 2; n++; }
      const last = g[g.length - 1];
      out.push({
        name: k, n: g.length, a: +a.toFixed(4), b: +b.toFixed(4),
        err: +(100 * (Math.exp(Math.sqrt(e2 / g.length)) - 1)).toFixed(0),
        last_date: last.date, last_bp: last.bp, fit_bp: Math.round(Math.exp(a + b * last.x)),
      });
    }
    const r2 = sst > 0 ? 1 - sse / sst : null;
    for (const r of out) r.r2 = ok(r2) ? +r2.toFixed(2) : null;
    return out;
  };

  AFE.cdsModel = (dd, fit, start = '2024-06-01') => {
    const par = Object.fromEntries((fit || []).map((r) => [r.name, r]));
    const m = new Map();
    for (const r of dd || []) {
      if (r.date < start || !par[r.name] || !ok(r.dd)) continue;
      const row = m.get(r.date) || { date: r.date };
      row[r.name] = Math.round(Math.exp(par[r.name].a + par[r.name].b * r.dd));
      m.set(r.date, row);
    }
    return [...m.values()].sort((a, b) => (a.date < b.date ? -1 : 1)).map((r) => {
      for (const k of AFE.CDS_NAMES) if (!(k in r)) r[k] = null;
      return r;
    });
  };

  /* AI 发行人融资：按月、按品种汇总 */
  AFE.issuance = (deals) => {
    const m = new Map();
    for (const d of deals || []) {
      const k = d.month || String(d.date).slice(0, 7);
      const row = m.get(k) || { month: k, bond: 0, loan: 0, convert: 0, equity: 0, total: 0, _sw: 0, _s: 0 };
      const amt = num(d.usd_bn) || 0;
      const kind = ['bond', 'loan', 'convert', 'equity'].includes(d.kind) ? d.kind : 'bond';
      row[kind] += amt;
      row.total += amt;
      if (ok(num(d.spread_bp))) { row._s += amt * num(d.spread_bp); row._sw += amt; }
      m.set(k, row);
    }
    return [...m.values()].sort((a, b) => (a.month < b.month ? -1 : 1)).map((r) => ({
      month: r.month, bond: +r.bond.toFixed(2), loan: +r.loan.toFixed(2), convert: +r.convert.toFixed(2), equity: +r.equity.toFixed(2), total: +r.total.toFixed(2),
      spread: r._sw ? Math.round(r._s / r._sw) : null,
    }));
  };

  root.AFE = AFE;
})(typeof window !== 'undefined' ? window : globalThis);
