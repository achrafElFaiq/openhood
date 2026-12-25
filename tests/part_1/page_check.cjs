/* Look at the page of labelled projects in a headless browser and compare it with their labels.

     node page_check.cjs [project ...]        none: the list below

   Environment: NODE_PATH    the node modules that hold playwright
                CHROME       the browser to start; none: the one playwright installed
                PYTHON       the Python that has openhood; none: python3
   Exit code 0 when everything is right, 1 otherwise. */
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');

const PROJECTS = ['64_full_card', '67_docs_elsewhere', '69_prefixes_at_every_level', '71_loops_and_conditions',
  '72_websockets_hidden_deprecated', '73_mounted_apps', '79_forms_and_files', '80_json_bodies', '82_security',
  '83_type_without_schema', '86_clinic_platform', '87_chat_agents', '88_shop_two_backends', '90_course_site'];
const LIMIT = 120000; // milliseconds: reached only when something never happens, also on a slow machine

const flat = text => String(text || '').replace(/\s+/g, ' ').trim();
const sorted = list => [...list].sort();
const known = value => value && typeof value === 'object' ? null : value; // a label with several right answers

function serve(name) {
  const child = spawn(process.env.PYTHON || 'python3', [path.join(__dirname, 'run_projects.py'), '--serve', name]);
  let out = '', err = '';
  child.stderr.on('data', data => { err += data; });
  const ended = new Promise(resolve => child.on('close', resolve));
  const pages = new Promise((resolve, reject) => {
    child.stdout.on('data', data => { out += data; if (out.includes('\n')) resolve(JSON.parse(out)); });
    child.on('error', reject);
    ended.then(code => reject(new Error(`the server ended with ${code}: ${err.trim().split('\n').slice(-3).join(' | ')}`)));
  });
  pages.catch(() => {});
  return { pages, stop: () => { child.stdin.end(); return ended; } };
}

async function check(browser, url, app) {
  const found = [], noise = [];
  const same = (what, expected, got) => {
    if (JSON.stringify(expected) !== JSON.stringify(got)) found.push(`${what}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(got)}`);
  };
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  page.setDefaultTimeout(LIMIT);
  page.setDefaultTimeout(LIMIT);
  page.on('console', m => { if (m.type() === 'error') noise.push(m.text()); });
  page.on('pageerror', e => noise.push(String(e)));
  const read = await (await page.request.get(url + '/api/app')).json();
  const paths = (read.openapi || {}).paths || {};
  const operation = r => r.in_schema && r.method !== 'WEBSOCKET' && r.parameters_known
    ? (paths[r.path.replace(/\{(\w+):\w+\}/g, '{$1}')] || {})[r.method.toLowerCase()] : undefined;
  const id = r => `${r.method} ${r.path}`;

  // Overview
  await page.goto(url);
  await page.locator('#overview .ohead h2').waitFor();
  const title = await page.title();
  same('overview title', app.name, await page.locator('#overview .ohead h2').innerText());
  same('overview version', app.version, await page.locator('#overview .ohead em').innerText());
  const rows = await page.locator('#overview .ort.never').evaluateAll(all => all.map(e => ({
    id: e.querySelector('.tag').textContent + ' ' + e.querySelector('b').textContent, never: e.textContent.includes('Never run') })));
  same('overview routes', sorted(app.routes.map(id)), sorted(rows.filter(r => r.never).map(r => r.id)));

  // API: groups and cards
  await page.click('[data-view=api]');
  await page.locator('#tree .rcard').first().waitFor();
  const cards = () => page.locator('#tree').evaluate(tree => {
    const groups = [{ name: null, note: '', routes: [] }];
    for (const e of tree.children) {
      if (e.classList.contains('rg')) {
        groups.push({ name: e.firstChild.textContent, note: (e.querySelector('em') || {}).textContent || '', routes: [], html: !!e.querySelector('em *') });
      } else if (e.classList.contains('rcard') && e.offsetHeight) {
        groups.at(-1).routes.push({ id: e.querySelector('.mth').textContent + ' ' + e.querySelector('.rp > b').textContent,
          key: e.querySelector('.rr').dataset.route, sum: e.querySelector('.sum').textContent, src: e.querySelector('.src').textContent });
      }
    }
    return groups.filter(g => g.name !== null || g.routes.length);
  });
  const shown = await cards();
  const first = r => r.tags[0] ?? null;
  const declared = app.tags.map(t => t.name).filter(name => app.routes.some(r => first(r) === name));
  // "undeclared tags after, in the order they appear": in the order of the routes, as /api/app lists them
  const others = [...new Set(read.routes.map(first).filter(t => t !== null && !declared.includes(t)))];
  const names = declared.length + others.length ? [...declared, ...others, ...(app.routes.some(r => first(r) === null) ? ['No tag'] : [])] : [null];
  same('groups', names, shown.map(g => g.name));
  for (const group of shown) {
    const tag = app.tags.find(t => t.name === group.name);
    same(`group ${group.name}: description`, flat(tag && tag.description), flat(group.note));
    if (group.html) found.push(`group ${group.name}: its description is run as HTML`);
    same(`group ${group.name}: routes`, sorted(app.routes.filter(r => group.name === null || (first(r) ?? 'No tag') === group.name).map(id)), sorted(group.routes.map(r => r.id)));
  }

  // each route, closed then opened
  const all = shown.flatMap(g => g.routes);
  for (const route of app.routes) {
    const card = all.find(c => c.id === id(route));
    if (!card) continue;
    const description = known(route.description);
    if (description !== null) same(`${id(route)} title`, flat(route.summary || description.split('\n')[0]), flat(card.sum));
    if (!card.src.includes(route.function)) found.push(`${id(route)}: function ${route.function} not in ${JSON.stringify(card.src)}`);
    if (!card.src.includes(route.file.split('/').at(-1))) found.push(`${id(route)}: file ${route.file} not in ${JSON.stringify(card.src)}`);

    const box = page.locator('#tree .rcard', { has: page.locator(`.rr[data-route="${card.key}"]`) });
    await box.locator('.rr').click();
    await box.locator('.rbody').waitFor();
    const open = await box.evaluate(e => {
      const text = (root, selector) => [...root.querySelectorAll(selector)].map(x => x.textContent);
      const body = e.querySelector('.rbody');
      const heads = [...body.querySelectorAll('.sh')];
      const part = heads.find(h => h.textContent === 'Parameters' && h.parentElement.classList.contains('part'));
      return {
        form: !!body.querySelector('form'), text: body.innerText, chips: text(body, '.chips span'),
        fields: [...body.querySelectorAll('form [data-f]')].map(f => [f.dataset.f, !!f.closest('.rf').querySelector('label i')]),
        rows: part ? [...part.parentElement.querySelectorAll('.fr')].map(f => [`${f.querySelector('small').textContent}:${f.querySelector('b').firstChild.textContent}`, !!f.querySelector('b i')]) : [],
        media: heads.filter(h => h.textContent.startsWith('Request body')).map(h => (h.querySelector('small') || {}).textContent || ''),
        codes: text(body, '.resp > b'), images: body.querySelectorAll('.rd img, .rd script').length,
        examples: body.querySelectorAll('.resp .ex').length,
      };
    });
    const own = route.parameters.filter(p => p.in !== 'body').map(p => [`${p.in}:${p.name}`, p.required]);
    const bodies = route.parameters.filter(p => p.in === 'body');
    const form = bodies.some(p => /form/.test(p.media_type));
    const wanted = own.concat(form ? bodies.map(p => [`form:${p.name}`, p.required]) : bodies.length ? [['body:body', bodies.some(p => p.required)]] : []);
    if (route.method === 'WEBSOCKET') {
      if (open.form) found.push(`${id(route)}: a form on a WebSocket route`);
      same(`${id(route)} parameters`, sorted(own.map(String)), sorted(open.rows.map(String)));
    } else {
      if (!open.form) found.push(`${id(route)}: no form`);
      // the form also asks for what is needed to send the request: the rest of the address, the identity
      const schemes = ((read.openapi || {}).components || {}).securitySchemes || {};
      const identity = ((operation(route) || {}).security || []).flatMap(Object.keys).map(name => schemes[name]);
      const extra = ([field]) => !wanted.some(w => w[0] === field) && (!route.parameters_known
        || [...route.path.matchAll(/\{(\w+)/g)].some(m => field === `path:${m[1]}`)
        || identity.some(s => s.type === 'apiKey' ? field === `${s.in}:${s.name}` : field.startsWith('auth:')));
      same(`${id(route)} fields`, sorted(wanted.map(String)), sorted(open.fields.filter(f => !extra(f)).map(String)));
    }
    if (form && operation(route)) same(`${id(route)} media type`, [bodies[0].media_type], open.media);
    same(`${id(route)} marks`, sorted([...(route.deprecated ? ['deprecated'] : []), ...(route.in_schema ? [] : ['hidden in Swagger'])]), sorted(open.chips));
    const answers = (operation(route) || {}).responses || {};
    same(`${id(route)} responses`, Object.keys(answers), open.codes);
    same(`${id(route)} responses with an example`, Object.values(answers).filter(a => Object.values(a.content || {}).some(c => Object.keys(c.schema || {}).length)).length, open.examples);
    if (description && !flat(open.text).includes(flat(description))) found.push(`${id(route)}: its description is not shown when opened`);
    if (open.images) found.push(`${id(route)}: its description is run as HTML`);
    await box.locator('.rr').click();
  }

  // schemas, problem
  const schemas = await page.locator('#tree .schemas').evaluateAll(all => all.map(e => e.textContent));
  const expected = Object.keys(((read.openapi || {}).components || {}).schemas || {});
  if (expected.length !== (schemas.length ? Number((schemas[0].match(/Schemas\s*(\d+)/) || [])[1]) : 0)) found.push(`schemas: expected ${expected.length}, got ${JSON.stringify(schemas)}`);
  for (const name of expected) if (!schemas.join().includes(name)) found.push(`schema ${name}: missing`);
  const text = flat(await page.locator('#tree').innerText());
  if (!!app.problem !== text.includes('OpenAPI document not available:')) found.push(`problem on the page: expected ${JSON.stringify(app.problem)}`);
  if (app.problem && !text.includes(app.problem)) found.push('problem: the reason is not on the page');

  // the filter, one field at a time: the route is kept, and what is kept has the text somewhere
  const words = r => [r.method, r.path, r.file, r.function, ...r.tags, r.summary || '', known(r.description) || ''].join(' ').toLowerCase();
  const values = { method: r => r.method, path: r => r.path, file: r => r.file, tag: r => r.tags[0], summary: r => r.summary };
  for (const [field, value] of Object.entries(values)) {
    const route = [...app.routes].reverse().find(value);
    if (!route) continue;
    const query = value(route);
    await page.fill('#search', query);
    const right = app.routes.filter(r => (field === 'tag' ? r.tags : [value(r)]).includes(query)).map(id);
    const allowed = app.routes.filter(r => words(r).includes(query.toLowerCase())).map(id);
    let kept = [];
    const settled = async () => { kept = (await cards()).flatMap(g => g.routes.map(r => r.id)); return right.every(r => kept.includes(r)) && kept.every(k => allowed.includes(k)); };
    for (const end = Date.now() + LIMIT; !(await settled()) && Date.now() < end;) await page.evaluate(() => new Promise(requestAnimationFrame));
    for (const r of right) if (!kept.includes(r)) found.push(`filter on the ${field} ${JSON.stringify(query)}: ${r} is not kept`);
    for (const k of kept) if (!allowed.includes(k)) found.push(`filter on the ${field} ${JSON.stringify(query)}: ${k} is kept`);
  }
  await page.fill('#search', '');
  same('title of the browser tab', title, await page.title());
  for (const line of noise) found.push(`console: ${line}`);
  await page.close();
  return found;
}

(async () => {
  const names = process.argv.length > 2 ? process.argv.slice(2) : PROJECTS;
  const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {});
  let wrong = 0;
  for (const name of names) {
    const server = serve(name);
    let found = [], count = 0;
    try {
      for (const { page, app } of await server.pages) { found.push(...await check(browser, page, app)); count += app.routes.length; }
    } catch (error) {
      found.push(String(error).split('\n').slice(0, 3).join(' '));
    }
    await server.stop();
    console.log(`${found.length ? 'WRONG' : 'ok   '} page ${name} (${count} routes)`);
    for (const line of found) console.log(`        ${line}`);
    wrong += found.length > 0;
  }
  await browser.close();
  console.log(wrong ? `${wrong} of ${names.length} page(s) wrong` : `all ${names.length} right`);
  process.exit(wrong ? 1 : 0);
})();
