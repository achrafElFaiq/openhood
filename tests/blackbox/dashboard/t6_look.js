const L=require('./lib');const E=process.env,C=L.check; // window sizes x themes x pages: nothing cut, nothing outside the window; screenshots to look at
const SIZES=[[2560,1300],[1440,900],[1180,820],[1024,768],[820,1180],[390,800]];
(async()=>{
const look=page=>page.evaluate(()=>{const W=innerWidth,bad=[];const vis=e=>{const s=getComputedStyle(e);if(s.visibility==='hidden'||s.opacity==='0')return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0};
 const clipped=e=>{for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p);if(/auto|scroll/.test(o.overflowX)&&p.scrollWidth>p.clientWidth)return true}return false};
 for(const b of document.querySelectorAll('button,input,select,h1,h2,h4')){if(!vis(b)||b.closest('.xw,#world'))continue;const r=b.getBoundingClientRect();if((r.right>W+1||r.left<-1)&&!clipped(b)&&!b.closest('aside:not(.open)#side'))bad.push((b.innerText||b.title||b.tagName).slice(0,20)+` ${r.left|0}..${r.right|0}`)}
 const rows=[...document.querySelectorAll('.runrow:not(.head)')].filter(vis);const over=rows.filter(r=>[...r.children].some(c=>vis(c)&&c.getBoundingClientRect().bottom>r.getBoundingClientRect().bottom+2)).length;window.scrollTo(99,0);const sx=scrollX;window.scrollTo(0,0);return {sw:sx,over,bad:[...new Set(bad)].slice(0,6)}});
await Promise.all(['light','dark'].map(async scheme=>{for(const [w,h] of SIZES){const tag=`${w}x${h} ${scheme}`,f=`t6-${w}-${scheme}`;
 const {browser,page}=await L.open(E.SHOP_DASH,{w,h,scheme});await page.evaluate(t=>{},scheme);
 const dark=await page.evaluate(()=>{const m=getComputedStyle(document.body).backgroundColor.match(/\d+/g).map(Number);return m[0]<100});if(dark!==(scheme==='dark')){await page.locator('#theme-toggle').click();await L.sleep(400)}
 const rep=async(p)=>{const r=await look(page);C(`${tag}, ${p}: nothing outside the window, no row printed over the next`,'none',`${r.bad.join(', ')||'-'} outside; page ${r.sw} px wider; ${r.over} rows over the next one`,r.sw<=2&&!r.bad.length&&!r.over);await L.shot(page,f+'-'+p)};
 await L.step(tag,async()=>{page.setDefaultTimeout(5000);await rep('overview');
 await L.tab(page,'API');await rep('api');
 await L.tab(page,'Map');await page.locator('#mapv .mside .rr',{hasText:'/handled'}).click();await L.sleep(700);await page.locator('#mapv .xw .card',{hasText:'risky'}).click();await L.sleep(700);await rep('map');
 await L.tab(page,'Runs');await rep('runs');
 await page.locator('.runrow:not(.head)').filter({hasText:'× 2'}).first().click();await L.sleep(400);await page.locator('#runs .rmenu .ichip',{hasText:'Execution graph'}).click();await L.sleep(500);await page.locator('#runs .xw .card',{hasText:'check_stock'}).click();await L.sleep(700);await rep('rungraph')});
 const e=page.errs;C(`${tag}: browser console clean`,'[]',e.slice(0,3),!e.length);await browser.close()}}));
{const {browser,page}=await L.open(E.SHOP_DASH);await L.tab(page,'API');const r=await look(page);C('API page, 1440x900: cannot be scrolled sideways','0 px',r.sw+' px',r.sw===0);await browser.close()}
L.save('t6_look');
})().catch(e=>{console.error(e);process.exit(1)});
