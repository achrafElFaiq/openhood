const L=require('./lib'),fs=require('fs');const E=process.env,C=L.check;
(async()=>{
await L.sleep(4000);await fetch(L.url(E.SHOP)+'/page').then(r=>r.text()); // one run 4 s later, so that the chart has a range to zoom into
const {browser,page}=await L.open(E.SHOP_DASH);
C('same answers with and without openhood','identical',fs.readFileSync(E.OH_RUN+'/with.txt','utf8')===fs.readFileSync(E.OH_RUN+'/without.txt','utf8')?'identical':'different',fs.readFileSync(E.OH_RUN+'/with.txt','utf8')===fs.readFileSync(E.OH_RUN+'/without.txt','utf8'));
const kpi=()=>page.evaluate(()=>Object.fromEntries([...document.querySelectorAll('.okpi')].map(k=>[k.querySelector('.ol').firstChild.textContent,k.querySelector('b').innerText])));
let k=await kpi();
C('tile Runs = requests sent','19',k.Runs,k.Runs==='19');
C('tile Failed = answers of 400 or more','3',k.Failed,k.Failed==='3');
C('tile Routes run','14 of 19',k['Routes run'],k['Routes run'].replace(/\s+/g,' ')==='14 of 19');
C('tile External = addresses reached','1',k.External,k.External==='1');
const rows=await page.evaluate(()=>[...document.querySelectorAll('.ort:not(.oh)')].map(r=>[r.querySelector('.tag').textContent+' '+r.querySelector('b').textContent,r.children[1].innerText,r.children[2].innerText]));
const exp={'GET /orders/{order_id}':[3,1],'POST /orders':[2,0],'GET /variant':[2,0],'GET /crash':[1,1],'GET /missing':[1,1],'GET /handled':[1,0],'DELETE /orders/{order_id}':[1,0],'PATCH /orders/{order_id}':[0,''],'GET /fact/{n}':[1,0],'WEBSOCKET /ws':[0,'']};
for(const [r,[n,f]] of Object.entries(exp)){const x=rows.find(y=>y[0]===r)||[];C(`row ${r}: runs, failed`,`${n},${f}`,`${x[1]},${x[2]}`,`${x[1]},${x[2]}`===`${n},${f}`)}
C('every route is listed','19',rows.length,rows.length===19);
const ext=await page.evaluate(()=>document.querySelector('.oc .obl').innerText.replace(/\s+/g,' '));C('External list: address, runs, calls (service log: 2 calls in 1 run)',`localhost:${+E.SHOP+9} in 1 run 2`,ext,ext===`localhost:${+E.SHOP+9} in 1 run 2`);
C('run times: one dot for each run','19',await page.locator('.oscatter circle').count(),await page.locator('.oscatter circle').count()===19);
C('run times: failed dots are red','3',await page.locator('.oscatter circle.f').count(),await page.locator('.oscatter circle.f').count()===3);
await L.shot(page,'t1-overview');
// chart
const box=await page.locator('.oscatter svg').first().boundingBox();const xs=()=>page.evaluate(()=>[...document.querySelectorAll('.oscatter circle')].map(c=>+c.getAttribute('cx')));const ax=()=>page.evaluate(()=>[...document.querySelectorAll('.oscatter svg text[y="252"]')].map(t=>t.textContent).concat(document.querySelectorAll('.oscatter circle').length).join(' '));
const a0=await ax();
await page.locator('.od .xctl button').nth(1).click();await L.sleep(400);const a1=await ax();C('chart +: a shorter range','axis changes',`${a0} -> ${a1}`,a1!==a0);
await page.mouse.move(box.x+box.width/2,box.y+100);await page.mouse.down();await page.mouse.move(box.x+box.width/2+250,box.y+100,{steps:5});await page.mouse.up();await L.sleep(300);const a2=await ax();C('chart drag moves the range','axis changes',`${a1} -> ${a2}`,a1!==a2);
await L.sleep(3000);const a2b=await ax();C('chart stays where it was put while the page refreshes','same axis',`${a2} -> ${a2b}`,a2===a2b);
await page.locator('.od .xctl button').nth(2).click();await L.sleep(400);const a3=await ax();C('chart fit: back to the whole range',a0,a3,a0===a3);
await L.step('hover a dot',async()=>{const b=await page.locator('.oscatter circle').nth(3).boundingBox();await page.mouse.move(b.x+b.width/2,b.y+b.height/2);await L.sleep(300);const t=await page.evaluate(()=>{const t=document.querySelector('.otip'),s=getComputedStyle(t);return s.opacity!=='0'&&s.display!=='none'?t.innerText:''});C('hover a dot: time, duration, status','a text with ms and 200',t,/ms.*200/s.test(t));await L.shot(page,'t1-tip')});
// a page just opened, nothing clicked: does a new call appear? (3 opens)
const live=[];for(let i=0;i<3;i++){const o=await L.open(E.SHOP_DASH);const n=()=>o.page.locator('.okpi b').first().innerText();const a=await n();await fetch(L.url(E.SHOP)+'/page').then(r=>r.text());await L.until(async()=>await n()!==a,10000);live.push(await n()-a);await o.browser.close()}
C('a page just opened on Overview shows a new call within 10 s (3 opens)','1,1,1',live.join(),live.join()==='1,1,1');
// clicks
const cur=()=>page.evaluate(()=>document.querySelector('nav.tabs button.on').innerText.trim());
const R=n=>page.locator('.ort').filter({has:page.locator('.tag',{hasText:'GET'})}).filter({has:page.locator('b',{hasText:new RegExp('^'+n+'$')})});
await L.step('row > Runs',async()=>{await R('/variant').locator('button',{hasText:'Runs'}).click();await L.sleep(900);const r=await page.evaluate(()=>[...document.querySelectorAll('.runrow:not(.head)')].map(x=>x.children[1].innerText.replace(/\s+/g,' ')));C('row > Runs shows this route only','2 x GET /variant',r,await cur()==='Runs'&&r.length===2&&r.every(x=>x.trim()==='GET /variant'));await L.shot(page,'t1-to-runs')});
await L.tab(page,'Overview');
await L.step('row > Map',async()=>{await R('/variant').locator('button',{hasText:'Map'}).click();await L.sleep(1200);const c=await page.locator('.xw .card').allInnerTexts();C('row > Map opens the map of this route','route, variant, cheap_path, costly_path, costly_step',c.map(x=>x.split('\n')[0]),await cur()==='Map'&&c.length===5)});
await L.tab(page,'Overview');
await L.step('row > API',async()=>{await R('/variant').locator('button',{hasText:'API'}).click();await L.sleep(1200);const c=await page.evaluate(()=>{const e=document.querySelector('.rcard.ropen');if(!e)return null;const r=e.getBoundingClientRect();return [e.querySelector('.rp b').textContent,r.top<innerHeight&&r.bottom>0]});C('row > API opens this route, in sight','/variant,true',c,await cur()==='API'&&String(c)==='/variant,true')});
await L.tab(page,'Overview');
for(const [sel,name,want] of [['.ob1 .obl','Errors line','/missing'],['.oc .obl','External line','/orders'],['.oe .onf','New line','/upload']])await L.step(name,async()=>{const t=(await page.locator(sel).first().innerText()).replace(/\s+/g,' ');await page.locator(sel).first().click();await L.sleep(1200);const o=await page.evaluate(()=>[document.querySelector('nav.tabs button.on').innerText.trim(),(document.querySelector('.runrow:not(.head).on,.runrow:not(.head).open,.runrow:not(.head).sel')||document.querySelector('.runrow:not(.head)')||{innerText:''}).innerText.replace(/\s+/g,' ')]);C(`click ${name} (${t}) opens its run`,`Runs, ${want}`,o,o[0]==='Runs'&&o[1].includes(want));await L.shot(page,'t1-click-'+name.split(' ')[0]);await L.tab(page,'Overview')});
await L.step('dot',async()=>{const i=await page.evaluate(()=>[...document.querySelectorAll('.oscatter circle')].length-5+1);const b=await page.locator('.oscatter circle').nth(i).boundingBox();await page.mouse.click(b.x+b.width/2,b.y+b.height/2);await L.sleep(1200);const s=await page.evaluate(()=>{const i=[...document.querySelectorAll('#runs button')].find(b=>/^Input/.test(b.innerText));return [document.querySelector('nav.tabs button.on').innerText.trim(),!!i,i?i.closest('.rtable>*').previousElementSibling?.innerText.replace(/\s+/g,' '):'']});C('click a dot that stands alone opens its run','Runs, /page',s,s[0]==='Runs'&&s[1]&&/page/.test(s[2]));await L.shot(page,'t1-dot');await L.tab(page,'Overview')});
for(const [w,chip] of [['errors','Errors'],['external','External'],['new','New']])await L.step('All '+w,async()=>{await page.locator(`.omore[data-oonly=${w}]`).click();await L.sleep(900);const c=await page.locator('#runs .ihead .ichip.on').innerText();const n=await page.locator('.runrow:not(.head)').count();const want={errors:4,external:1}[w];C(`All in ${w} opens Runs with its filter`,chip+(want?' '+want+' rows':''),c+' '+n,c.startsWith(chip)&&(!want||n===want));await L.tab(page,'Overview')});
// live
await fetch(L.url(E.SHOP)+'/crash').then(r=>r.text());const ok=await L.until(async()=>{const k=await kpi();return k.Runs==='23'&&k.Failed==='4'},8000);C('a call from outside shows on the open Overview by itself','23 runs, 4 failed',await kpi(),!!ok);
// scroll kept while refreshing
const seen=[];for(let i=0;i<3;i++){const n=24+i;await page.evaluate(()=>{document.querySelector('.oa .ob').scrollTop=200});await fetch(L.url(E.SHOP)+'/page').then(r=>r.text());await L.until(async()=>(await kpi()).Runs===String(n),8000);await L.sleep(300);seen.push(await page.evaluate(()=>document.querySelector('.oa .ob').scrollTop))}
C('the Routes list keeps its scroll when a run arrives (3 times)','200,200,200',seen.join(),seen.join()==='200,200,200');
L.noErr(page,'Overview');await browser.close();L.save('t1_overview');
})().catch(e=>{console.error(e);process.exit(1)});
