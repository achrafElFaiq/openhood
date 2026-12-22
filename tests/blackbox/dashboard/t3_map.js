const L=require('./lib');const E=process.env,C=L.check;
(async()=>{
const {browser,page}=await L.open(E.SHOP_DASH);
const pick=async p=>{await page.locator('#mapv .mside .rr').filter({has:page.locator('b',{hasText:new RegExp('^'+p.replace(/[{}/]/g,'\\$&')+'$')})}).filter({hasText:p==='/orders'?'POST':/GET|POST/}).first().click();await L.sleep(900)};
const cards=()=>page.evaluate(()=>[...document.querySelectorAll('#mapv .xw .card')].map(c=>c.querySelector('.nm').textContent+'|'+(c.dataset.t||'')+'|'+[...c.querySelectorAll('span:not(.nm)')].map(x=>x.textContent).join(',')));
const pan=()=>page.evaluate(()=>{const p=document.querySelector('#mapv .mpanel');return p?p.innerText.replace(/\s+/g,' '):''});
const fn=n=>page.locator('#mapv .xw .card').filter({has:page.locator('.nm',{hasText:new RegExp('^'+n+'\\(\\)$')})});
await L.tab(page,'Map');
const sel=await page.evaluate(()=>{const rs=[...document.querySelectorAll('#mapv .mside .rr')];const i=rs.findIndex(r=>getComputedStyle(r).backgroundColor!=='rgba(0, 0, 0, 0)');return [i,rs[i]?.innerText.replace(/\s+/g,' '),rs[0].innerText.replace(/\s+/g,' ')]});
C('first open: the first route (of the list) that has runs','GET /orders/{order_id}',sel[1],/GET \/orders\/\{order_id\} /.test(sel[1]+' '));
await pick('/variant');let c=await cards();C('2 runs of /variant added together','route, variant 2 runs, cheap_path, costly_path, costly_step 1 run',c,c.length===5&&c.some(x=>x.startsWith('variant()|2 runs'))&&['cheap_path','costly_path','costly_step'].every(n=>c.some(x=>x.startsWith(n+'()|1 run'))));
await pick('/handled');c=await cards();C('Error tag','risky() with ValueError',c,c.some(x=>/^risky.*ValueError/.test(x)));
await pick('/orders');c=await cards();C('External tag: the address','check_stock with localhost:'+(+E.SHOP+9),c,c.some(x=>x.startsWith('check_stock')&&x.includes('localhost:'+(+E.SHOP+9))));
await pick('/tree');const tx=await page.locator('#mapv .mmain').innerText();C('route never called','No runs.',tx,/No runs\./.test(tx));await L.shot(page,'t3-norun');
await pick('/fact/{n}');await L.shot(page,'t3-fact');
const loop=await page.evaluate(()=>{const s=document.querySelector('#mapv .xw svg');const r=s.getBoundingClientRect();const o=getComputedStyle(s).overflow;const b=[...s.querySelectorAll('path')].map(p=>p.getBoundingClientRect().top);return [o,r.top,Math.min(...b)]});C('the loop of a function that calls itself is fully drawn','its top is inside the drawing',loop,loop[0]==='visible'||loop[2]>=loop[1]-.5);
// live
await fetch(L.url(E.SHOP)+'/fact/3').then(r=>r.text());const ok=await L.until(async()=>(await cards()).some(x=>x.startsWith('factorial()|2 runs')),7000);C('a call from outside reaches the map by itself','2 runs',await cards(),!!ok);
// zoom kept on refresh
await page.locator('#mapv .xctl button').nth(1).click();await L.sleep(400);const g=page.locator('#mapv .xw');const s0=await L.scale(g),p0=await L.pos(g);await fetch(L.url(E.SHOP)+'/fact/3').then(r=>r.text());await L.sleep(5000);const s1=await L.scale(g),p1=await L.pos(g);C('zoom and place are kept when a run arrives',`${s0} ${p0}`,`${s1} ${p1}`,s0===s1&&String(p0)===String(p1));
// panel
await fn('fact').click();await L.sleep(700);let p=await pan();C('panel: Calls tile (5+3+3)','11',p.slice(0,120),/Calls 11 Raised 0/.test(p));
await fn('fact').click();await L.sleep(600);C('same card again closes the panel','closed',await pan()||'closed',!(await pan()));
await pick('/handled');await fn('risky').click();await L.sleep(700);p=await pan();C('panel: error with its fate','ValueError handled',(p.match(/Errors.*?Last/)||[p])[0],/Raised 1/.test(p)&&/ValueError/.test(p)&&/handled/i.test(p)&&!/not handled/i.test(p));await L.shot(page,'t3-panel');
await L.step('called by',async()=>{await page.locator('#mapv .mfd.go',{hasText:'safe()'}).click();await L.sleep(700);const q=await pan();C('click "Called by" opens that function','safe()',q.slice(0,30),q.startsWith('safe()'))});
await L.step('last call',async()=>{await page.locator('#mapv .mrun').first().click();await L.sleep(1500);const o=await page.evaluate(()=>[document.querySelector('nav.tabs button.on').innerText.trim(),document.querySelector('#runs .rmenu .on')?.innerText.replace(/\s+/g,' '),document.querySelector('#runs .xside')?.innerText.slice(0,20).replace(/\s+/g,' ')]);C('click a last call opens its run, its graph and this call','Runs, Execution graph, safe()',o,o[0]==='Runs'&&/^Execution graph/.test(o[1]||'')&&/^safe\(\)/.test(o[2]||''));await L.shot(page,'t3-lastcall')});
// last route used in API
await L.tab(page,'API');await page.locator('section.rcard',{hasText:'stream()'}).locator('.rr').click();await L.sleep(400);await page.locator('section.rcard',{hasText:'stream()'}).locator('button.play').click();await L.sleep(2000);await L.tab(page,'Map');const nm=await page.locator('#mapv .xw .card.file .nm').textContent();C('Map opens on the last route used in API','GET /stream',nm,nm==='GET /stream');
// camera
await pick('/variant');const a=await L.pos(g);await page.mouse.move(700,750);await page.mouse.down();await page.mouse.move(760,790,{steps:5});await page.mouse.up();await L.sleep(300);const b=await L.pos(g);C('drag moves the map','+60,+40',[b[0]-a[0],b[1]-a[1]],Math.abs(b[0]-a[0]-60)<3&&Math.abs(b[1]-a[1]-40)<3);
const z0=await L.scale(g);await page.mouse.move(800,500);await page.mouse.wheel(0,-200);await L.sleep(300);const z1=await L.scale(g);C('wheel zooms the map','bigger',`${z0} -> ${z1}`,z1>z0);
await page.mouse.wheel(0,200000);await L.sleep(300);await page.mouse.wheel(0,-200000);await L.sleep(300);const z2=await L.scale(g);C('huge wheel moves keep a usable zoom','between 0.01 and 10',z2,z2>.01&&z2<10);await page.locator('#mapv .xctl button').nth(2).click();await L.sleep(500);const o=await L.outside(page,'#mapv .xg','#mapv .xw .card');C('⛶ brings the whole map back','0 outside',o,o[0]===0);
L.noErr(page,'Map');await browser.close();L.save('t3_map');
})().catch(e=>{console.error(e);process.exit(1)});
