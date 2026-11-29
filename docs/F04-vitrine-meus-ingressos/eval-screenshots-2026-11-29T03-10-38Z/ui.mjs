import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
const W=process.env.CATRACA_WEB, D='/work/docs/F04-vitrine-meus-ingressos/eval-screenshots-2026-11-29T03-10-38Z';
const b=await chromium.launch(); 
let ctx=await b.newContext(); let p=await ctx.newPage();
await p.goto(W+'/'); await p.screenshot({path:D+'/ui01-home-visitor.png',fullPage:true});
console.log('HOME esgotados:', await p.locator('text=Ingressos esgotados').count());
await p.goto(W+'/eventos/evt_mpy06fr9/'); await p.screenshot({path:D+'/ui01-detail-esgotado.png'});
console.log('DETAIL_ESG esgotados:', await p.locator('text=Ingressos esgotados').count(), 'form comprar:', await p.locator('input[name=card_number]').count());
await p.goto(W+'/eventos/evt_4i54m0s7/'); await p.screenshot({path:D+'/ui01-detail-vagas.png'});
console.log('DETAIL_VAGAS entrar link:', await p.locator('a[href^="/entrar/"]').count(), 'card input:', await p.locator('input[name=card_number]').count(), 'text:', (await p.locator('a[href^="/entrar/?next"]').first().getAttribute('href')));
await ctx.close();
// UI-02
ctx=await b.newContext(); p=await ctx.newPage();
await p.goto(W+'/cadastro/');
await p.fill('input[name=name]','Participante UI'); await p.fill('input[name=email]','ui.novo@catraca.test'); await p.fill('input[name=password]','Senha1234');
await p.click('button[type=submit]'); await p.waitForLoadState();
console.log('after signup url', p.url());
await p.goto(W+'/eventos/evt_l3v9e4vc/'); await p.screenshot({path:D+'/ui02-detail.png'});
await p.fill('input[name=card_number]','4000000000000001');
const t0=Date.now(); await p.click('button:has-text("Comprar")'); await p.waitForLoadState();
console.log('after buy url', p.url(), 'ms', Date.now()-t0);
await p.screenshot({path:D+'/ui02-meus-pendente.png',fullPage:true});
console.log('ROWS0', JSON.stringify(await p.locator('tr').allInnerTexts()));
let n=0, st=''; 
while(Date.now()-t0<12000){ await p.waitForTimeout(500); await p.reload(); const row=await p.locator('tr',{hasText:'Evento UI Compra'}).first().innerText(); n++; if(row.includes('confirmado')){st=row;break;} }
console.log('CONFIRMED after ms', Date.now()-t0, 'reloads', n, JSON.stringify(st));
await p.screenshot({path:D+'/ui02-meus-confirmado.png',fullPage:true});
await b.close();
