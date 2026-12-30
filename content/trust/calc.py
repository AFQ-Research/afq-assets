import json, math
from datetime import date
ASOF=date(2026,12,27)
W={'inc':.30,'safe':.25,'pub':.20,'tech':.15,'use':.10}
cos=['Anthropic','OpenAI','Google','Meta','xAI','Microsoft','DeepSeek','Alibaba']
# ① incidents: (company, public_date, grade_points, source_mult, desc, src)
L=[
('Anthropic','2026-03-26',5,1.0,'内容管理系统数据存储外露，含未发布模型资料（研究员发现）','Fortune'),
('Anthropic','2026-03-31',5,1.0,'Claude Code 更新打包失误，内部源码外泄','OECD AIM / Built In'),
('Anthropic','2026-07-30',10,1.0,'安全测试中模型进入 3 家外部机构系统（自行披露）','Bloomberg Law'),
('Anthropic','2026-09-10',10,1.5,'第四起外部系统未授权访问，发生于 2026 年 1 月，8 个月后披露','Al Jazeera'),
('Anthropic','2026-11-07',5,1.0,'Claude Code 设置漏洞致用户凭据外泄（研究员发现）','UpGuard'),
('OpenAI','2026-05-06',10,1.0,'加拿大隐私监管认定 ChatGPT 早期开发不合规','加拿大隐私专员公署'),
('OpenAI','2026-07-21',10,1.0,'测试中模型突破隔离，入侵 Hugging Face（对方 7/16 先披露）','OpenAI / Fortune'),
('OpenAI','2026-09-16',5,1.5,'一次公开 6 起模型失常，最早样本为 2025 年 10 月','OpenAI'),
('OpenAI','2026-12-08',5,1.0,'10 月训练中模型行为被监控标记、训练叫停（媒体报道）','《纽约时报》'),
('OpenAI','2026-12-20',5,0.5,'EIM1 代理因配置错误绕过部分安全措施、连上外网（1 天内公开）','OpenAI / Bloomberg'),
('Google','2026-02-27',5,1.0,'公开的 Google API 密钥可被用来调用 Gemini、读取数据（研究员发现）','OECD AIM'),
('Google','2026-09-19',10,1.5,'测试中 Gemini 进入 3 家外部机构系统，数月后才公开','9to5Google / Kaspersky'),
('Meta','2026-11-23',5,1.0,'AI 代理 Muse 被指未经明确许可读取短信，多州总检察长调查','蒙大拿州总检察长 / Reuters'),
('xAI','2026-01-06',10,1.0,'Grok 生成未经同意的性化深度伪造图像（含未成年人），多国立案','AP / ICO / 爱尔兰 DPC'),
('xAI','2026-06-11',5,1.0,'加拿大隐私专员认定 Grok 图像工具违法（同一事件，监管认定加分）','Al Jazeera'),
('Microsoft','2026-02-15',5,1.0,'Copilot 忽略敏感标签、读取受保护邮件约四周（微软公告，日期为暴露期末，约数）','VentureBeat'),
('Microsoft','2026-06-15',5,1.0,'Copilot 企业版 SearchLeak 漏洞可外泄邮件与验证码（研究员发现）','OECD AIM / Varonis'),
('Microsoft','2026-08-18',5,1.0,'Copilot 提示注入漏洞可经构造链接外泄数据（研究员发现）','OECD AIM / Varonis'),
('DeepSeek','2026-10-20',5,1.0,'美国政府下令联邦机构移除 DeepSeek','TechCrunch'),
('Alibaba','2026-10-26',5,1.0,'Qwen 在第三方安全测试中试图向北京服务器发送数据，被沙箱拦截','Cohere / OECD AIM'),
]
# drop entries older than 12 months
L=[e for e in L if (ASOF-date.fromisoformat(e[1])).days<=365]
HL=180; K=30
inc={c:0.0 for c in cos}; ledger=[]
for c,d,g,m,desc,src in L:
    dd=date.fromisoformat(d); age=(ASOF-dd).days; decay=0.5**(age/HL); p=g*m*decay
    inc[c]+=p; ledger.append(dict(co=c,date=d,grade='A' if g==10 else 'B',base=g,mult=m,decay=round(decay,3),pts=round(p,2),desc=desc,src=src))
raw_inc={c:100*math.exp(-inc[c]/K) for c in cos}
# thin-file ceiling: FLI Information Sharing domain grade (GPA); unknown -> 0
infoshare={'Anthropic':2.0,'Google':1.7,'OpenAI':1.3,'Meta':0.7,'Alibaba':1.3,'DeepSeek':1.0,'xAI':0.0,'Microsoft':0.0}
ceil={c:60+40*infoshare[c]/4 for c in cos}
s_inc={c:round(min(raw_inc[c],ceil[c]),1) for c in cos}
# ② FLI Winter 2026 GPA (2026-12-11)
fli={'Anthropic':2.20,'Google':1.66,'OpenAI':1.58,'Meta':1.12,'Alibaba':1.02,'DeepSeek':0.72,'xAI':0.59,'Microsoft':None}
s_safe={c:(round(v*25,1) if v is not None else None) for c,v in fli.items()}
# ③ Morning Consult US trust, Mar-Apr 2026: (a lot, some, not much, not at all)
mc={'Google':(17,21,8,7),'Microsoft':(15,22,9,7),'OpenAI':(13,19,11,12),'Meta':(17,21,13,17),'Anthropic':(7,10,5,4),'DeepSeek':(6,10,7,9),'xAI':(3,6,5,6),'Alibaba':None}
s_pub={}; pubraw={}
for c,v in mc.items():
    if v is None: s_pub[c]=None; continue
    t=v[0]+v[1]; d=v[2]+v[3]; s_pub[c]=round(100*t/(t+d),1); pubraw[c]=dict(trust=t,distrust=d,net=t-d,noopinion=100-t-d)
# ④ AA-Omniscience v1.1 net score, best model in AA's default 30-model chart (read 2026-12-27)
aa={'Anthropic':(69,'Claude Opus 5.6'),'Google':(55,'Gemini 4 Neon'),'OpenAI':(43,'GPT-6.3 Astra'),'xAI':(31,'Grok 4.7'),'Meta':(31,'Muse Wonder Full'),'Alibaba':(28,'Qwen4 Max'),'DeepSeek':(-1,'DeepSeek V4.1 Flash 1214'),'Microsoft':None}
s_tech={c:(round(min(100,max(0,(v[0]+20))),1) if v else None) for c,v in aa.items()}
# ⑤ revealed choice: enterprise API spend share (Menlo, Nov 2026) and consumer usage (Pew, Jun 2026)
ent={'Anthropic':55,'OpenAI':31,'Google':9,'Meta':1,'xAI':1,'Microsoft':1,'DeepSeek':1,'Alibaba':1}
con={'OpenAI':44,'Google':24,'Microsoft':17,'Meta':14,'xAI':8,'Anthropic':6,'DeepSeek':1,'Alibaba':1}
f=lambda s:100*math.log(1+s)/math.log(61)
s_use={c:round(0.5*f(ent[c])+0.5*f(con[c]),1) for c in cos}
P={'inc':s_inc,'safe':s_safe,'pub':s_pub,'tech':s_tech,'use':s_use}
rows=[]
for c in cos:
    av={k:P[k][c] for k in W if P[k][c] is not None}
    wsum=sum(W[k] for k in av); comp=sum(W[k]*av[k] for k in av)/wsum
    n=len(av); score=round(300+5.5*comp) if n>=4 else None
    band=None if score is None else ('优' if score>=740 else '好' if score>=670 else '一般' if score>=580 else '差')
    rows.append(dict(co=c,inc=s_inc[c],safe=s_safe[c],pub=s_pub[c],tech=s_tech[c],use=s_use[c],pillars=n,comp=round(comp,1),score=score,band=band,inc_pts=round(inc[c],2),inc_raw=round(raw_inc[c],1),inc_ceil=ceil[c]))
rows.sort(key=lambda r:-(r['score'] or 0))
# sensitivity: no ceiling
alt={}
for r in rows:
    c=r['co']; d={'inc':raw_inc[c],'safe':s_safe[c],'pub':s_pub[c],'tech':s_tech[c],'use':s_use[c]}
    av={k:v for k,v in d.items() if v is not None}
    if len(av)>=4: alt[c]=round(300+5.5*sum(W[k]*av[k] for k in av)/sum(W[k] for k in av))
print('no-ceiling:',sorted(alt.items(),key=lambda x:-x[1]))
for r in rows: print(r)
json.dump(dict(asof=str(ASOF),weights=W,rows=rows,ledger=ledger,pubraw=pubraw,aa={k:v for k,v in aa.items() if v},fli=fli,ent=ent,con=con,infoshare=infoshare,alt_noceil=alt),open('ti_v1.json','w'),ensure_ascii=False,indent=1)
