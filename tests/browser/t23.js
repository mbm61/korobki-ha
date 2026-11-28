// аудит 1.2: серверные записи санитизируются (q, n, note, o, t, d, u). Количество выводится экранированным
const { chromium } = require('playwright'); const http=require('http'); const fs=require('fs');
const path=require('path'); const D=path.join(__dirname,'..','..','custom_components','korobki')+'/'; const now=Date.now();
const mk=(id,t,p,n,x={})=>Object.assign({id,t,p,n,c:null,q:t==='item'?1:null,tg:[],note:'',ph:[],o:1,qr:'',base:'',u:now,d:false,r:1,dv:''},x);
const recs=[mk('root','home',null,'Дом'),mk('p1','place','root','Гараж'),
 mk('b1','box','p1','Ящик'),
 mk('i1','item','b1','Дрель',{q:'<img src=x onerror=window.__x=9>'}),
 mk('i2','item','b1','Шуруп',{q:'7',note:{evil:1},o:'bad',d:0,u:'x'}),
 mk('h1','hack','root','Взлом')];
const server=http.createServer((req,res)=>{ const u=req.url.split('?')[0];
 res.setHeader('Access-Control-Allow-Origin','*'); res.setHeader('Access-Control-Allow-Headers','authorization,content-type'); res.setHeader('Access-Control-Allow-Methods','GET,POST,PUT,DELETE');
 if(req.method==='OPTIONS'){res.statusCode=204;res.end();return;}
 if(u==='/api/korobki/backup'){res.setHeader('content-type','application/json');res.end('{}');return;}
 if(u.startsWith('/api/')){ req.resume(); req.on('end',()=>{res.setHeader('content-type','application/json'); res.end(JSON.stringify({rev:9,head:9,more:false,rest:0,version:'0.11.0',records:recs.map(r=>({...r})),conflicts:[],nconf:0,fixes:0}));}); return;}
 if(u==='/korobki_app/index.html'){res.setHeader('content-type','text/html');res.end(fs.readFileSync(D+'app/index.html'));return;}
 if(u==='/korobki_static/korobki-panel.js'){res.setHeader('content-type','text/javascript');res.end(fs.readFileSync(D+'frontend/korobki-panel.js','utf8').replace('__KOROBKI_VERSION__','0.11.0'));return;}
 res.statusCode=404;res.end();});
(async()=>{ await new Promise(r=>server.listen(0,r)); const base='http://localhost:'+server.address().port+'/korobki_app/index.html';
 const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:440,height:956},hasTouch:true,isMobile:true});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>{errs.push('dialog '+d.message());d.dismiss();});
 const until=async(f,ms=20000)=>{const t0=Date.now(); while(Date.now()-t0<ms){ try{ if(await f()) return true; }catch(e){} await p.waitForTimeout(200);} return false; };
 await p.addInitScript(()=>{try{localStorage.setItem('korobki-token','t')}catch(e){}});
 const sh=(s)=>p.evaluate(`(()=>{const r=document.querySelector('korobki-panel').shadowRoot;${s}})()`);
 const html=()=>sh("return r.innerHTML");
 await p.goto(base); await until(()=>p.evaluate(()=>!!document.querySelector('korobki-panel')&&/Гараж/.test(document.querySelector('korobki-panel').shadowRoot.innerHTML)));
 await sh("r.querySelector('[data-open=\"p1\"]').click()"); await p.waitForTimeout(400);
 await sh("r.querySelector('[data-open=\"b1\"]').click()"); await until(()=>p.evaluate(()=>/Шуруп/.test(document.querySelector('korobki-panel').shadowRoot.innerHTML)));
 const h=await html();
 const fakeImg=await sh("return !!r.querySelector('img[src=x]')");
 const qtys=await sh("return [...r.querySelectorAll('.qty')].map(x=>x.textContent)");
 console.log('qty sanitized:', !fakeImg && !/onerror/.test(h) && qtys.slice().sort().join(',')==='1,7', '| qtys', JSON.stringify(qtys));
 console.log('unknown type ignored:', !/Взлом/.test(h));
 console.log('x executed:', await p.evaluate(()=>window.__x), '| errors', JSON.stringify(errs));
 await b.close(); server.close(); process.exit(0); })();
