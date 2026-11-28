// аудит 3.x: корзина — число вложенных записей (индекс детей) и время открытия страницы с 4000 удалёнными вещами
const { chromium } = require('playwright'); const http=require('http'); const fs=require('fs');
const path=require('path'); const D=path.join(__dirname,'..','..','custom_components','korobki')+'/'; const now=Date.now();
const mk=(id,t,p,n,x={})=>Object.assign({id,t,p,n,c:null,q:t==='item'?1:null,tg:[],note:'',ph:[],o:1,qr:'',base:'',u:now,d:false,r:1,dv:''},x);
const recs=[mk('root','home',null,'Дом'), mk('p1','place','root','Гараж',{d:true}),
  mk('b1','box','p1','Коробка 1',{d:true}), mk('b2','box','p1','Коробка 2',{d:true}), mk('b3','box','p1','Коробка 3',{d:true})];
for(let i=0;i<4000;i++) recs.push(mk('i'+i,'item','root','Вещь '+i,{d:true,u:now-i}));
const server=http.createServer((req,res)=>{ const u=req.url.split('?')[0];
 res.setHeader('Access-Control-Allow-Origin','*'); res.setHeader('Access-Control-Allow-Headers','authorization,content-type'); res.setHeader('Access-Control-Allow-Methods','GET,POST,PUT,DELETE');
 if(req.method==='OPTIONS'){res.statusCode=204;res.end();return;}
 if(u==='/api/korobki/backup'){res.setHeader('content-type','application/json');res.end('{}');return;}
 if(u==='/api/korobki/sync'){ let body=''; req.on('data',c=>body+=c); req.on('end',()=>{
   res.setHeader('content-type','application/json');
   res.end(JSON.stringify({rev:100,head:100,more:false,rest:0,version:'0.11.0',records:recs.map(r=>({...r,r:100})),conflicts:[],nconf:0,fixes:0}));
 }); return; }
 if(u.startsWith('/api/')){ res.setHeader('content-type','application/json'); res.end('{}'); return; }
 if(u==='/korobki_app/index.html'){res.setHeader('content-type','text/html');res.end(fs.readFileSync(D+'app/index.html'));return;}
 if(u==='/korobki_static/korobki-panel.js'){res.setHeader('content-type','text/javascript');res.end(fs.readFileSync(D+'frontend/korobki-panel.js','utf8').replace('__KOROBKI_VERSION__','0.11.0'));return;}
 res.statusCode=404;res.end();});
(async()=>{ await new Promise(r=>server.listen(0,r)); const base='http://localhost:'+server.address().port+'/korobki_app/index.html';
 const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:440,height:956},hasTouch:true,isMobile:true});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 const until=async(f,ms=30000)=>{const t0=Date.now(); while(Date.now()-t0<ms){ try{ if(await f()) return true; }catch(e){} await p.waitForTimeout(200);} return false; };
 await p.addInitScript(()=>{try{localStorage.setItem('korobki-token','t')}catch(e){}});
 await p.goto(base);
 await until(()=>p.evaluate(()=>!!document.querySelector('korobki-panel')&&!!document.querySelector('korobki-panel').shadowRoot.querySelector('[data-trash]')));
 const t0=Date.now();
 await p.evaluate(()=>document.querySelector('korobki-panel').shadowRoot.querySelector('[data-trash]').click());
 await until(()=>p.evaluate(()=>document.querySelector('korobki-panel').shadowRoot.querySelectorAll('.list .card').length>0));
 const ms=Date.now()-t0;
 const r=await p.evaluate(()=>{ const sr=document.querySelector('korobki-panel').shadowRoot; const cards=sr.querySelectorAll('.list .card');
   const txt=sr.querySelector('.list').textContent; return { n: cards.length, kids: /внутри записей: 3/.test(txt), ok: /Гараж/.test(txt) }; });
 console.log('trash kids ok: ' + (r.kids && r.ok) + ' | cards: ' + r.n + ' | fast: ' + (ms < 4000) + ' (' + ms + ' мс)');
 console.log('errors', JSON.stringify(errs));
 await b.close(); server.close(); process.exit(0); })();
