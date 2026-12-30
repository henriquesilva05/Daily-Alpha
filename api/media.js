// Imagens para os posts do Instagram: fotos da Pixabay (licença livre) e logótipos das empresas (Finnhub).
// GET /api/media?q=oil+rig            → até 8 fotos (sem pessoas reconhecíveis: o servidor de posts escolhe)
// GET /api/media?logo=AAPL            → endereço do logótipo da empresa
// GET /api/media?img=<url>&b64=1      → a própria imagem em base64 (só da Pixabay ou da Finnhub)
import { fhProfile, hasFinnhub } from '../lib/finnhub.js';

const ALLOWED = /^https:\/\/(cdn\.pixabay\.com|pixabay\.com|static2\.finnhub\.io|static\.finnhub\.io)\//;

export default async function handler(req, res) {
  try {
    const q = String(req.query.q || '').slice(0, 100);
    if (q) {
      const key = process.env.PIXABAY_API_KEY;
      if (!key) { res.status(500).json({ error: 'Falta a variável PIXABAY_API_KEY na Vercel.' }); return; }
      const u = new URL('https://pixabay.com/api/');
      u.search = new URLSearchParams({ key, q, image_type: 'photo', safesearch: 'true', per_page: '12', min_width: '1080', order: 'popular', lang: 'en', orientation: String(req.query.o || 'all') });
      const r = await fetch(u); const j = await r.json();
      const hits = (j.hits || []).map(h => ({ id: h.id, tags: h.tags, w: h.imageWidth, h: h.imageHeight, url: h.largeImageURL, preview: h.webformatURL, page: h.pageURL, user: h.user }));
      res.setHeader('Cache-Control', 'public, s-maxage=86400'); // a Pixabay pede para guardar os resultados 24 h
      res.status(200).json({ hits }); return;
    }
    if (req.query.logo) {
      const p = hasFinnhub() ? await fhProfile(String(req.query.logo).toUpperCase()) : {};
      res.setHeader('Cache-Control', 'public, s-maxage=604800');
      res.status(200).json({ symbol: String(req.query.logo).toUpperCase(), name: p.name || '', logo: p.logo || '' }); return;
    }
    if (req.query.img) {
      const url = String(req.query.img);
      if (!ALLOWED.test(url)) { res.status(400).json({ error: 'origem não permitida' }); return; }
      const r = await fetch(url); if (!r.ok) { res.status(502).json({ error: 'HTTP ' + r.status }); return; }
      const buf = Buffer.from(await r.arrayBuffer());
      if (buf.length > 8e6) { res.status(413).json({ error: 'imagem demasiado grande' }); return; }
      res.setHeader('Cache-Control', 'public, s-maxage=86400');
      if (req.query.b64) { res.status(200).json({ type: r.headers.get('content-type') || '', b64: buf.toString('base64') }); return; }
      res.setHeader('Content-Type', r.headers.get('content-type') || 'image/jpeg'); res.status(200).send(buf); return;
    }
    res.status(400).json({ error: 'usa ?q=, ?logo= ou ?img=' });
  } catch (e) { res.status(500).json({ error: String(e && e.message || e) }); }
}
