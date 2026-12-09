// 订阅者门禁（方案 A）：周报里的看板链接带 ?k=口令。
// 口令正确 → 写入 30 天 cookie，去掉 ?k 后跳回同一页；之后凭 cookie 访问。
// 没有口令或口令失效 → 返回"订阅者专属"说明页（403）。
// 口令本身不进仓库：wrangler.jsonc 的 SUB_KEY_HASHES 只存 SHA-256，逗号分隔，可同时有效多个（换口令时新旧并存）。

const COOKIE = 'afq_sub';
const MAX_AGE = 30 * 24 * 3600;

// 不需要口令的路径：手机日历订阅（.ics）、站点图标、robots
const OPEN = [/^\/week\/[^/]+\.ics$/, /^\/favicon\.ico$/, /^\/robots\.txt$/];

async function sha256(s) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
}

function validHashes(env) {
  return String(env.SUB_KEY_HASHES || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
}

// 过渡期：第 2 期周报邮件在加口令前已发出，链接只有 utm_source=substack。
// GRACE_UNTIL 之前，这类访问直接放行并写入一个过渡 cookie；过期后自动失效。
function inGrace(env) {
  const g = String(env.GRACE_UNTIL || '');
  return g && new Date().toISOString().slice(0, 10) <= g;
}

// 两个版本：0 = 未订阅，1 = 周报订阅者（全景版），2 = 专业版（PREMIUM_KEY_HASHES，留空 = 还没有人是专业版）
async function tierOf(key, env) {
  const prem = String(env.PREMIUM_KEY_HASHES || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
  if (key && key.length <= 64 && prem.length && prem.includes(await sha256(key))) return 2;
  return (await isValid(key, env)) ? 1 : 0;
}

// /pro/ 下是专业版；/stress/ 只有专业版。非专业版用户：页面转到对应的全景版并弹出说明窗，数据返回 403。
async function serve(req, url, tier, env, cache) {
  const p = url.pathname, isData = p.endsWith('.json');
  const proOnly = p.startsWith('/pro/') || /^\/stress(\/|$)/.test(p);
  if (proOnly && tier < 2) {
    if (isData) return new Response('{"error":"pro only"}', { status: 403, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    const k = (p.replace(/^\/pro/, '').match(/^\/([a-z]+)/) || [])[1] || 'macro';
    const back = ['macro', 'fed', 'labor'].includes(k) ? '/' + k + '/' : '/';
    return new Response(null, { status: 302, headers: { Location: back + '#pro-' + k, 'Cache-Control': 'no-store' } });
  }
  const target = /^\/stress(\/|$)/.test(p) ? '/pro' + p : p;
  const res = target === p ? await env.ASSETS.fetch(req) : await env.ASSETS.fetch(new Request(new URL(target + url.search, url.origin).toString(), req));
  const r = withHeaders(res, { 'Cache-Control': cache, 'X-Robots-Tag': 'noindex' });
  if (!isData) r.headers.append('Set-Cookie', `afq_tier=${tier}; Max-Age=${MAX_AGE}; Path=/; Secure; SameSite=Lax`);
  return r;
}

async function isValid(key, env) {
  if (key === 'grace' && inGrace(env)) return true;
  if (!key || key.length > 64) return false;
  return validHashes(env).includes(await sha256(key));
}

function readCookie(req) {
  const m = (req.headers.get('Cookie') || '').match(/(?:^|;\s*)afq_sub=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : '';
}

function withHeaders(res, extra) {
  const r = new Response(res.body, res);
  for (const [k, v] of Object.entries(extra)) r.headers.set(k, v);
  return r;
}

const GATE = `<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>订阅者专属 · 谷哥看美股</title>
<style>
:root{--bg:#0a1120;--ink:#eef2f7;--ink2:#c9d3e0;--mut:#8a98ad;--cyan:#22d3ee;--amber:#e8b45a}
*{box-sizing:border-box;margin:0;padding:0}
body{min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink2);font:15px/1.7 "Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif;padding:24px}
.box{max-width:520px;width:100%;border:1px solid rgba(148,163,184,.22);border-radius:6px;padding:28px 26px;background:rgba(148,163,184,.03)}
.tag{display:inline-block;font-size:12px;color:var(--amber);border:1px solid rgba(232,180,90,.45);border-radius:999px;padding:1px 10px;margin-bottom:14px}
h1{font-size:24px;color:var(--ink);line-height:1.35;margin-bottom:10px}
p{margin-bottom:10px}
.btns{display:flex;flex-wrap:wrap;gap:10px;margin-top:18px}
a.b{display:inline-flex;align-items:center;min-height:42px;padding:0 18px;border-radius:999px;text-decoration:none;font-size:14px;white-space:nowrap}
a.b1{background:var(--cyan);color:#04202a;font-weight:700}a.b2{border:1px solid rgba(148,163,184,.35);color:var(--ink2)}
small{display:block;margin-top:18px;color:var(--mut);font-size:12.5px}
</style></head><body>
<div class="box">
<span class="tag">● 周报订阅者专属</span>
<h1>谷哥看美股 · 订阅者看板</h1>
<p>这里是 AFQ 投研看板 · 全景版：宏观看板、美联储观察、劳动力市场观察和本周美股日历，是《谷哥看美股》周报订阅者的专属内容。</p>
<p>已经订阅：请从<b style="color:var(--ink)">最近一期周报</b>里的看板链接进入，之后 30 天内在这台设备上可以直接打开。</p>
<div class="btns"><a class="b b1" href="https://afqresearch.com/#join">免费订阅周报 →</a><a class="b b2" href="https://newsletter.afqresearch.com/archive">往期周报 ↗</a></div>
<small>换了手机或浏览器、清过 cookie，都需要再从周报链接进入一次。 · AFQ Research · afqresearch.com</small>
</div></body></html>`;

export default {
  async fetch(req, env) {
    const url = new URL(req.url);

    // 主域名 afqresearch.com：公开的周报订阅页（site/home/），不经过门禁
    const host = url.hostname.toLowerCase();
    if (host === 'www.afqresearch.com') {
      url.hostname = 'afqresearch.com';
      return Response.redirect(url.toString(), 301);
    }
    if (host === 'afqresearch.com') {
      // 旧链接里的看板路径转到子域名
      if (/^\/(dashboard|macro|fed|stress|labor|week|pro)(\/|$)/.test(url.pathname)) {
        url.hostname = 'dashboard.afqresearch.com';
        return Response.redirect(url.toString(), 301);
      }
      const p = url.pathname === '/' || url.pathname === '/index.html' ? '/home/' : '/home' + url.pathname;
      const res = await env.ASSETS.fetch(new Request(new URL(p, url.origin).toString(), req));
      return withHeaders(res, { 'Cache-Control': 'public, max-age=300' });
    }

    if (OPEN.some(re => re.test(url.pathname))) return env.ASSETS.fetch(req);

    // 1) 带口令的链接：校验 → 写 cookie → 去掉 k 跳回
    const k = url.searchParams.get('k');
    if (k !== null) {
      url.searchParams.delete('k');
      const dest = url.pathname + (url.search || '') + url.hash;
      if ((await tierOf(k, env)) > 0) {
        // 非浏览器导航（定时任务的 WebFetch 等）：不跳转，直接返回内容
        if (req.headers.get('Sec-Fetch-Mode') !== 'navigate') {
          return serve(new Request(url.toString(), req), url, await tierOf(k, env), env, 'private, no-store');
        }
        return new Response(null, {
          status: 302,
          headers: {
            Location: dest,
            'Set-Cookie': `${COOKIE}=${encodeURIComponent(k)}; Max-Age=${MAX_AGE}; Path=/; Secure; HttpOnly; SameSite=Lax`,
            'Cache-Control': 'no-store',
          },
        });
      }
    }

    // 1b) 过渡期：从 Substack 邮件/网页点进来（无口令），放行并记住
    if (k === null && url.searchParams.get('utm_source') === 'substack' && inGrace(env) && !(await isValid(readCookie(req), env))) {
      const r = await serve(req, url, 1, env, 'private, no-store');
      r.headers.append('Set-Cookie', `${COOKIE}=grace; Max-Age=${MAX_AGE}; Path=/; Secure; HttpOnly; SameSite=Lax`);
      return r;
    }

    // 2) 已有有效 cookie：正常返回
    const tier = await tierOf(readCookie(req), env);
    if (tier > 0) return serve(req, url, tier, env, 'private, no-cache');

    // 3) 其余：说明页
    const isData = url.pathname.endsWith('.json');
    if (isData) return new Response('{"error":"subscribers only"}', { status: 403, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    return new Response(GATE, {
      status: 403,
      headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' },
    });
  },
};
