import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
const W=process.env.CATRACA_WEB, D='/work/docs/F05-api-parceiros/eval-screenshots-2026-11-29T03-17-15Z';
const b=await chromium.launch(); const p=await b.newPage();
await p.goto(W+'/entrar/'); await p.fill('input[name=email]','participante@catraca.test'); await p.fill('input[name=password]','Catraca@123');
await p.click('button[type=submit]'); await p.waitForLoadState();
await p.goto(W+'/eventos/evt_l2uc4goc/'); await p.screenshot({path:D+'/01-evento.png'});
await p.fill('input[name=card_number]','4000000000000001');
const t0=Date.now(); console.log('T0',t0);
await Promise.all([p.waitForLoadState(), p.click('button:has-text("Comprar")')]);
await p.waitForLoadState('networkidle'); console.log('URL',p.url(),'T+',Date.now()-t0);
await p.screenshot({path:D+'/02-apos-compra.png'});
await p.goto(W+'/meus-ingressos/'); await p.screenshot({path:D+'/03-meus-ingressos.png'});
let last='';
for(let i=0;i<30;i++){ await p.reload(); const t=await p.locator('table tr').nth(1).innerText(); const s=t.replace(/\s+/g,' ');
 if(s!==last){console.log('T+',Date.now()-t0,s); last=s; await p.screenshot({path:D+'/04-estado-'+i+'.png'});} if(/onfirmad/.test(s))break; await p.waitForTimeout(400);}
await b.close();
