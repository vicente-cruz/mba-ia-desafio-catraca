import {createRequire} from 'module'; const {chromium}=createRequire('/pwcache/')('playwright');
import fs from 'fs';
const W=process.env.CATRACA_WEB, D='/work/docs/F07-painel-evento/eval-screenshots-2026-11-29T03-32-26Z';
const E1='evt_fzzqkxtn', E6='evt_78b6w8g8';
const b=await chromium.launch();
async function login(ctx,email){const p=await ctx.newPage();await p.goto(W+'/entrar/');await p.fill('input[name=email]',email);await p.fill('input[name=password]','Catraca@123');await Promise.all([p.waitForNavigation(),p.click('button[type=submit]')]);return p;}
const ca=await b.newContext({viewport:{width:1100,height:900}}), cp=await b.newContext({viewport:{width:1100,height:900}});
const a=await login(ca,'organizador.a@catraca.test');


await a.goto(W+'/organizador/eventos/'+E6+'/'); await a.screenshot({path:D+'/ui02-antes-compra.png',fullPage:true});
console.log('UI02 before:',(await a.innerText('body')).replace(/\s+/g,' ').match(/Painel do evento.*?Estornados \d+/)?.[0]);
const p=await login(cp,'participante@catraca.test');
await p.goto(W+'/eventos/'+E6+'/'); await p.fill('input[name=card_number]','4111111111110001');
await Promise.all([p.waitForNavigation(),p.click('form:has(input[name=card_number]) button[type=submit]')]);
const t0=Date.now();
await a.reload(); await a.screenshot({path:D+'/ui02-logo-apos-compra-pendente.png',fullPage:true});
console.log('UI02 right after (+'+(Date.now()-t0)+'ms):',(await a.innerText('body')).replace(/\s+/g,' ').match(/Painel do evento.*?Estornados \d+/)?.[0]);
await a.waitForTimeout(6000); await a.reload(); await a.screenshot({path:D+'/ui02-apos-5s-confirmado.png',fullPage:true});
console.log('UI02 after (+'+(Date.now()-t0)+'ms):',(await a.innerText('body')).replace(/\s+/g,' ').match(/Painel do evento.*?Estornados \d+/)?.[0]);
await b.close();
