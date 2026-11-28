// Verificação integrada de F07 contra o Compose. Uso: ./scripts/browser.sh docs/F07-painel-evento/evidence/verify.mjs
import {createRequire} from 'module';
const {chromium} = createRequire('/pwcache/')('playwright');
const WEB = process.env.CATRACA_WEB, KEY = 'catraca-demo-partner-key', PW = 'Catraca@123';
const OUT = '/work/docs/F07-painel-evento/';
const S02NAME = 'S02 Receita ' + Date.now();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const card = n => '411111111111' + n;
const results = [];
const check = (id, cond, info) => { results.push({id, ok: !!cond, info}); console.log(cond ? 'PASS' : 'FAIL', id, JSON.stringify(info)); };
const browser = await chromium.launch();

async function login(email) {
  const ctx = await browser.newContext(); const page = await ctx.newPage();
  await page.goto(WEB + '/entrar/');
  await page.fill('input[name=email]', email); await page.fill('input[name=password]', PW);
  await page.click('button:has-text("Entrar")'); await page.waitForLoadState();
  return {ctx, page};
}
async function createEvent(page, name, cap, price) {
  await page.goto(WEB + '/organizador/eventos/novo/');
  await page.fill('[name=name]', name); await page.fill('[name=starts_at]', '2027-06-01T20:00');
  await page.fill('[name=location]', 'Bar'); await page.fill('[name=capacity]', String(cap)); await page.fill('[name=price]', price);
  await page.click('button:has-text("Salvar")'); await page.waitForLoadState();
  const mm = page.url().match(/eventos\/(evt_\w+)/); if (!mm) throw new Error('create failed ' + page.url() + (await page.textContent('body')).slice(0, 400));
  const id = mm[1];
  await page.click('text=Publicar'); await page.waitForLoadState();
  return id;
}
async function metrics(page, id) {
  await page.goto(`${WEB}/organizador/eventos/${id}/`);
  return await page.$$eval('[data-metric]', els => Object.fromEntries(els.map(e => [e.dataset.metric, e.textContent.trim()])));
}
const buy = (ctx, id, n) => ctx.request.post(`${WEB}/api/partner/events/${id}/purchases`, {headers: {'X-Api-Key': KEY}, data: {buyerEmail: 'p@x.com', cardNumber: card(n)}});
const apiBuy = async (ctx, id, n) => { const r = await buy(ctx, id, n); return {s: r.status(), b: await r.json()}; };
async function checkin(page, id, code) {
  await page.goto(`${WEB}/organizador/eventos/${id}/`);
  await page.fill('#checkin-code', code); await page.click('text=Registrar entrada'); await page.waitForLoadState();
  return (await page.textContent('#checkin-result')).trim();
}
async function uiBuy(page, id, n) {
  await page.goto(`${WEB}/eventos/${id}/`); await page.fill('[name=card_number]', card(n));
  await page.click('button:has-text("Comprar")'); await page.waitForLoadState();
}
async function status(ctx, tid) { return (await (await ctx.request.get(`${WEB}/api/partner/tickets/${tid}`, {headers: {'X-Api-Key': KEY}})).json()); }

// ---- cenário HTTP-01 / UI-01 / HTTP-04
async function s01() {
  const A = await login('organizador.a@catraca.test'); const id = await createEvent(A.page, 'S01 Painel', 5, '100,00');
  // evento paralelo com 1 estornado (não afeta)
  const o = await createEvent(A.page, 'S01 Outro', 3, '40,00');
  const oc = await apiBuy(A.ctx, o, '0001');
  await sleep(7000);
  A.page.once('dialog', d => d.accept());
  await A.page.goto(`${WEB}/organizador/eventos/${o}/`); await A.page.click('button:has-text("Cancelar evento")'); await A.page.waitForLoadState();
  const t1 = await apiBuy(A.ctx, id, '0001'), t2 = await apiBuy(A.ctx, id, '0001'), t4 = await apiBuy(A.ctx, id, '0004');
  await sleep(40000);
  const e1 = await status(A.ctx, t1.b.ticketId), e4 = await status(A.ctx, t4.b.ticketId);
  const ci = await checkin(A.page, id, t1.b.code);
  const t3 = await apiBuy(A.ctx, id, '0003');
  const m = await metrics(A.page, id);
  await A.page.screenshot({path: OUT + 'ui01-painel.png', fullPage: true});
  check('F07-HTTP-01', e1.status === 'confirmed' && e4.status === 'declined' && m.confirmed === '2' && m.pending === '1' && m.checked_in === '1' && m.available === '2' && m.revenue === 'R$ 200,00' && m.refunded === '0', {ci, m, other: oc.b});
  const labels = await A.page.$$eval('dt', e => e.map(x => x.textContent));
  const body = await A.page.textContent('body');
  check('F07-UI-01', ['Confirmados', 'Pendentes', 'Check-ins', 'Vagas disponíveis', 'Receita', 'Estornados'].every(l => labels.includes(l)) && ['Editar', 'Registrar entrada', 'Cancelar evento'].every(x => body.includes(x)), {labels});
  // HTTP-04
  const B = await login('organizador.b@catraca.test'); const rb = await B.page.goto(`${WEB}/organizador/eventos/${id}/`); const bb = await B.page.content();
  const P = await login('participante@catraca.test'); const rp = await P.page.goto(`${WEB}/organizador/eventos/${id}/`);
  const V = await browser.newContext(); const vp = await V.newPage(); await vp.goto(`${WEB}/organizador/eventos/${id}/`);
  check('F07-HTTP-04', rb.status() === 404 && !bb.includes('Confirmados') && !bb.includes('S01 Painel') && rp.status() === 403 && vp.url().includes('/entrar/'), {b: rb.status(), p: rp.status(), v: vp.url()});
  return {id, o};
}
// ---- HTTP-02
async function s02() {
  const A = await login('organizador.a@catraca.test'); const id = await createEvent(A.page, S02NAME, 2, '100,00');
  const P = await login('participante@catraca.test');
  await uiBuy(P.page, id, '0001');
  const t2 = await apiBuy(A.ctx, id, '0004');
  const edit = async (cap, price) => { await A.page.goto(`${WEB}/organizador/eventos/${id}/editar/`); await A.page.fill('[name=capacity]', cap); await A.page.fill('[name=price]', price); await A.page.click('button:has-text("Salvar")'); await A.page.waitForLoadState(); };
  await edit('3', '100,00');
  const t3 = await apiBuy(A.ctx, id, '0001');
  await edit('3', '150,00');
  await sleep(8000);
  await P.page.goto(WEB + '/meus-ingressos/');
  const code = await P.page.$$eval('tr', (rs, n) => rs.filter(r => r.textContent.includes(n)).map(r => r.lastElementChild.textContent.trim())[0], S02NAME);
  await sleep(32000);
  const t4 = await apiBuy(A.ctx, id, '0001');
  await sleep(8000);
  const s2 = await status(A.ctx, t2.b.ticketId);
  const msg = await checkin(A.page, id, code);
  const m = await metrics(A.page, id);
  await A.page.screenshot({path: OUT + 'http02-painel.png', fullPage: true});
  check('F07-HTTP-02', s2.status === 'declined' && t3.s === 202 && t4.s === 202 && m.confirmed === '3' && m.pending === '0' && m.checked_in === '1' && m.available === '0' && m.revenue === 'R$ 350,00' && m.refunded === '0', {m, msg, t3: t3.s, t4: t4.s});
  return id;
}
// ---- HTTP-03
async function s03() {
  const A = await login('organizador.a@catraca.test'); const id = await createEvent(A.page, 'S03 Cancela', 5, '50,00');
  const t5 = await apiBuy(A.ctx, id, '0003'), t6 = await apiBuy(A.ctx, id, '0001');
  await sleep(7000);
  const pre = await status(A.ctx, t6.b.ticketId);
  A.page.once('dialog', d => d.accept());
  await A.page.goto(`${WEB}/organizador/eventos/${id}/`);
  const mpre = await metrics(A.page, id);
  const t0 = Date.now();
  await A.page.click('button:has-text("Cancelar evento")'); await A.page.waitForLoadState();
  let s5, s6; do { s5 = await status(A.ctx, t5.b.ticketId); s6 = await status(A.ctx, t6.b.ticketId); if (s5.status === 'cancelled' && s6.status === 'refunded') break; await sleep(500); } while (Date.now() - t0 < 12000);
  const dt = Date.now() - t0;
  await sleep(45000);
  const m = await metrics(A.page, id);
  await A.page.screenshot({path: OUT + 'http03-painel-cancelado.png', fullPage: true});
  const home = await (await A.ctx.request.get(WEB + '/')).text();
  const list = await (await A.ctx.request.get(WEB + '/api/partner/events', {headers: {'X-Api-Key': KEY}})).text();
  const p = await apiBuy(A.ctx, id, '0001');
  const ed = await A.page.goto(`${WEB}/organizador/eventos/${id}/editar/`);
  const edHtml = await A.page.content();
  check('F07-HTTP-03', pre.status === 'confirmed' && mpre.pending === '1' && s6.status === 'refunded' && s5.status === 'cancelled' && dt <= 10000 && m.confirmed === '0' && m.pending === '0' && m.checked_in === '0' && m.available === '0' && m.revenue === 'R$ 0,00' && m.refunded === '1' && !home.includes(id) && !list.includes(id) && p.s === 404 && p.b.error === 'event_not_available', {dt, m, mpre, purchase: p, editStatus: ed.status(), editHasForm: edHtml.includes('name="capacity"')});
  return id;
}
// ---- UI-02
async function s04() {
  const A = await login('organizador.a@catraca.test'); const id = await createEvent(A.page, 'S04 Vitrine', 5, '80,00');
  const P = await login('participante@catraca.test'); await uiBuy(P.page, id, '0001');
  const m1 = await metrics(A.page, id); await A.page.screenshot({path: OUT + 'ui02-antes.png', fullPage: true});
  await sleep(8000);
  const m2 = await metrics(A.page, id); await A.page.screenshot({path: OUT + 'ui02-depois.png', fullPage: true});
  check('F07-UI-02', m1.pending === '1' && m1.confirmed === '0' && m1.available === '4' && m2.confirmed === '1' && m2.pending === '0' && m2.available === '4', {m1, m2});
}
// ---- HTTP-05
async function s05() {
  const A = await login('organizador.a@catraca.test'); const out = [];
  for (const nm of ['E4', 'E5']) {
    const id = await createEvent(A.page, 'S05 Rajada ' + nm, 5, '20,00');
    const rs = await Promise.all(Array.from({length: 30}, () => buy(A.ctx, id, '0001')));
    const st = rs.map(r => r.status()); const c = s => st.filter(x => x === s).length;
    await sleep(10000);
    const m = await metrics(A.page, id);
    out.push({nm, s202: c(202), s409: c(409), m});
    check('F07-HTTP-05-' + nm, c(202) === 5 && c(409) === 25 && m.confirmed === '5' && m.available === '0' && m.pending === '0', {s202: c(202), s409: c(409), m});
  }
}
await Promise.all([s01(), s02(), s03(), s04(), s05()]);
await browser.close();
console.log('SUMMARY', results.every(r => r.ok) ? 'ALL PASS' : 'FAILURES');
