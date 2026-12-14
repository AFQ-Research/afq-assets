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

// /pro/ 下是专业版（暂不公开，只有专业版口令能看）。非专业版用户：页面转到对应的全景版，数据返回 403。
async function serve(req, url, tier, env, cache) {
  const p = url.pathname, isData = p.endsWith('.json');
  const proOnly = p.startsWith('/pro/');
  if (proOnly && tier < 2) {
    if (isData) return new Response('{"error":"pro only"}', { status: 403, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
    const k = (p.replace(/^\/pro/, '').match(/^\/([a-z]+)/) || [])[1] || 'macro';
    const back = ['macro', 'fed', 'labor', 'stress', 'liquidity', 'inflation'].includes(k) ? '/' + k + '/' : '/';
    return new Response(null, { status: 302, headers: { Location: back, 'Cache-Control': 'no-store' } });
  }
  const target = p;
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
<div class="btns"><a class="b b1" href="https://afqresearch.com/#join">免费订阅周报 →</a><a class="b b2" href="https://newsletter.afqresearch.com/archive">往期周报 ↗</a></div>
<small>换了手机或浏览器、清过 cookie，都需要再从周报链接进入一次。<span class="wm">谷哥看美股<span>AFQ RESEARCH</span></span></small>
</div></body></html>`;

const GATE_EN = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Subscribers only · AFQ Research</title>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@700;900&family=Noto+Sans+SC:wght@400;500&family=IBM+Plex+Mono:wght@400&display=swap" rel="stylesheet">
<style>
:root{--bg:#100f0d;--ink:#ece6d8;--ink-2:#9a9282;--ink-3:#6f685b;--gold:#c9a96a;--gold-line:rgba(201,169,106,.45);--gold-faint:rgba(201,169,106,.18)}
*{box-sizing:border-box;margin:0;padding:0}
body{min-height:100vh;display:grid;place-items:center;background:radial-gradient(ellipse at 15% 0%,#1d1a15 0%,var(--bg) 50%) fixed;color:var(--ink-2);font:14px/1.8 "Noto Sans SC",sans-serif;padding:24px}
body::before,body::after{content:"";position:fixed;pointer-events:none}
body::before{inset:12px;border:1px solid var(--gold-line)}body::after{inset:17px;border:1px solid var(--gold-faint)}
.box{max-width:520px;width:100%;text-align:center}
.tag{display:block;font:400 11px/1.6 "IBM Plex Mono",monospace;letter-spacing:3px;color:var(--gold);margin-bottom:18px}
h1{font:900 30px/1.35 "Noto Serif SC",serif;color:var(--ink);margin-bottom:6px}
h1+.rule{width:56px;height:1px;background:var(--gold);margin:16px auto 20px}
p{margin-bottom:10px;text-align:left}
p b{color:var(--ink);font-weight:500}
small{display:block;margin-top:26px;padding-top:14px;border-top:1px solid var(--gold-faint);color:var(--ink-3);font-size:11px}
.wm{display:block;margin-top:10px;font:900 14px/1 "Noto Serif SC",serif;letter-spacing:2px;color:var(--ink)}.wm span{font:400 10px/1 "IBM Plex Mono",monospace;letter-spacing:3px;color:var(--gold);margin-left:10px}
@media(max-width:480px){body::before{inset:0 0 auto 0;height:0;border:0;border-top:2px solid var(--gold)}body::after{display:none}h1{font-size:24px}}
</style></head><body>
<div class="box">
<span class="tag">AFQ RESEARCH · SUBSCRIBERS ONLY</span>
<h1>Subscribers only</h1><div class="rule"></div>
<p>The AFQ Dashboard (cross-asset, liquidity, inflation and the public record) is available to subscribers.</p>
<p>Already have access? Open the dashboard from the <b>link you were given</b>. After that it opens directly on this device for 30 days.</p>
<small>A new phone or browser, or cleared cookies, needs the link once more.<span class="wm">AFQ Research<span>DASHBOARD</span></span></small>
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
      if (/^\/(dashboard|macro|fed|stress|labor|week|pro|sectors|reflex|record)(\/|$)/.test(url.pathname)) {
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
    return new Response(url.pathname.startsWith('/en/') || url.pathname === '/en' ? GATE_EN : GATE, {
      status: 403,
      headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex' },
    });
  },
};
