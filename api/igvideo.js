// Reel automático do Instagram: desenha os slides verticais do dia, junta-os num MP4 e guarda-o no Supabase Storage
// (bucket "reels"), de onde o Instagram o vai buscar.
//   GET /api/igvideo?d=AAAA-MM-DD          -> { url, kb, s } (se já existir, devolve o que está guardado)
//   GET /api/igvideo?d=AAAA-MM-DD&novo=1   -> volta a fazer o vídeo
import ffmpegPath from 'ffmpeg-static';
import { carouselData } from '../lib/carousel.js';
import { browser, renderSlide } from '../lib/render.js';
import { makeReel } from '../lib/reelvideo.js';

export const config = { maxDuration: 120 };
const SBU = () => process.env.SUPABASE_URL, SBK = () => process.env.SUPABASE_SERVICE_ROLE_KEY;
const lisbonDay = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());

export async function reelFor(day, novo) {
  const path = `${day}/reel.mp4`, url = `${SBU()}/storage/v1/object/public/reels/${path}`;
  if (!novo) { const h = await fetch(url, { method: 'HEAD' }); if (h.ok) return { url, cached: true }; }
  const C = await carouselData(day);
  if (!C) throw new Error('sem notícias para ' + day);
  const t0 = Date.now(), br = await browser(1920), jpgs = [];
  try { for (let k = 0; k < C.n; k++) jpgs.push(await renderSlide(br, C, k, true)); } finally { try { await br.close(); } catch {} }
  const t1 = Date.now(), mp4 = await makeReel(jpgs, ffmpegPath), t2 = Date.now();
  const up = await fetch(`${SBU()}/storage/v1/object/reels/${path}`, { method: 'POST', headers: { apikey: SBK(), Authorization: `Bearer ${SBK()}`, 'Content-Type': 'video/mp4', 'x-upsert': 'true', 'cache-control': '3600' }, body: mp4 });
  if (!up.ok) throw new Error('upload ' + up.status + ' ' + (await up.text()).slice(0, 160));
  return { url, kb: Math.round(mp4.length / 1024), slides: (t1 - t0) / 1000, video: (t2 - t1) / 1000 };
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  const day = /^\d{4}-\d{2}-\d{2}$/.test(String(req.query.d || '')) ? String(req.query.d) : lisbonDay();
  try { res.status(200).json({ ok: true, day, ...(await reelFor(day, !!req.query.novo)) }); }
  catch (e) { res.status(500).json({ ok: false, error: String(e && e.message || e) }); }
}
