// 中文站（谷哥看美股）：afqresearch.com/cn/ 订阅页 + /cn/dashboard/ 全景版看板（订阅者口令门禁）。
// 看板文件仍在 site/ 根下（各定时任务照旧写 site/<看板>/），这里把 /cn/dashboard/<x> 映射到 /<x>，
// 并在返回 HTML 时给站内绝对路径加上前缀。dashboard.afqresearch.com 上的非浏览器请求（定时任务 WebFetch、日历订阅）不加前缀，照旧服务。
//
// 门禁（方案 A）：周报里的看板链接带 ?k=口令。口令正确 → 写入 30 天 cookie，去掉 ?k 后跳回同一页；之后凭 cookie 访问。
// 口令本身不进仓库：wrangler.jsonc 的 SUB_KEY_HASHES 只存 SHA-256，逗号分隔，可同时有效多个（换口令时新旧并存）。

const COOKIE = 'afq_sub';
const MAX_AGE = 30 * 24 * 3600;
export const CN_DASH = '/cn/dashboard';

// 不需要口令的路径（看板内路径）：手机日历订阅（.ics）、站点图标、robots
const OPEN = [/^\/week\/[^/]+\.ics$/, /^\/favicon\.ico$/, /^\/robots\.txt$/];

// 看板站内的一级目录：HTML 里以这些开头的绝对路径要加 /cn/dashboard 前缀
const DIRS = 'macro|fed|labor|liquidity|inflation|record|week|stress|pro|assets|dashboard|sectors|reflex';
const RE_ABS = new RegExp('(["\'`(])/(' + DIRS + ')(?=[/"\'`#?)])', 'g');

export function prefixHtml(s, pre) {
  if (!pre) return s;
  return s.replace(RE_ABS, '$1' + pre + '/$2')
    .replace(/href="\/(#[^"]*)?"/g, (m, h) => 'href="' + pre + '/' + (h || '') + '"');
}

async function sha256(s) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
}

function validHashes(env) {
  return String(env.SUB_KEY_HASHES || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
}

// 过渡期：第 2 期周报邮件在加口令前已发出，链接只有 utm_source=substack。GRACE_UNTIL 之前放行并写过渡 cookie。
function inGrace(env) {
  const g = String(env.GRACE_UNTIL || '');
  return g && new Date().toISOString().slice(0, 10) <= g;
}

async function isValid(key, env) {
  if (key === 'grace' && inGrace(env)) return true;
  if (!key || key.length > 64) return false;
  return validHashes(env).includes(await sha256(key));
}

// 两个版本：0 = 未订阅，1 = 周报订阅者（全景版），2 = 专业版（PREMIUM_KEY_HASHES；中文站不公开专业版，只给 Grant 自用和周报初稿任务）
export async function tierOf(key, env) {
  const prem = String(env.PREMIUM_KEY_HASHES || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
  if (key && key.length <= 64 && prem.length && prem.includes(await sha256(key))) return 2;
  return (await isValid(key, env)) ? 1 : 0;
}

export function readCookie(req) {
  const m = (req.headers.get('Cookie') || '').match(/(?:^|;\s*)afq_sub=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : '';
}

export function withHeaders(res, extra) {
  const r = new Response(res.body, res);
  for (const [k, v] of Object.entries(extra)) r.headers.set(k, v);
  return r;
}

// 取看板静态文件（inner = 看板内路径），HTML 加前缀
async function asset(req, env, inner, search, pre) {
  const origin = new URL(req.url).origin;
  if (pre && !/\.[a-z0-9]+$/i.test(inner) && !inner.endsWith('/')) {
    return new Response(null, { status: 301, headers: { Location: pre + inner + '/' + (search || '') } });
  }
  const res = await env.ASSETS.fetch(new Request(origin + inner + (search || ''), req));
  if (pre && [301, 302, 303, 307, 308].includes(res.status)) {
    const loc = res.headers.get('Location') || '';
    return new Response(null, { status: res.status, headers: { Location: loc.startsWith('/') ? pre + loc : loc } });
  }
  const ct = res.headers.get('Content-Type') || '';
  if (!pre || !ct.includes('text/html') || res.status >= 300) return res;
  const body = prefixHtml(await res.text(), pre);
  const h = new Headers(res.headers); h.delete('Content-Length'); h.delete('ETag');
  return new Response(body, { status: res.status, headers: h });
}

// /pro/ 是专业版（中文站不公开，只有专业版口令能看）。非专业版用户：页面转到对应的全景版，数据返回 403。
async function serve(req, inner, search, tier, env, cache, pre) {
  const isData = inner.endsWith('.json');
  if (inner.startsWith('/pro/') && tier < 2) {
    if (isData) return new Response('{"error":"pro only"}', { status: 403, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    const k = (inner.replace(/^\/pro/, '').match(/^\/([a-z]+)/) || [])[1] || 'macro';
    const back = ['macro', 'fed', 'labor', 'stress', 'liquidity', 'inflation'].includes(k) ? '/' + k + '/' : '/';
    return new Response(null, { status: 302, headers: { Location: pre + back, 'Cache-Control': 'no-store' } });
  }
  const res = await asset(req, env, inner, search, pre);
  const r = withHeaders(res, { 'Cache-Control': cache, 'X-Robots-Tag': 'noindex' });
  if (!isData) r.headers.append('Set-Cookie', `afq_tier=${tier}; Max-Age=${MAX_AGE}; Path=${pre || '/'}; Secure; SameSite=Lax`);
  return r;
}

// 看板（全景版）。pre = '/cn/dashboard'（主域名）或 ''（dashboard 子域名的非浏览器请求）
export async function dashboard(req, env, pre) {
  const url = new URL(req.url);
  let inner = url.pathname.slice(pre.length) || '/';
  if (pre && url.pathname === pre) return Response.redirect(url.origin + pre + '/' + url.search, 301);
  if (inner === '/dashboard' || inner.startsWith('/dashboard/')) {   // 最早的旧地址
    return new Response(null, { status: 301, headers: { Location: pre + '/macro/' + url.search } });
  }
  if (OPEN.some(re => re.test(inner))) return asset(req, env, inner, url.search, pre);
  const cookiePath = pre || '/';

  // 1) 带口令的链接：校验 → 写 cookie → 去掉 k 跳回
  const k = url.searchParams.get('k');
  if (k !== null) {
    url.searchParams.delete('k');
    const tier = await tierOf(k, env);
    if (tier > 0) {
      // 非浏览器导航（定时任务的 WebFetch 等）：不跳转，直接返回内容
      if (req.headers.get('Sec-Fetch-Mode') !== 'navigate') return serve(req, inner, url.search, tier, env, 'private, no-store', pre);
      return new Response(null, {
        status: 302,
        headers: {
          Location: url.pathname + (url.search || ''),
          'Set-Cookie': `${COOKIE}=${encodeURIComponent(k)}; Max-Age=${MAX_AGE}; Path=${cookiePath}; Secure; HttpOnly; SameSite=Lax`,
          'Cache-Control': 'no-store',
        },
      });
    }
  }

  // 1b) 过渡期：从 Substack 邮件/网页点进来（无口令），放行并记住
  if (k === null && url.searchParams.get('utm_source') === 'substack' && inGrace(env) && !(await isValid(readCookie(req), env))) {
    const r = await serve(req, inner, url.search, 1, env, 'private, no-store', pre);
    r.headers.append('Set-Cookie', `${COOKIE}=grace; Max-Age=${MAX_AGE}; Path=${cookiePath}; Secure; HttpOnly; SameSite=Lax`);
    return r;
  }

  // 2) 已有有效 cookie：正常返回
  const tier = await tierOf(readCookie(req), env);
  if (tier > 0) return serve(req, inner, url.search, tier, env, 'private, no-cache', pre);

  // 3) 其余：说明页
  if (inner.endsWith('.json')) return new Response('{"error":"subscribers only"}', { status: 403, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
  return new Response(GATE, { status: 403, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' } });
}

// /cn/ 订阅页（文件在 site/home/）
export async function home(req, env) {
  const url = new URL(req.url);
  if (url.pathname === '/cn') return Response.redirect(url.origin + '/cn/' + url.search, 301);
  const rest = url.pathname.slice(3);                    // '/…'
  const p = rest === '/' || rest === '/index.html' ? '/home/' : '/home' + rest;
  const res = await env.ASSETS.fetch(new Request(url.origin + p, req));
  return withHeaders(res, { 'Cache-Control': 'public, max-age=300' });
}

const GATE = `<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>订阅者专属 · 谷哥看美股</title>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@700;900&family=Noto+Sans+SC:wght@400;500&family=IBM+Plex+Mono:wght@400&display=swap" rel="stylesheet">
<style>
/* 墨金 G1 */
:root{--bg:#100f0d;--ink:#ece6d8;--ink-2:#9a9282;--ink-3:#6f685b;--gold:#c9a96a;--gold-line:rgba(201,169,106,.45);--gold-faint:rgba(201,169,106,.18)}
*{box-sizing:border-box;margin:0;padding:0}
body{min-height:100vh;display:grid;place-items:center;background:radial-gradient(ellipse at 15% 0%,#1d1a15 0%,var(--bg) 50%) fixed;color:var(--ink-2);font:14px/1.8 "Noto Sans SC","Noto Sans CJK SC","PingFang SC",sans-serif;padding:24px}
body::before,body::after{content:"";position:fixed;pointer-events:none}
body::before{inset:12px;border:1px solid var(--gold-line)}body::after{inset:17px;border:1px solid var(--gold-faint)}
.box{max-width:520px;width:100%;text-align:center}
.tag{display:block;font:400 11px/1.6 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:3px;color:var(--gold);margin-bottom:18px}
h1{font:900 30px/1.35 "Noto Serif SC","Noto Serif CJK SC","Songti SC",serif;letter-spacing:2px;color:var(--ink);margin-bottom:6px}
h1+.rule{width:56px;height:1px;background:var(--gold);margin:16px auto 20px}
p{margin-bottom:10px;text-align:left}
p b{color:var(--ink);font-weight:500}
.btns{display:flex;flex-wrap:wrap;justify-content:center;gap:12px;margin-top:24px}
a.b{display:inline-flex;align-items:center;height:38px;padding:0 18px;border-radius:2px;text-decoration:none;font:400 12px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:2px;white-space:nowrap;border:1px solid var(--gold);color:var(--gold)}
a.b:hover{background:var(--gold);color:var(--bg)}
a.b2{border-color:var(--gold-line);color:var(--ink-2)}
small{display:block;margin-top:26px;padding-top:14px;border-top:1px solid var(--gold-faint);color:var(--ink-3);font-size:11px}
.wm{display:block;margin-top:10px;font:900 14px/1 "Noto Serif SC",serif;letter-spacing:4px;color:var(--ink)}.wm span{font:400 10px/1 "IBM Plex Mono",monospace;letter-spacing:3px;color:var(--gold);margin-left:10px}
@media(max-width:480px){body::before{inset:0 0 auto 0;height:0;border:0;border-top:2px solid var(--gold)}body::after{display:none}h1{font-size:24px}}
</style></head><body>
<div class="box">
<span class="tag">AFQ RESEARCH · SUBSCRIBERS ONLY</span>
<h1>订阅者专属</h1><div class="rule"></div>
<p>这里是 AFQ 投研看板 · 全景版：宏观看板、美联储观察、劳动力市场观察和本周美股日历，是《谷哥看美股》周报订阅者的专属内容。</p>
<p>已经订阅：请从<b>最近一期周报</b>里的看板链接进入，之后 30 天内在这台设备上可以直接打开。</p>
<div class="btns"><a class="b b1" href="/cn/#join">免费订阅周报 →</a><a class="b b2" href="https://newsletter.afqresearch.com/archive">往期周报 ↗</a></div>
<small>换了手机或浏览器、清过 cookie，都需要再从周报链接进入一次。<span class="wm">谷哥看美股<span>AFQ RESEARCH</span></span></small>
</div></body></html>`;