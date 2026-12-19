const L=require('./lib');const E=process.env,C=L.check; // each defect again on the smallest app, 3 fresh browsers
(async()=>{
for(const r of ['/b','/a','/chain','/twice'])await fetch(L.url(E.SHOP)+r).then(r=>r.text());await L.sleep(1500);
const R={};const put=(k,v)=>(R[k]=R[k]||[]).push(v);
for(let i=0;i<3;i++){
 const {browser,page}=await L.open(E.SHOP_DASH);page.setDefaultTimeout(5000);
 const card=h=>page.locator('section.rcard').filter({has:page.locator('.src',{hasText:h+'()'})});const n=()=>page.locator('.okpi b').first().innerText();
 const a=await n();await fetch(L.url(E.SHOP)+'/a').then(r=>r.text());await L.sleep(5000);put('fresh',await n()-a);
 await L.tab(page,'Map');put('first',(await page.locator('#mapv .mside .rr').first().innerText()).replace(/\s+/g,' ')+' listed first, opened: '+await page.locator('#mapv .xw .card.file .nm').textContent());
 const pick=async r=>{await page.locator('#mapv .mside .rr').filter({has:page.locator('b',{hasText:new RegExp('^'+r+'$')})}).click();await L.sleep(800)};
 await pick('/b');put('loop',await page.evaluate(()=>{const s=document.querySelector('#mapv .xw svg');const t=Math.min(...[...s.querySelectorAll('path')].map(p=>p.getBBox().y));return getComputedStyle(s).overflow==='hidden'&&t<0?'cut '+Math.round(-t)+' px':'whole'}));
 await pick('/chain');await page.locator('#mapv .xctl button').nth(2).click();await L.sleep(500);put('fit',(await L.outside(page,'#mapv .xg','#mapv .xw .card')).join(' of ')+' outside');
 await L.tab(page,'Runs');await page.locator('.runrow:not(.head)').filter({hasText:'/twice'}).first().click();await L.sleep(400);await page.locator('#runs .rmenu .ichip',{hasText:'External calls'}).click();await L.sleep(400);put('ext',(await page.locator('#runs .rd2 .iocard, #runs .rd2').last().innerText()).split('×').length-1+' rows');
 await L.tab(page,'API');await card('text').locator('.rr').click();await L.sleep(300);put('secret',await card('text').locator('input[data-f="query:pin"]').getAttribute('type'));let sent=0;page.on('request',r=>{if(/api\/run$/.test(r.url()))sent++});await card('text').locator('button.play').click();await L.sleep(1200);put('required',`message ${/is required/.test(await card('text').innerText())?'yes':'no'}, sent ${sent}`);
 await card('wait').locator('.rr').click();await L.sleep(300);await card('wait').locator('button.play').click();await L.sleep(1000);await card('wait').locator('button.play,button.stop').first().click();await L.sleep(1500);put('stop',(await page.evaluate(()=>[...document.querySelectorAll('#world .card')].map(c=>c.dataset.t))).join(' / ').replace(/[\d.]+ m?s/g,'T'));
 await card('b').locator('.rr').click();await L.sleep(300);await card('b').locator('button.play').click();await L.sleep(2000);await page.locator('#world .card',{hasText:/^b\(\)/}).click();await L.sleep(600);await page.locator('#s-body .cl2').first().click();await L.sleep(600);put('back',await page.locator('#s-back').isVisible()?'shown':'not shown');
 await page.setViewportSize({width:1024,height:768});await L.tab(page,'Runs');put('w1024',Math.round((await page.locator('.runrow button').first().boundingBox()).x)+' px, window 1024');await page.setViewportSize({width:820,height:1180});await L.sleep(400);put('w820',await page.evaluate(()=>{const r=document.querySelector('.runrow:not(.head)');return [...r.children].some(c=>c.getBoundingClientRect().bottom>r.getBoundingClientRect().bottom+2)?'printed over the next row':'inside its row'}));
 await browser.close()}
const all=(k,t,e,ok)=>C('3 times, smallest app: '+t,e,R[k].join(' | '),R[k].every(ok));
all('fresh','a page just opened shows a new call within 5 s','1',x=>x===1);
all('first','Map opens on the first route that has runs','/b',x=>/opened: GET \/b$/.test(x));
all('loop','loop of a recursive function','whole',x=>x==='whole');
all('fit','⛶ fits a chain of 47 functions','0 outside',x=>/^0 of/.test(x));
all('ext','External calls tab: 2 calls of one function to one address','1 rows',x=>x==='1 rows');
all('secret','SecretStr field','password',x=>x==='password');
all('required','required text left empty','message yes, sent 0',x=>x==='message yes, sent 0');
all('stop','a stopped run','not finished',x=>/not finished/.test(x));
all('back','‹ after a click on a violet call','shown',x=>x==='shown');
all('w1024','Runs, 1024 px wide: Compare button','under 1024',x=>parseInt(x)<960);
all('w820','Runs, 820 px wide: a row','inside its row',x=>x==='inside its row');
L.save('t9_small');
})().catch(e=>{console.error(e);process.exit(1)});
