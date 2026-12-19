const L=require('./lib');const E=process.env,C=L.check;
(async()=>{
const {browser,page}=await L.open(E.SHOP_DASH);const o=await page.innerText('#overview');C('Overview without any run','0 runs, 0 of 19 routes, no NaN',o.replace(/\s+/g,' ').slice(0,160),/Runs\s*0/.test(o)&&/0\s*of 19/.test(o)&&!/NaN|undefined|Infinity|null/.test(o));await L.shot(page,'t7-over');
await L.tab(page,'Map');let t=await page.innerText('#mapv');C('Map without any run','No runs.',/No runs\./.test(t)?'No runs.':t.slice(-80),/No runs\./.test(t));
await L.tab(page,'Runs');t=await page.innerText('#runs');C('Runs without any run','No runs.',t.replace(/\s+/g,' '),/No runs\./.test(t));await L.shot(page,'t7-runs');
// live: first run ever
await fetch(L.url(E.SHOP)+'/fact/3').then(r=>r.text());const ok=await L.until(async()=>await page.locator('.runrow:not(.head)').count()===1,6000);C('the first run appears by itself','1 row',await page.locator('.runrow:not(.head)').count(),!!ok);
// theme
const bg=()=>page.evaluate(()=>getComputedStyle(document.body).backgroundColor);const b0=await bg();await page.locator('#theme-toggle').click();await L.sleep(500);const b1=await bg();C('theme button changes the theme','another background',`${b0} -> ${b1}`,b0!==b1);await page.reload();await L.sleep(1200);const b2=await bg();C('the theme is kept after a reload',b1,b2,b1===b2);
await L.tab(page,'Runs');await page.reload();await L.sleep(1200);C('page shown after a reload on Runs','(not in the documentation)',await page.locator('nav.tabs button.on').innerText(),null);
L.noErr(page,'Empty');
// keyboard
const foc=await page.evaluate(()=>{const b=[...document.querySelectorAll('nav.tabs button')].every(x=>x.tabIndex>=0);const r=document.querySelector('.ort:not(.oh)');return b});C('tabs reachable with the keyboard','yes',foc,foc);
// one failing answer from the dashboard's own server
await L.tab(page,'Map');await page.route('**/api/overview*',r=>r.abort());await L.tab(page,'Overview');await L.sleep(1500);C('Overview when its data cannot be loaded','(not in the documentation) should not claim 0 runs',(await page.innerText('#overview')).replace(/\s+/g,' ').slice(0,90),null);await L.shot(page,'t7-noload');await page.unroute('**/api/overview*');await L.sleep(4000);const back=(await page.innerText('#overview')).replace(/\s+/g,' ');C('and it recovers by itself','Runs 1',back.slice(0,60),/Runs 1/.test(back));
await browser.close();L.save('t7_empty');
})().catch(e=>{console.error(e);process.exit(1)});
