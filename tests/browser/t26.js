const { chromium } = require('playwright'); const http=require('http'); const fs=require('fs');
const path=require('path'); const D=path.join(__dirname,'..','..','custom_components','korobki')+'/';
const srv={rev:0,recs:{}}; let down=false;
const web=http.createServer((req,res)=>{ const u=req.url.split('?')[0];
 if(u.startsWith('/api/')){ if(down){res.statusCode=503;res.end();return;} let c=[];req.on('data',d=>c.push(d));req.on('end',()=>{ const b=JSON.parse(Buffer.concat(c).toString()||'{}'); let ch=false; for(const r of (b.records||[])){const x=srv.recs[r.id]; if(!x||r.u>x.u){if(!ch){srv.rev++;ch=true;} srv.recs[r.id]={...r,r:srv.rev};}} res.setHeader('content-type','application/json'); res.end(JSON.stringify({rev:srv.rev,version:'0.10.0',records:Object.values(srv.recs).filter(r=>r.r>(b.since||0)||(b.records||[]).some(x=>x.id===r.id))}));}); return;}
 if(u==='/korobki_app/index.html'){res.setHeader('content-type','text/html');res.end(fs.readFileSync(D+'app/index.html'));return;}
 if(u==='/korobki_static/korobki-panel.js'){res.setHeader('content-type','text/javascript');res.end(fs.readFileSync(D+'frontend/korobki-panel.js','utf8').replace('__KOROBKI_VERSION__','0.10.0'));return;}
 res.statusCode=404;res.end();});
(async()=>{ await new Promise(r=>web.listen(0,r)); const base='http://localhost:'+web.address().port+'/korobki_app/index.html'; const b=await chromium.launch();
 const ctx=await b.newContext({viewport:{width:440,height:956},deviceScaleFactor:1,hasTouch:true,isMobile:true});
 const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.addInitScript(()=>{try{localStorage.setItem('korobki-token','t')}catch(e){}});
 const cdp=await ctx.newCDPSession(p);
 const sh=(s)=>p.evaluate(`(()=>{const r=document.querySelector('korobki-panel').shadowRoot;${s}})()`);
 // касание: начало, движение до точки, остановка (без отпускания) — чтобы увидеть состояние посередине
 const touchTo=async(x0,y0,x1,y1,steps=8)=>{ await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:x0,y:y0}]}); for(let i=1;i<=steps;i++){ await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x0+(x1-x0)*i/steps,y:y0+(y1-y0)*i/steps}]}); await p.waitForTimeout(12);} };
 const release=async()=>{ await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]}); await p.waitForTimeout(450); };
 const mid=()=>sh("const pe=r.getElementById('peer'),pg=r.getElementById('page');return JSON.stringify({hidden:pe.hidden,txt:pe.textContent.length>0,pf:pg.style.filter,ef:pe.style.filter,pt:pg.style.transform,et:pe.style.transform})");
 const crumb=()=>sh("return [...r.querySelectorAll('#crumbs .cur')].map(x=>x.textContent).join('/')");
 await p.goto(base); await p.waitForTimeout(1200); await p.click('[data-seed]'); await p.waitForTimeout(2500);
 await p.click('.g >> nth=0'); await p.waitForTimeout(400);
 const first = await crumb();
 // 1. следующее место: палец влево, на середине пути соседняя страница видна и размыта
 await touchTo(400,500,140,505);
 const m1 = JSON.parse(await mid());
 await release();
 const after1 = await crumb();
 const h1 = JSON.parse(await mid());
 const blurred=m1.pf.includes('blur(')&&m1.ef.includes('blur('); console.log('next mid-drag: peer shown '+(!m1.hidden&&m1.txt)+' | both blurred '+blurred+' | same offset '+(m1.pt===m1.et)+' | changed '+(first!==after1)+' | peer hidden after '+h1.hidden);
 // 2. возврат: короткий свайп вправо не меняет место
 const before2 = await crumb();
 await touchTo(60,500,120,505); await release();
 console.log('short back keeps: '+((await crumb())===before2));
 // 3. жест «назад» с фильтров: страница назад едет слева, на середине обе размыты; после отпускания фильтров уже нет
 await sh("r.getElementById('filtBtn').click()"); await p.waitForTimeout(400);
 const onFilt = (await crumb()).includes('Фильтры');
 await touchTo(40,500,260,505);
 const m3 = JSON.parse(await mid());
 await release();
 const offFilt = !(await crumb()).includes('Фильтры');
 console.log('back mid-drag: peer shown '+(!m3.hidden&&m3.txt)+' | both blurred '+(m3.pf.includes('blur(')&&m3.ef.includes('blur('))+' | filters were on '+onFilt+' | back done '+offFilt);
 console.log('errors', JSON.stringify(errs));
 await b.close(); web.close(); process.exit(0); })();
