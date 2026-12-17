// Imagem do post diário do Instagram (1080x1350), feita pelo próprio site com o modelo de sempre.
//   GET /api/igpost?d=AAAA-MM-DD  -> JPEG com a notícia principal desse dia (por omissão, hoje em Lisboa)
// As notícias vêm da base de dados (a tarefa diária guarda-as todas as manhãs).
import chromium from '@sparticuz/chromium';
import puppeteer from 'puppeteer-core';
import { postHtml } from '../lib/igpost.js';

export const config = { maxDuration: 60 };

function lisbonDay() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
}
export async function newsDay(day) {
  const u = process.env.SUPABASE_URL, k = process.env.SUPABASE_SERVICE_ROLE_KEY;
  const r = await fetch(`${u}/rest/v1/site_content?key=eq.news&select=data`, { headers: { apikey: k, Authorization: `Bearer ${k}` } });
  if (!r.ok) throw new Error('db ' + r.status);
  const rows = await r.json();
  const dias = (rows && rows[0] && rows[0].data && rows[0].data.dias) || [];
  return dias.find(x => x && x.data === day) || null;
}

export default async function handler(req, res) {
  const day = /^\d{4}-\d{2}-\d{2}$/.test(String(req.query.d || '')) ? String(req.query.d) : lisbonDay();
  let browser;
  try {
    const d = await newsDay(day);
    const post = d && d.posts && d.posts[0];
    if (!post) { res.setHeader('Cache-Control', 'no-store'); res.status(404).json({ error: 'sem notícias para ' + day }); return; }
    browser = await puppeteer.launch({ args: chromium.args, defaultViewport: { width: 1080, height: 1350, deviceScaleFactor: 1 }, executablePath: await chromium.executablePath(), headless: true });
    const pg = await browser.newPage();
    await pg.setContent(postHtml(post, day), { waitUntil: 'load' });
    await pg.evaluate(() => document.fonts.ready);
    // o modelo ajusta o tamanho do texto ao espaço; volta a ajustar agora que as letras já carregaram
    await pg.evaluate(() => {
      const w = document.getElementById('w'); if (!w) return;
      const els = [['h', 76, 56], ['t', 34, 27], ['x', 31, 26]];
      els.forEach(a => { const el = document.getElementById(a[0]); if (el) el.style.fontSize = a[1] + 'px'; });
      const fits = () => w.scrollHeight <= w.clientHeight + 1;
      for (let k = 0; k < 40 && !fits(); k++) { let ch = false; els.forEach(a => { const el = document.getElementById(a[0]); if (el && !fits() && a[1] > a[2]) { a[1] -= 2; el.style.fontSize = a[1] + 'px'; ch = true; } }); if (!ch) break; }
    });
    await new Promise(r => setTimeout(r, 300));
    const jpg = await pg.screenshot({ type: 'jpeg', quality: 90, clip: { x: 0, y: 0, width: 1080, height: 1350 } });
    if (req.query.fmt === 'b64') { res.setHeader('Cache-Control', 'no-store'); res.status(200).json({ day, b64: Buffer.from(jpg).toString('base64') }); return; }
    res.setHeader('Content-Type', 'image/jpeg');
    res.setHeader('Cache-Control', 'public, s-maxage=86400, max-age=3600');
    res.status(200).send(Buffer.from(jpg));
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(500).json({ error: String(e && e.message || e).slice(0, 300) });
  } finally {
    if (browser) try { await browser.close(); } catch {}
  }
}
