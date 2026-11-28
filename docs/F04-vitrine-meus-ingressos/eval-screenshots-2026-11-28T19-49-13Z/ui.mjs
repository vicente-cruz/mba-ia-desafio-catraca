import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
const W=process.env.CATRACA_WEB, S='/work/docs/F04-vitrine-meus-ingressos/eval-screenshots-2026-11-28T19-49-13Z/';
const b=await chromium.launch(); 
// UI-01 visitante
let c=await b.newContext(); let p=await c.newPage();
await p.goto(W+'/'); await p.screenshot({path:S+'ui01-vitrine-visitante.png',fullPage:true});
await p.goto(W+'/eventos/evt_7cnmbvgh/'); await p.screenshot({path:S+'ui01-detalhe-esgotado.png'});
console.log('ESGOTADO:',(await p.innerText('body')).replace(/\s+/g,' '), 'forms card:', await p.locator('input[name=card_number]').count());
await p.goto(W+'/eventos/evt_pbyijb6r/'); await p.screenshot({path:S+'ui01-detalhe-vagas-visitante.png'});
console.log('VAGAS visitante:',(await p.innerText('body')).replace(/\s+/g,' '), 'links:', JSON.stringify(await p.locator('a').evaluateAll(a=>a.map(x=>x.textContent.trim()+'->'+x.getAttribute('href')))), 'card input:', await p.locator('input[name=card_number]').count());
// UI-02
c=await b.newContext(); p=await c.newPage();
const em='ui.'+Date.now()+'@catraca.test';
await p.goto(W+'/cadastro/'); await p.fill('input[name=name]','Participante UI'); await p.fill('input[name=email]',em); await p.fill('input[name=password]','Catraca@123');
await p.click('form button[type=submit], form input[type=submit]'); await p.waitForLoadState();
console.log('apos cadastro url',p.url());
await p.goto(W+'/eventos/evt_pbyijb6r/'); await p.screenshot({path:S+'ui02-detalhe-logado.png'});
await p.fill('input[name=card_number]','4000000000000001');
await p.click('form:has(input[name=card_number]) button'); await p.waitForLoadState();
const t0=Date.now(); console.log('apos compra url',p.url());
await p.screenshot({path:S+'ui02-meus-ingressos-pendente.png'});
console.log('PENDENTE:',(await p.innerText('main, body')).replace(/\s+/g,' '));
let ok=false;
for(let i=0;i<12;i++){ const txt=await p.innerText('body'); if(/confirmado/.test(txt)){ok=true;break;} await p.waitForTimeout(500); await p.reload(); }
console.log('confirmado apos',(Date.now()-t0)/1000,'s ok=',ok);
await p.screenshot({path:S+'ui02-meus-ingressos-confirmado.png'});
console.log('CONFIRMADO:',(await p.innerText('body')).replace(/\s+/g,' '));
await b.close();
