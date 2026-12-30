// Imagens do carrossel diário do Instagram (1080x1350), feitas pelo próprio site.
//   GET /api/igcarousel?d=AAAA-MM-DD&s=0..5   -> JPEG do slide s (0 = capa, último = convite final)
//   GET /api/igcarousel?d=AAAA-MM-DD&info=1   -> quantos slides há e que notícias foram escolhidas
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import { carouselData, slideHtml } from '../lib/carousel.js';

export const config = { maxDuration: 60 };
const lisbonDay = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());

export default async function handler(req, res) {
  const day = /^\d{4}-\d{2}-\d{2}$/.test(String(req.query.d || '')) ? String(req.query.d) : lisbonDay();
  let browser;
  try {
    const C = await carouselData(day);
    if (!C) { res.setHeader('Cache-Control', 'no-store'); res.status(404).json({ error: 'sem notícias para ' + day }); return; }
    if (req.query.info) { res.setHeader('Cache-Control', 'no-store'); res.status(200).json({ day, n: C.n, slides: C.S.map(s => ({ tit: s.tit, big: s.big, foto: !!s.img, grafico: !!s.data, logo: !!s.logo })) }); return; }
    const k = Math.max(0, Math.min(C.n - 1, parseInt(req.query.s || '0', 10) || 0));
    browser = await puppeteer.launch({ args: chromium.args, defaultViewport: { width: 1080, height: 1350, deviceScaleFactor: 1 }, executablePath: await chromium.executablePath(), headless: true });
    const pg = await browser.newPage();
    await pg.setContent(slideHtml(C, k), { waitUntil: 'networkidle0', timeout: 25000 });
    await pg.evaluate(() => document.fonts.ready);
    // o texto não pode sair do slide: diminui o título e o "porque importa" até caber
    await pg.evaluate(() => {
      const h2 = document.querySelector('h2'), why = document.querySelector('.why'), src = document.querySelector('.src');
      if (!h2 || !why || !src) return;
      let a = 50, b = 29;
      for (let i = 0; i < 20 && why.getBoundingClientRect().bottom > src.getBoundingClientRect().top - 24; i++) { if (a > 40) a -= 2; if (b > 24) b -= 1; h2.style.fontSize = a + 'px'; why.style.fontSize = b + 'px'; }
    });
    await pg.evaluate(() => { // capa: títulos compridos
      const w = document.querySelector('.wrap:not(.cta)'), sw = document.querySelector('.sw'); if (!w || !sw) return;
      const ch1 = w.querySelector('.ch1'), rows = [...w.querySelectorAll('.row')]; let a = 84, b = 32;
      for (let i = 0; i < 20 && w.getBoundingClientRect().bottom > sw.getBoundingClientRect().top - 10; i++) { if (a > 64) a -= 4; if (b > 25) b -= 1; ch1.style.fontSize = a + 'px'; rows.forEach(r => { r.style.fontSize = b + 'px'; r.style.padding = '16px 0'; }); }
    });
    await new Promise(r => setTimeout(r, 200));
    const jpg = await pg.screenshot({ type: 'jpeg', quality: 90, clip: { x: 0, y: 0, width: 1080, height: 1350 } });
    if (req.query.fmt === 'b64') { res.setHeader('Cache-Control', 'no-store'); res.status(200).json({ day, k, b64: Buffer.from(jpg).toString('base64') }); return; }
    res.setHeader('Content-Type', 'image/jpeg');
    res.setHeader('Cache-Control', 'public, max-age=300, s-maxage=86400');
    res.status(200).send(Buffer.from(jpg));
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store'); res.status(500).json({ error: String(e && e.message || e) });
  } finally { if (browser) try { await browser.close(); } catch {} }
}
