import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
const W=process.env.CATRACA_WEB, SD='/work/docs/F05-api-parceiros/eval-screenshots-2026-11-29T03-09-47Z';
const b=await chromium.launch(); const p=await b.newPage();
await p.goto(W+'/entrar/'); await p.fill('input[name=email]','participante@catraca.test'); await p.fill('input[name=password]','Catraca@123');
await p.click('form[action*=entrar] button, main button'); await p.waitForLoadState();
await p.goto(W+'/eventos/evt_i550myhg/'); await p.screenshot({path:SD+'/1-detalhe.png'});
await p.fill('input[name=card_number]','4000000000000001');
const t0=Date.now(); console.log('T0_ISO',new Date(t0).toISOString());
await Promise.all([p.waitForLoadState(),p.click('form[action*=comprar] button')]);
await p.waitForLoadState(); console.log('after submit url',p.url()); await p.screenshot({path:SD+'/2-apos-compra.png'});
await p.goto(W+'/meus-ingressos/'); console.log((await p.innerText('main, body')).slice(0,400));
await p.screenshot({path:SD+'/3-meus-ingressos-pendente.png'});
let i=0;
for(;;){ await p.reload(); const t=await p.innerText('body'); if(/confirmado/i.test(t)||Date.now()-t0>20000){console.log('confirmado visto UI ms',Date.now()-t0);break;} await p.waitForTimeout(500);}
await p.screenshot({path:SD+'/4-meus-ingressos-confirmado.png'}); console.log((await p.innerText('body')).slice(0,400));
await b.close();
