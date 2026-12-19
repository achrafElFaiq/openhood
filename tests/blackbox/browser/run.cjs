const fs = require('node:fs'), path = require('node:path')
const {spawn} = require('node:child_process')
const {chromium} = require('playwright')
const python = '/Users/achrafelfaiq/Desktop/Projects/langgraph-security-scanner/langgraph-ai-compliance-assistant/.venv/bin/python'
const base = 'http://127.0.0.1:19210', dashboard = 'http://127.0.0.1:19211'
const wait = ms => new Promise(r => setTimeout(r,ms))
const data = path.join(__dirname, '.isolated-'+process.pid)
const results = {}
const plan = {
  groups:'Fruit Fresh picks before No tag; all four routes',
  search:'summary finds only pick', empty:'Nothing matches.', schemas:'Basket opens to required fruit string',
  docs:'Select a fruit, Responses, 200, 422', form:'slot required path, double query dropdown, Repeat selection',
  example:'editable pear example', schema:'body Schema shows fruit string',
  required:'slot is required', invalid:'The body is not valid JSON:', 
  graph:'one decorate() card, 2 ×, no alternate()', panel:'Run at, Function calls, External calls, Returned, picker 1/2',
  picker:'second call returns plum!!', back:'slot 7 and plum retained', response:'200 duration plum!!',
  initialMap:'last API pick route with decorate and no alternate', liveMap:'decorate once, alternate appears after plain HTTP run within 4s',
  aggregate:'Input word text, Returned, Called by, Last runs', recent:'Last runs opens to call detail',
  toggle:'same card closes panel', unused:'No runs.', deprecated:'deprecated and No parameters',
  stop:'Play becomes Stop; click stops', stopped:'Stopped in Runs',
  liveRuns:'409 conflict appears first within 3s', errors:'409 conflict included, successful picks excluded',
  errorDetail:'HTTPException occupied Sent as answer', external:'no external runs', novelty:'New includes first observed decorate call',
  routes:'route dropdown limits to two picks', input:'7 and plum', returned:'plum!!', replay:'decorate 2 × without alternate',
  replayPanel:'Run at, Function calls and Returned', collapse:'second row click closes detail',
  overview:'Overview navigation and state (unspecified)'
}
async function run(){
  for(const origin of [base,dashboard]){
    if(await fetch(origin,{redirect:'manual',signal:AbortSignal.timeout(700)}).then(()=>true, e=>e.cause?.code!=='ECONNREFUSED')) throw Error()
  }
  fs.mkdirSync(data)
  const server = spawn(python,['-B','-m','uvicorn','sample:app','--host','127.0.0.1','--port','19210'],
    {cwd:path.join(__dirname,'fixture'),stdio:'ignore',env:{...process.env,OPENHOOD_DATA:path.join(data,'storage'),TMPDIR:data}})
  let browser
  try {
    for(let n=0;n<60;n++){
      if(server.exitCode!==null) throw Error()
      if(await fetch(dashboard,{method:'HEAD',redirect:'manual'}).then(()=>true,()=>false)) break
      await wait(200)
    }
    process.env.TMPDIR=data
    browser=await chromium.launch({executablePath:process.env.SHELL_BIN,headless:true})
    const page=await browser.newPage({viewport:{width:1600,height:1000},serviceWorkers:'block'})
    await page.route('**/*',r=>[base,dashboard].includes(new URL(r.request().url()).origin)?r.continue():r.abort())
    page.setDefaultTimeout(1800)
    page.on('requestfailed',r=>console.log('blocked',new URL(r.url()).origin,r.resourceType()))
    await page.goto(dashboard,{timeout:10000})
    await wait(900)
    await workflows(page)
  } finally {
    await browser?.close().catch(()=>{})
    server.kill()
    for(let i=0;i<25 && server.exitCode===null && !server.signalCode;i++) await wait(100)
    if(server.exitCode===null && !server.signalCode) server.kill('SIGKILL')
    fs.rmSync(data,{force:true,recursive:true})
  }
}
run().catch(e=>console.log('setup/workflow interrupted',e.name)).finally(()=>{
  for(const [id,expected] of Object.entries(plan))
    results[id]??={expected,actual:'prerequisite unavailable',status:'inconclusive'}
  fs.writeFileSync(path.join(__dirname,'results.json'),JSON.stringify(results))
  for(const status of ['pass','fail','inconclusive']) console.log(status,Object.keys(results).filter(k=>results[k].status===status).join(' '))
  process.exitCode=Object.values(results).some(x=>x.status==='fail'||x.actual==='prerequisite unavailable')?1:0
})
async function workflows(p){
  const ax=async(loc=p.locator('body'))=>(await loc.ariaSnapshot()).replace(/\s+/g,' ')
  const at=x=>p.getByText(x,{exact:true}).filter({visible:true}).first()
  const click=async x=>{await at(x).click();await wait(350)}
  await at(/^API$/i).waitFor({timeout:30000}).catch(()=>{})
  const text=async()=> (await p.locator('body').innerText()).replace(/\s+/g,' ')
  const record=(id,ok,actual)=>{
    results[id]={expected:plan[id],actual,status:ok==null?'inconclusive':ok?'pass':'fail'}
    if(!ok) console.log(id,actual)
  }
  const check=async(id,re,exclude=/$^/)=>{
    const t=await text(), m=t.match(re)
    record(id,!!m&&!exclude.test(t),m&&!exclude.test(t)?m[0].slice(0,160):t.slice(0,420))
  }
  const section=async(name,f)=>{try{await f()}catch(e){console.log(name,e.name,(await ax()).slice(-700))}}
  const btn=name=>p.getByRole('button',{name,exact:true}).first()
  const press=async name=>{await btn(name).click();await wait(400)}
  const pick='/pick/{slot}', filter=p.getByPlaceholder('Filter routes')
  const box=p.getByRole('textbox'), slot=box.nth(1), body=box.nth(2)
  await press('API')
  await section('list',async()=>{
    await check('groups',/fruit.*fresh picks.*pick.*no tag/i)
    const t=await text()
    if(!['/slow','/unused','/conflict',pick].every(x=>t.includes(x)))record('groups',false,t)
    await filter.fill('produce');await wait(250)
    await check('search',/\/pick.*produce/i,/\/slow|\/unused|\/conflict/)
    await filter.fill('nonsensezzz');await wait(250)
    await check('empty',/Nothing matches\./i)
    await filter.clear();await wait(250)
    await click(/^Basket\b/i)
    await check('schemas',/Basket.*fruit.*required.*string/i)
  })
  await filter.clear()
  await click(pick)
  await section('docs',async()=>{
    await check('docs',/select a fruit.*responses.*200.*422/i)
    await check('form',/slot\s*required\s*path.*double\s*query.*Repeat selection/i)
    if(!await p.getByRole('combobox').isVisible())record('form',false,'no dropdown')
    const v=await body.inputValue()
    record('example',await body.isEditable()&&/pear/.test(v),v)
    await press('Schema')
    await check('schema',/request body.*schema.*fruit.*string.*select a/i)
    await press('Example Value')
  })
  await section('play',async()=>{
    await press('Run')
    await check('required',/slot is required/i)
    await slot.fill('7');await body.fill('{')
    await press('Run')
    await check('invalid',/The body is not valid JSON:/i)
    await body.fill('{"fruit":"plum"}')
    await press('Run');await wait(1300)
    await check('response',/Response 200 [\d.]+ ms.*plum!!/i)
    const g=await ax(p.getByRole('main'))
    record('graph',/decorate\(\).*2\s*×/.test(g)&&!/(alternate\(\)|decorate\(\).*decorate\(\))/.test(g),g)
    await click('decorate()')
    const panel=await ax(p.getByRole('complementary').last())
    record('panel',/Run at.*button "1".*button "2".*Function calls.*External calls.*Returned/i.test(panel),panel.slice(0,360))
    await press('2')
    await check('picker',/Returned.*plum!!/i)
    await press('Close')
    await press('Route details')
    const kept=[await slot.inputValue(),await body.inputValue()]
    record('back',kept[0]==='7'&&kept[1].includes('plum'),kept)
  })
  await press('Map')
  const main=p.getByRole('main')
  const initial=await ax(main)
  record('initialMap',/POST \/pick.*decorate\(\)/.test(initial)&&!initial.includes('alternate()'),initial.slice(-220))
  await fetch(base+'/pick/8?double=true',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"fruit":"apple"}'})
  await wait(3500)
  const live=await ax(main)
  record('liveMap',live.split('decorate()').length===2&&live.includes('alternate()'),live.slice(-220))
  await section('map',async()=>{
    await click('decorate()')
    const panel=p.getByRole('complementary').last()
    const summary=(await panel.innerText()).replace(/\s+/g,' ')
    record('aggregate',/Input.*word.*text.*Returned.*Called by.*Last runs/i.test(summary),summary)
    await click('decorate()')
    const closed=!await btn('Close').isVisible()
    record('toggle',closed,closed?'panel closed':'Close still visible')
    if(closed)await click('decorate()')
    if(await at(/^Last runs/i).isVisible())await click(/^Last runs/i)
    await panel.getByText(/^\d\d:\d\d:\d\d/).first().click()
    await wait(450)
    const detail=await text()
    record('recent',/apple.*apple!/.test(detail),detail.slice(0,365))
    if(await btn(/^Execution graph/).isVisible())await click(pick)
  })
  await press('Map')
  await click('/unused')
  await wait(2200)
  const emptyMap=await ax(main)
  record('unused',/No runs\./i.test(emptyMap),emptyMap.slice(-240))
  await press('API')
  await section('stop',async()=>{
    if(await btn('Route details').isVisible())await press('Route details')
    await click('/conflict')
    await check('deprecated',/No parameters.*deprecated|deprecated.*No parameters/i)
    await click('/conflict')
    await click('/slow')
    await p.getByRole('button',{name:'Run',exact:true}).last().click()
    await wait(850)
    p.once('dialog',dialog=>dialog.accept())
    await btn('Stop').click()
    await wait(300)
    const confirmation=p.getByRole('dialog').getByRole('button',{name:/stop|confirm/i})
    if(await confirmation.isVisible())await confirmation.click()
    await btn('Stop').waitFor({state:'hidden',timeout:4000}).catch(()=>{})
    const stopped=!await btn('Stop').isVisible()
    record('stop',stopped,stopped?'Stop appeared and cleared':'Stop remains after 4s: '+(await ax()).slice(-440))
  })
  await press('Runs')
  await wait(2200)
  await check('stopped',/\/slow.*Stopped/i)
  await fetch(base+'/conflict');await wait(2400)
  await check('liveRuns',/Run time \d\d:\d\d:\d\d GET \/conflict .*?409/i)
  await section('errors',async()=>{
    await press('Errors')
    await check('errors',/\/conflict.*409/i,/\/pick/)
    await click('/conflict')
    await press(/^Errors \d/)
    await check('errorDetail',/HTTPException.*occupied.*Sent as answer/i)
    await click('/conflict')
  })
  const rows=()=>p.getByText(pick,{exact:true}).filter({visible:true})
  await section('filters',async()=>{
    await press('External')
    await check('external',/No runs\./i,/\/pick|\/conflict|\/slow/)
    await press('New')
    await rows().last().click()
    await press(/^New \d/)
    await check('novelty',/calls\s+decorate/i)
    await rows().last().click()
  })
  await press(/^All \d/)
  await section('routes',async()=>{
    await press('All routes')
    await click(/POST\s*\/pick.*2/i)
    const t=await text()
    record('routes',(t.match(/Basket 200 Basket/g)||[]).length===2&&!/\/conflict|\/slow/.test(t),t.slice(0,250))
  })
  await section('replay',async()=>{
    await rows().last().click()
    await press('Input')
    await check('input',/slot.*7.*plum|plum.*slot.*7/i)
    await press('Returned')
    await check('returned',/plum!!/)
    await press(/^Execution graph/)
    await wait(800)
    const g=await ax(main)
    record('replay',/decorate\(\).*2\s*×/.test(g)&&!g.includes('alternate()'),g.match(/.{0,45}decorate\(\).{0,55}/)?.[0]||g.slice(-320))
    await click('decorate()')
    await check('replayPanel',/Run at.*Function calls.*Returned/i)
    await press('Close')
    await rows().last().click()
    await wait(300)
    const open=await btn(/^Execution graph/).isVisible()
    record('collapse',!open,open?'tabs remain':'tabs gone')
  })
  await press('Overview')
  const home=(await text()).slice(0,125)
  await press('Runs')
  record('overview',null,home+' → '+(await text()).slice(0,110))
}
