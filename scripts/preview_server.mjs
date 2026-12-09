// 本地预览：用真实的 worker/index.js，资产从 site/ 读。测试口令 sub-test（订阅者）、pro-test（Premium）。
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import crypto from 'node:crypto';
import worker from '/home/claude/afq-assets/worker/index.js';
const SITE='/home/claude/afq-assets/site', sha=s=>crypto.createHash('sha256').update(s).digest('hex');
const env={SUB_KEY_HASHES:sha('sub-test'),PREMIUM_KEY_HASHES:sha('pro-test'),GRACE_UNTIL:'2000-01-01',
  ASSETS:{fetch:async r=>{const u=new URL(typeof r==='string'?r:r.url);let p=path.join(SITE,decodeURIComponent(u.pathname));
    if(fs.existsSync(p)&&fs.statSync(p).isDirectory())p=path.join(p,'index.html');
    if(!fs.existsSync(p))return new Response('not found',{status:404});
    const t={'.html':'text/html; charset=utf-8','.json':'application/json','.png':'image/png','.jpg':'image/jpeg','.ics':'text/calendar'}[path.extname(p)]||'application/octet-stream';
    return new Response(fs.readFileSync(p),{headers:{'Content-Type':t}});}}};
http.createServer(async(q,s)=>{const req=new Request('http://localhost:8787'+q.url,{headers:q.headers,redirect:'manual'});
  const r=await worker.fetch(req,env);const h={};r.headers.forEach((v,k)=>{if(k!=='set-cookie')h[k]=v;});
  const sc=r.headers.getSetCookie?.()||[];if(sc.length)h['set-cookie']=sc;
  s.writeHead(r.status,h);s.end(Buffer.from(await r.arrayBuffer()));}).listen(8787,()=>console.log('up'));
