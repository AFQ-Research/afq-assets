// afqresearch.com：一个域名，两个互不隶属的网站。
//   /       两个入口（site/root/）
//   /cn/    谷哥财经观察：订阅页 + /cn/dashboard/ 全景版看板 → worker/cn.js
//   /en/    AFQ Research：公开页 + /en/app/ 登录后的完整看板 → worker/en.js
// dashboard.afqresearch.com：旧中文看板地址。浏览器访问 301 到 /cn/dashboard/；非浏览器请求（定时任务、日历订阅）照旧直接服务。
// 两个站的代码、页面文件、cookie（Path=/cn、Path=/en）都分开；共用的只有这个分流文件。

import { dashboard, home, CN_DASH, tierOf, readCookie } from './cn.js';
import { english } from './en.js';

const LEGACY = /^\/(dashboard|macro|fed|stress|labor|liquidity|inflation|week|pro|sectors|reflex|record)(\/|$)/;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const host = url.hostname.toLowerCase();
    const p = url.pathname;

    if (host === 'www.afqresearch.com') {
      url.hostname = 'afqresearch.com';
      return Response.redirect(url.toString(), 301);
    }

    if (host === 'dashboard.afqresearch.com') {
      // 12-13 的英文试做版：转到英文站对应的公开页
      const en = p.match(/^\/en(?:\/([a-z]+))?/);
      if (en) return Response.redirect('https://afqresearch.com/en/dashboards/' + (en[1] ? en[1] + '/' : ''), 301);
      if (req.headers.get('Sec-Fetch-Mode') === 'navigate') {
        // 已在子域名上通过门禁的读者：把口令带过去，到新地址后自动写入新 cookie，不用再从周报进一次
        const c = readCookie(req);
        if (c && !url.searchParams.has('k') && (await tierOf(c, env)) > 0) url.searchParams.set('k', c);
        return Response.redirect('https://afqresearch.com' + CN_DASH + p + url.search, 302);
      }
      return dashboard(req, env, '');
    }

    // 主域名（本地预览 localhost / workers.dev 也走这里）
    if (p === '/' || p === '/index.html') {
      const res = await env.ASSETS.fetch(new Request(url.origin + '/root/', req));
      const r = new Response(res.body, res);
      r.headers.set('Cache-Control', 'public, max-age=300');
      return r;
    }
    if (p === CN_DASH || p.startsWith(CN_DASH + '/')) return dashboard(req, env, CN_DASH);
    if (p === '/cn' || p.startsWith('/cn/')) return home(req, env);
    if (p === '/en' || p.startsWith('/en/')) return english(req, env);
    if (LEGACY.test(p)) return Response.redirect(url.origin + CN_DASH + p + url.search, 301);
    // 订阅页里引用的根路径图片（背景图、分享图）、站点图标
    if (/^\/(floor\.jpg|share\.jpg)$/.test(p)) return env.ASSETS.fetch(new Request(url.origin + '/home' + p, req));
    if (/^\/(favicon\.ico|robots\.txt|root\/[\w.-]+\.(png|jpg|svg|webp))$/.test(p)) return env.ASSETS.fetch(req);
    return new Response('Not found', { status: 404, headers: { 'Content-Type': 'text/plain' } });
  },
};
