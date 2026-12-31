// Imagens do carrossel diário do Instagram (1080x1350) e do reel (1080x1920, &f=reel), feitas pelo próprio site.
//   GET /api/igcarousel?d=AAAA-MM-DD&s=0..5   -> JPEG do slide s (0 = capa, último = convite final)
//   GET /api/igcarousel?d=AAAA-MM-DD&info=1   -> quantos slides há e que notícias foram escolhidas
import { carouselData } from '../lib/carousel.js';
import { browser, renderSlide } from '../lib/render.js';

export const config = { maxDuration: 60 };
const lisbonDay = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());

export default async function handler(req, res) {
  const day = /^\d{4}-\d{2}-\d{2}$/.test(String(req.query.d || '')) ? String(req.query.d) : lisbonDay();
  let br;
  try {
    const C = await carouselData(day);
    if (!C) { res.setHeader('Cache-Control', 'no-store'); res.status(404).json({ error: 'sem notícias para ' + day }); return; }
    if (req.query.info) { res.setHeader('Cache-Control', 'no-store'); res.status(200).json({ day, n: C.n, slides: C.S.map(s => ({ tit: s.tit, big: s.big, foto: !!s.img, grafico: !!s.data, logo: !!s.logo })) }); return; }
    const R = req.query.f === 'reel';
    const k = Math.max(0, Math.min(C.n - 1, parseInt(req.query.s || '0', 10) || 0));
    br = await browser(R ? 1920 : 1350);
    const jpg = await renderSlide(br, C, k, R);
    if (req.query.fmt === 'b64') { res.setHeader('Cache-Control', 'no-store'); res.status(200).json({ day, k, b64: jpg.toString('base64') }); return; }
    res.setHeader('Content-Type', 'image/jpeg');
    res.setHeader('Cache-Control', 'public, max-age=300, s-maxage=86400');
    res.status(200).send(jpg);
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store'); res.status(500).json({ error: String(e && e.message || e) });
  } finally { if (br) try { await br.close(); } catch {} }
}
