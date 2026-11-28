import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
const W=process.env.CATRACA_WEB, D='/work/docs/F07-painel-evento/eval-screenshots-2026-11-28T20-40-09Z';
const b=await chromium.launch(); 
async function login(ctx,email){const p=await ctx.newPage(); await p.goto(W+'/entrar/'); await p.fill('input[name=email]',email); await p.fill('input[name=password]','Catraca@123'); await p.click('button[type=submit]'); await p.waitForLoadState(); return p;}
const ca=await b.newContext({viewport:{width:1100,height:1200}}); const pa=await login(ca,'organizador.a@catraca.test');
await pa.goto(W+'/organizador/eventos/evt_o3ekstmc/'); await pa.screenshot({path:D+'/ui01-gestao.png',fullPage:true});
console.log('UI01', JSON.stringify(await pa.evaluate(()=>[...document.querySelectorAll('dt')].map(d=>d.textContent+'='+d.nextElementSibling.textContent))));
console.log('UI01 buttons', JSON.stringify(await pa.evaluate(()=>[...document.querySelectorAll('button,a')].map(e=>e.textContent.trim()).filter(Boolean))));
await pa.goto(W+'/organizador/eventos/evt_o751ktgm/'); await pa.screenshot({path:D+'/ui02-0-antes.png',fullPage:true});
console.log('UI02 antes', JSON.stringify(await pa.evaluate(()=>[...document.querySelectorAll('dt')].map(d=>d.textContent+'='+d.nextElementSibling.textContent))));
const cp=await b.newContext(); const pp=await login(cp,'participante@catraca.test');
await pp.goto(W+'/eventos/evt_o751ktgm/'); await pp.fill('input[name=card_number]','4111111111110001'); await pp.click('form[action$="comprar/"] button'); await pp.waitForLoadState();
console.log('after buy url',pp.url());
await pa.reload(); await pa.screenshot({path:D+'/ui02-1-pendente.png',fullPage:true});
console.log('UI02 t0', JSON.stringify(await pa.evaluate(()=>[...document.querySelectorAll('dt')].map(d=>d.textContent+'='+d.nextElementSibling.textContent))));
await pa.waitForTimeout(6000); await pa.reload(); await pa.screenshot({path:D+'/ui02-2-confirmado.png',fullPage:true});
console.log('UI02 t6', JSON.stringify(await pa.evaluate(()=>[...document.querySelectorAll('dt')].map(d=>d.textContent+'='+d.nextElementSibling.textContent))));
await b.close();
