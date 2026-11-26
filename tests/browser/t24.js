// аудит 1.7: откат ревизии сервера (восстановление из копии). Клиент сбрасывает курсор и пересинхронизируется
const { chromium } = require('playwright'); const http=require('http'); const fs=require('fs');
const path=require('path'); const D=path.join(__dirname,'..','..','custom_components','korobki')+'/'; const now=Date.now();
const mk=(id,t,p,n,x={})=>Object.assign({id,t,p,n,c:null,q:t==='item'?1:null,tg:[],note:'',ph:[],o:1,qr:'',base:'',u:now,d:false,r:1,dv:''},x);
const recs=[mk('root','home',null,'Дом'),mk('p1','place','root','Гараж')];
let restored=false; const sinces=[];
const server=http.createServer((req,res)=>{ const u=req.url.split('?')[0];
 res.setHeader('Access-Control-Allow-Origin','*'); res.setHeader('Access-Control-Allow-Headers','authorization,content-type'); res.setHeader('Access-Control-Allow-Methods','GET,POST,PUT,DELETE');
 if(req.method==='OPTIONS'){res.statusCode=204;res.end();return;}
 if(u==='/api/korobki/backup'){res.setHeader('content-type','application/json');res.end('{}');return;}
 if(u==='/api/korobki/sync'){ let body=''; req.on('data',c=>body+=c); req.on('end',()=>{
   let since=0; try{ since=JSON.parse(body).since||0; }catch(e){}
   sinces.push(since);
   res.setHeader('content-type','application/json');
   // после восстановления из копии ревизия сервера меньше всех прежних курсоров
   const rev = restored ? 5 : 100;
   res.end(JSON.stringify({rev, head: rev, more:false, rest:0, version:'0.10.5', records: restored && since===0 ? recs.map(r=>({...r,r:5})) : (restored ? [] : recs.map(r=>({...r,r:100}))), conflicts:[], nconf:0, fixes:0}));
 }); return; }
 if(u.startsWith('/api/')){ res.setHeader('content-type','application/json'); res.end('{}'); return; }
 if(u==='/korobki_app/index.html'){res.setHeader('content-type','text/html');res.end(fs.readFileSync(D+'app/index.html'));return;}
 if(u==='/korobki_static/korobki-panel.js'){res.setHeader('content-type','text/javascript');res.end(fs.readFileSync(D+'frontend/korobki-panel.js','utf8').replace('__KOROBKI_VERSION__','0.10.5'));return;}
 res.statusCode=404;res.end();});
(async()=>{ await new Promise(r=>server.listen(0,r)); const base='http://localhost:'+server.address().port+'/korobki_app/index.html';
 const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:440,height:956},hasTouch:true,isMobile:true});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 const until=async(f,ms=20000)=>{const t0=Date.now(); while(Date.now()-t0<ms){ try{ if(await f()) return true; }catch(e){} await p.waitForTimeout(200);} return false; };
 await p.addInitScript(()=>{try{localStorage.setItem('korobki-token','t')}catch(e){}});
 await p.goto(base);
 await until(()=>p.evaluate(()=>!!document.querySelector('korobki-panel')&&/Гараж/.test(document.querySelector('korobki-panel').shadowRoot.innerHTML)));
 await until(()=>sinces.length>=1);
 const before=sinces.length;
 restored=true;
 await p.evaluate(()=>window.dispatchEvent(new Event('online')));
 await until(()=>sinces.slice(before).includes(0), 15000);
 const after=sinces.slice(before);
 const i=after.indexOf(0);
 console.log('rollback resync: ' + (i>=0 && after[0]!==0 ? true : false) + ' | since after restore ' + JSON.stringify(after));
 console.log('errors', JSON.stringify(errs));
 await b.close(); server.close(); process.exit(0); })();
