// Desenha os slides do carrossel/reel no Chromium do servidor (usado por igcarousel.js e igvideo.js)
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import { slideHtml, reelHtml } from './carousel.js';

export async function browser(h) {
  return puppeteer.launch({ args: chromium.args, defaultViewport: { width: 1080, height: h, deviceScaleFactor: 1 }, executablePath: await chromium.executablePath(), headless: true });
}
export async function renderSlide(br, C, k, R) {
  const HH = R ? 1920 : 1350, pg = await br.newPage();
  try {
    await pg.setViewport({ width: 1080, height: HH, deviceScaleFactor: 1 });
    await pg.setContent(R ? reelHtml(C, k) : slideHtml(C, k), { waitUntil: 'networkidle0', timeout: 25000 });
    await pg.evaluate(() => document.fonts.ready);
    // o texto não pode sair do slide: diminui o título e o "porque importa" até caber
    await pg.evaluate(() => {
      const h2 = document.querySelector('h2'), why = document.querySelector('.why'), src = document.querySelector('.lim') || document.querySelector('.src');
      if (!h2 || !why || !src) return;
      const R = !!document.querySelector('.lim'); let a = R ? 58 : 50, b = R ? 33 : 29;
      for (let i = 0; i < 20 && why.getBoundingClientRect().bottom > src.getBoundingClientRect().top - 24; i++) { if (a > (R ? 46 : 40)) a -= 2; if (b > (R ? 27 : 24)) b -= 1; h2.style.fontSize = a + 'px'; why.style.fontSize = b + 'px'; }
    });
    await pg.evaluate(() => { // capa: títulos compridos
      const w = document.querySelector('.wrap:not(.cta)'), sw = document.querySelector('.sw') || document.querySelector('.lim'); if (!w || !sw) return;
      const R = !sw.classList.contains('sw'), ch1 = w.querySelector('.ch1'), rows = [...w.querySelectorAll('.row')]; let a = R ? 100 : 84, b = R ? 36 : 32;
      for (let i = 0; i < 20 && w.getBoundingClientRect().bottom > sw.getBoundingClientRect().top - 10; i++) { if (a > (R ? 76 : 64)) a -= 4; if (b > (R ? 28 : 25)) b -= 1; ch1.style.fontSize = a + 'px'; rows.forEach(r => { r.style.fontSize = b + 'px'; r.style.padding = '16px 0'; }); }
    });
    await new Promise(r => setTimeout(r, 150));
    return Buffer.from(await pg.screenshot({ type: 'jpeg', quality: 90, clip: { x: 0, y: 0, width: 1080, height: HH } }));
  } finally { try { await pg.close(); } catch {} }
}
