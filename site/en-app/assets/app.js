/* AFQ Pro (English) shared helpers: shell, formatting, small SVG charts. No dependencies. */
(function () {
  const NAV = [
    ['', 'Overview'], ['macro', 'Cross-Asset'], ['stress', 'Stress'], ['liquidity', 'Liquidity'], ['inflation', 'Inflation'],
    ['fed', 'Fed', 1], ['labor', 'Labor', 1]
  ];
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const A = {
    esc,
    $: id => document.getElementById(id),
    shell(active) {
      const nav = NAV.map(([k, n, soon]) => soon
        ? `<a class="soon" aria-disabled="true">${n}<small>soon</small></a>`
        : `<a href="/en/app/${k ? k + '/' : ''}"${k === active ? ' class="on" aria-current="page"' : ''}>${n}</a>`).join('');
      const side = document.createElement('aside');
      side.className = 'side';
      side.innerHTML = `<div><a class="wordmark" href="/en/app/">AFQ RESEARCH</a><span class="pro-mark">Pro</span></div>
        <nav aria-label="Monitors">${nav}</nav>
        <div class="low"><a href="/en/">Public site</a><a href="/en/logout">Sign out</a></div>`;
      document.body.prepend(side);
      const f = document.createElement('p');
      f.className = 'foot-line';
      f.innerHTML = 'Research by Grant Jiao, CFA. Views my own, not investment advice. <a href="/en/disclaimer/">Disclaimer</a>';
      document.querySelector('main.app').append(f);
    },
    load: () => fetch('data/latest.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }),
    sg(v, d = 0) { if (v == null || isNaN(v)) return '—'; const x = Math.abs(v).toFixed(d); return (v > 0 ? '+' : v < 0 ? '−' : '') + x; },
    n(v, d = 2) { return v == null || isNaN(v) ? '—' : (v < 0 ? '−' : '') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }); },
    date(s) { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ''); return m ? `${MON[+m[2] - 1]} ${+m[3]}, ${m[1]}` : (s || '—'); },
    short(s) { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ''); return m ? `${MON[+m[2] - 1]} ${+m[3]}` : (s || '—'); },
    month(s) { const m = /^(\d{4})-(\d\d)/.exec(s || ''); return m ? `${MON[+m[2] - 1]} ${m[1]}` : (s || '—'); },
    txt(s) { return s ? esc(s) : '<span class="pending">Update pending</span>'; },
    take(el, d) {
      el.innerHTML = `<h4>The take</h4><p>${d.take ? esc(d.take) : '<span class="pending">Update pending</span>'}</p>` +
        (d.take && d.text_asof && d.asof && d.text_asof < d.asof ? `<p class="pending" style="margin-top:6px">Commentary as of ${A.date(d.text_asof)}</p>` : '');
    },
    tone(v, good) { return v == null ? 'c-flat' : (good ? (v > 0 ? 'c-up' : v < 0 ? 'c-down' : 'c-flat') : (v > 0 ? 'c-down' : v < 0 ? 'c-up' : 'c-flat')); },
    marker(el, v, lo, hi) { const p = Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100)); el.innerHTML = `<i style="left:${p}%"></i>`; },
    /* line chart: pts = [[label, y], ...]; opts: {lo, hi, bands:[[y0,y1,fill]], zero, h, fmtY, ticks, color, last} */
    line(el, pts, o = {}) {
      const W = 1000, H = o.h || 300, L = 44, R = 64, T = 14, B = 28;
      const ys = pts.map(p => p[1]).filter(v => v != null);
      const lo = o.lo != null ? o.lo : Math.min(...ys), hi = o.hi != null ? o.hi : Math.max(...ys);
      const X = i => L + (W - L - R) * (pts.length < 2 ? 0 : i / (pts.length - 1));
      const Y = v => T + (H - T - B) * (1 - (v - lo) / ((hi - lo) || 1));
      let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.label || 'Chart')}">`;
      (o.bands || []).forEach(([a, b, f]) => { s += `<rect x="${L}" y="${Y(Math.min(hi, b))}" width="${W - L - R}" height="${Math.abs(Y(Math.max(lo, a)) - Y(Math.min(hi, b)))}" fill="${f}"/>`; });
      const ticks = o.ticks || [lo, (lo + hi) / 2, hi];
      ticks.forEach(t => { s += `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="#e9e5dc"/><text x="${L - 8}" y="${Y(t) + 4}" text-anchor="end">${esc((o.fmtY || (v => v))(t))}</text>`; });
      if (o.zero && lo < 0 && hi > 0) s += `<line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="#b9b4a8"/>`;
      // x labels: first label of each year (or every nth)
      let lastY = '';
      pts.forEach((p, i) => { const yr = String(p[0]).slice(0, 4); if (yr !== lastY && (!o.xEvery || i % o.xEvery === 0)) { if (lastY) s += `<text x="${X(i)}" y="${H - 8}" text-anchor="middle">${yr}</text>`; lastY = yr; } });
      const d = pts.map((p, i) => p[1] == null ? '' : `${i && pts[i - 1][1] != null ? 'L' : 'M'}${X(i).toFixed(1)},${Y(p[1]).toFixed(1)}`).join('');
      s += `<path d="${d}" fill="none" stroke="${o.color || '#1c2b3a'}" stroke-width="2" stroke-linejoin="round"/>`;
      const li = pts.length - 1; const lv = pts[li] && pts[li][1];
      if (lv != null) s += `<circle cx="${X(li)}" cy="${Y(lv)}" r="4" fill="${o.color || '#1c2b3a'}"/><text x="${X(li) + 8}" y="${Y(lv) + 4}" style="fill:#1c2b3a;font-weight:700">${esc((o.fmtLast || o.fmtY || (v => v))(lv))}</text>`;
      (o.labels || []).forEach(([y, t]) => { s += `<text x="${W - R + 8}" y="${Y(y) + 4}">${esc(t)}</text>`; });
      el.innerHTML = s + '</svg>';
    },
    spark(vals, w = 120, h = 28) {
      const ys = vals.filter(v => v != null); if (ys.length < 2) return '';
      const lo = Math.min(...ys, 0), hi = Math.max(...ys, 0);
      const X = i => 2 + (w - 4) * i / (vals.length - 1), Y = v => 2 + (h - 4) * (1 - (v - lo) / ((hi - lo) || 1));
      return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><line x1="0" x2="${w}" y1="${Y(0)}" y2="${Y(0)}" stroke="#e9e5dc"/><path d="${vals.map((v, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ',' + Y(v).toFixed(1)).join('')}" fill="none" stroke="#1c2b3a" stroke-width="1.5"/></svg>`;
    },
    fail(msg) { const m = document.querySelector('main.app'); m.insertAdjacentHTML('beforeend', `<p class="pending" style="margin-top:24px">${esc(msg || 'Data is temporarily unavailable.')}</p>`); }
  };
  window.AFQ = A;
})();
