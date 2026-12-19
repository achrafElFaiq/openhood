const path=require('path'),fs=require('fs'),os=require('os');
const {chromium}=require('playwright');
const EXE=process.env.CHROME||os.homedir()+'/Library/Caches/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-mac-arm64/chrome-headless-shell';
const E=process.env, url=p=>`http://127.0.0.1:${p}`;
exports.url=url; exports.SHOTS=path.join(__dirname,'shots');
exports.sleep=ms=>new Promise(r=>setTimeout(r,ms));
exports.open=async(dash,{w=1440,h=900,scheme='light',hash='',...o}={})=>{
  const browser=await chromium.launch({executablePath:EXE,headless:true});
  const ctx=await browser.newContext({viewport:{width:w,height:h},colorScheme:scheme,...o});
  const page=await ctx.newPage(); page.errs=[]; page.ext=[];
  page.on('console',m=>{if(['error','warning'].includes(m.type()))page.errs.push(m.type()+': '+m.text()+' @'+(m.location().url||''))});
  page.on('pageerror',e=>page.errs.push('pageerror: '+e.message));
  page.on('request',r=>{if(!/^(http:\/\/127\.0\.0\.1|data:|blob:)/.test(r.url()))page.ext.push(r.url())});
  page.on('requestfailed',r=>page.errs.push('failed: '+r.url()+' '+(r.failure()||{}).errorText));
  for(let i=0;;i++){try{await page.goto(url(dash)+'/'+hash,{waitUntil:'load'});break}catch(e){if(i>20)throw e;await exports.sleep(1000);page.errs.length=0}} await exports.sleep(1200);
  return {browser,ctx,page};
};
const res=[];
exports.check=(check,expected,actual,ok)=>{const status=ok===null?'unspecified':ok?'pass':'fail';res.push({check,expected:String(expected),actual:typeof actual==='string'?actual:JSON.stringify(actual),status});console.log(status.toUpperCase().padEnd(12)+check+(ok?'':'  expected '+expected+' / got '+JSON.stringify(actual)))};
exports.save=n=>{fs.mkdirSync(path.join(__dirname,'out'),{recursive:true});fs.writeFileSync(path.join(__dirname,'out',n+'.json'),JSON.stringify(res,null,1))};
exports.tab=async(page,t)=>{await page.locator('nav.tabs button',{hasText:t}).click();await exports.sleep(900)};
exports.shot=(page,n)=>page.screenshot({path:path.join(exports.SHOTS,n+'.png')});
exports.noErr=(page,n,allow=[])=>{const e=page.errs.filter(x=>!allow.some(a=>a.test(x)));exports.check(n+': no error or warning in the browser console','[]',e.slice(0,5),e.length===0);exports.check(n+': the page asks nothing from another machine','[]',page.ext.slice(0,5),page.ext.length===0)};
exports.until=async(f,ms=6000)=>{const t=Date.now();let v;while(Date.now()-t<ms){v=await f();if(v)return v;await exports.sleep(100)}return v};
exports.step=async(n,f)=>{try{await f()}catch(e){exports.check(n+': step could be done','done',String(e.message).split('\n').slice(0,3).join(' '),false)}};
exports.scale=loc=>loc.evaluate(e=>new DOMMatrix(getComputedStyle(e).transform).a);
exports.pos=loc=>loc.evaluate(e=>{const m=new DOMMatrix(getComputedStyle(e).transform);return [m.e,m.f].map(Math.round)});
// are all cards inside the visible graph area?
exports.outside=(page,area,card)=>page.evaluate(([a,c])=>{const A=document.querySelector(a).getBoundingClientRect();let n=0;const l=[...document.querySelectorAll(c)];for(const x of l){const r=x.getBoundingClientRect();if(r.left<A.left-1||r.right>A.right+1||r.top<A.top-1||r.bottom>A.bottom+1)n++}return [n,l.length]},[area,card]);
