// Imagens para os posts do Instagram: fotos da Pixabay (licença livre) e logótipos das empresas (Finnhub).
// GET /api/media?q=oil+rig            → até 8 fotos (sem pessoas reconhecíveis: o servidor de posts escolhe)
// GET /api/media?logo=AAPL            → endereço do logótipo da empresa
// GET /api/media?img=<url>&b64=1      → a própria imagem em base64 (só da Pixabay ou da Finnhub)
// GET /api/media?action=news          → escolhe uma foto para cada notícia dos 2 dias mais recentes que ainda não tenha
//                                       (guarda a cópia no Supabase Storage, como a Pixabay pede, e põe-na no post)
import { fhProfile, hasFinnhub } from '../lib/finnhub.js';
import { createHash } from 'crypto';
import sharp from 'sharp';

export const config = { maxDuration: 60 };

const SBU = () => process.env.SUPABASE_URL, SBK = () => process.env.SUPABASE_SERVICE_ROLE_KEY;
async function sb(path, opt = {}) {
  const r = await fetch(`${SBU()}${path}`, { ...opt, headers: { apikey: SBK(), Authorization: `Bearer ${SBK()}`, 'Content-Type': 'application/json', ...(opt.headers || {}) } });
  const t = await r.text(); let j = null; try { j = t ? JSON.parse(t) : null; } catch {}
  if (!r.ok) throw new Error(`supabase ${r.status}: ${t.slice(0, 200)}`);
  return j;
}

// Tema da foto a partir do texto da notícia (palavras em inglês para a pesquisa na Pixabay)
const TEMAS = [
  [/ciber|hacker|ataque inform|roub\w* (de )?(c[oó]digo|dados)/i, 'cyber security'],
  [/\bchips?\b|semicondutor|nvidia|micron|tsmc|\basml\b|\bamd\b|intel\b/i, 'microchip circuit'],
  [/intelig[eê]ncia artificial|\bIA\b|gemini|openai|chatgpt/, 'artificial intelligence technology'],
  [/petr[oó]leo|brent|opep|crude|\bwti\b/i, 'oil refinery'],
  [/\bg[aá]s natural|\bgnl\b/i, 'gas pipeline'],
  [/\bouro\b|\bprata\b/i, 'gold bars'],
  [/bitcoin|cripto|ethereum/i, 'bitcoin'],
  [/euro.{0,20}d[oó]lar|eur\/usd|c[aâ]mbio|\bmoeda/i, 'euro banknotes'],
  [/\bfed\b|reserva federal|\bbce\b|banco central|juros|infla[cç][aã]o|atas da/i, 'federal reserve building'],
  [/habita[cç][aã]o|\bcasas?\b|imobili|cr[eé]dito [àa] habita/i, 'houses street portugal'],
  [/farmac|sa[uú]de|vacina|medicamento|moderna|pfizer|novo nordisk/i, 'pharmacy laboratory'],
  [/autom[oó]ve|tesla|carros? el[eé]tric|volkswagen|stellantis/i, 'electric car charging'],
  [/avia[cç][aã]o|companhia a[eé]rea|\btap\b|ryanair|boeing|airbus/i, 'airplane sky'],
  [/e[oó]lica|solar|renov[aá]ve|\bedp\b/i, 'wind turbines'],
  [/supermercado|retalho|jer[oó]nimo|sonae|consumo/i, 'supermarket shelves'],
  [/\bbanco|\bbcp\b|banca|santander/i, 'bank building'],
  [/china|hong kong|pequim|xangai|[aá]sia|jap[aã]o|nikkei/i, 'hong kong skyline'],
  [/lisboa|\bpsi\b|portugal|portugues/i, 'lisbon'],
  [/europa|stoxx|\bdax\b|\bcac\b|frankfurt|alemanha|fran[cç]a/i, 'frankfurt skyline'],
  [/wall street|s&p|nasdaq|\bdow\b|nova iorque/i, 'new york skyline'],
  [/emprego|desemprego|sal[aá]rio/i, 'office building'],
  [/tarifa|com[eé]rcio|exporta|importa/i, 'cargo containers port'],
];
const CAT = { Tecnologia: 'technology', Energia: 'oil refinery', Cripto: 'bitcoin', Juros: 'bank building', Moeda: 'euro banknotes', Portugal: 'lisbon', Europa: 'european city', Economia: 'stock market', 'Matérias-primas': 'gold bars' };
const GENTE = /\b(people|person|man|men|woman|women|girl|boy|child|children|kid|face|portrait|model|crowd|businessman|businesswoman|couple|family|selfie|human|lady|guy)\b/i;
function queryFor(p) {
  const txt = `${p.titulo || ''} ${p.texto || ''}`;
  for (const [re, q] of TEMAS) if (re.test(`${p.titulo || ''}`)) return q;
  for (const [re, q] of TEMAS) if (re.test(txt)) return q;
  return CAT[p.cat] || 'stock market chart';
}
// Duas cópias leves de cada foto: média (1080 px, para a capa e o carrossel) e miniatura (420 px, para as listas)
async function versoes(buf) {
  const base = () => sharp(buf).rotate();
  const m = await base().resize({ width: 1080, withoutEnlargement: true }).jpeg({ quality: 70, mozjpeg: true, progressive: true }).toBuffer();
  const t = await base().resize({ width: 420, withoutEnlargement: true }).jpeg({ quality: 66, mozjpeg: true, progressive: true }).toBuffer();
  return { m, t };
}
async function sobe(path, body) {
  const up = await fetch(`${SBU()}/storage/v1/object/news-img/${path}`, { method: 'POST', headers: { apikey: SBK(), Authorization: `Bearer ${SBK()}`, 'Content-Type': 'image/jpeg', 'x-upsert': 'true', 'cache-control': '31536000' }, body });
  if (!up.ok) throw new Error('upload ' + up.status + ' ' + (await up.text()).slice(0, 120));
  return `${SBU()}/storage/v1/object/public/news-img/${path}`;
}
const thumbOf = u => String(u).replace(/(_m)?\.jpg$/, '_s.jpg');

const hash = s => createHash('sha1').update(String(s)).digest('hex').slice(0, 16);

async function pixabay(q) {
  const u = new URL('https://pixabay.com/api/');
  u.search = new URLSearchParams({ key: process.env.PIXABAY_API_KEY, q, image_type: 'photo', safesearch: 'true', per_page: '40', min_width: '1200', orientation: 'horizontal', order: 'popular', lang: 'en' });
  const j = await (await fetch(u)).json();
  return (j.hits || []).filter(h => !GENTE.test(h.tags || ''));
}

async function fotosNoticias(diasN) {
  if (!process.env.PIXABAY_API_KEY) return { ok: false, reason: 'Falta a variável PIXABAY_API_KEY na Vercel.' };
  const rows = await sb('/rest/v1/site_content?key=eq.news&select=data');
  const dias = (rows && rows[0] && rows[0].data && rows[0].data.dias || []).slice(0, Math.max(1, Math.min(+diasN || 2, 30)));
  const desde = new Date(Date.now() - 45 * 864e5).toISOString().slice(0, 10);
  const usadas = new Set(((await sb(`/rest/v1/news_images?day=gte.${desde}&select=pix_id`)) || []).map(r => r.pix_id));
  const feitos = [], erros = [], t0 = Date.now();
  for (const dia of dias) {
    const posts = dia.posts || [];
    const ja = new Map(((await sb(`/rest/v1/news_images?day=eq.${dia.data}&select=title_hash,url,page,author,pix_id,query`)) || []).map(r => [r.title_hash, r]));
    const cache = {};
    for (let i = 0; i < posts.length; i++) {
      if (Date.now() - t0 > 45e3) break; // fica para a próxima volta
      const p = posts[i], th = hash(p.titulo);
      if (p.foto && p.foto.url) continue;
      try {
        let row = ja.get(th);
        if (!row) {
          const q = queryFor(p);
          const hits = cache[q] || (cache[q] = await pixabay(q));
          const h = hits.find(x => !usadas.has(x.id));
          if (!h) { erros.push({ i, q, e: 'sem fotos' }); continue; }
          usadas.add(h.id);
          const src = h.largeImageURL || h.webformatURL;
          const img = await fetch(src); if (!img.ok) throw new Error('download ' + img.status);
          const v = await versoes(Buffer.from(await img.arrayBuffer()));
          const url = await sobe(`${dia.data}/${h.id}_m.jpg`, v.m);
          await sobe(`${dia.data}/${h.id}_s.jpg`, v.t);
          row = { day: dia.data, title_hash: th, pix_id: h.id, url, page: h.pageURL, author: h.user, query: q };
          await sb('/rest/v1/news_images', { method: 'POST', headers: { Prefer: 'resolution=merge-duplicates' }, body: JSON.stringify(row) });
        }
        await sb('/rest/v1/rpc/set_news_photo', { method: 'POST', body: JSON.stringify({ d: dia.data, idx: i, foto: { url: row.url, thumb: /_m\.jpg$/.test(row.url) ? thumbOf(row.url) : undefined, page: row.page, autor: row.author } }) });
        feitos.push({ dia: dia.data, i, q: row.query });
      } catch (e) { erros.push({ i, e: String(e.message || e).slice(0, 160) }); }
    }
  }
  return { ok: true, feitos, erros };
}

// Passa as fotos antigas (originais da Pixabay, 200-500 KB) para as versões leves
async function encolher(diasN) {
  const rows = await sb('/rest/v1/site_content?key=eq.news&select=data');
  const dias = (rows && rows[0] && rows[0].data && rows[0].data.dias || []).slice(0, Math.max(1, Math.min(+diasN || 3, 30)));
  const feitos = [], erros = [], t0 = Date.now();
  for (const dia of dias) for (let i = 0; i < (dia.posts || []).length; i++) {
    if (Date.now() - t0 > 45e3) return { ok: true, feitos, erros, falta: true };
    const f = dia.posts[i].foto;
    if (!f || !f.url || /_m\.jpg$/.test(f.url) || !ALLOWED.test(f.url)) continue;
    try {
      const r = await fetch(f.url); if (!r.ok) throw new Error('download ' + r.status);
      const v = await versoes(Buffer.from(await r.arrayBuffer()));
      const nome = f.url.split('/news-img/')[1].replace(/\.jpg$/, '');
      const url = await sobe(`${nome}_m.jpg`, v.m); await sobe(`${nome}_s.jpg`, v.t);
      await sb('/rest/v1/rpc/set_news_photo', { method: 'POST', body: JSON.stringify({ d: dia.data, idx: i, foto: { ...f, url, thumb: thumbOf(url) } }) });
      await sb(`/rest/v1/news_images?url=eq.${encodeURIComponent(f.url)}`, { method: 'PATCH', body: JSON.stringify({ url }) });
      feitos.push({ dia: dia.data, i, kb: [Math.round(v.m.length / 1024), Math.round(v.t.length / 1024)] });
    } catch (e) { erros.push({ dia: dia.data, i, e: String(e.message || e).slice(0, 160) }); }
  }
  return { ok: true, feitos, erros };
}

const ALLOWED = /^https:\/\/(cdn\.pixabay\.com\/|pixabay\.com\/|static2\.finnhub\.io\/|static\.finnhub\.io\/|mdxcvflzskqetvtprhew\.supabase\.co\/storage\/v1\/object\/public\/news-img\/)/;

export default async function handler(req, res) {
  try {
    if (req.query.action === 'encolher') { res.setHeader('Cache-Control', 'no-store'); res.status(200).json(await encolher(req.query.dias)); return; }
    if (req.query.action === 'news') { res.setHeader('Cache-Control', 'no-store'); res.status(200).json(await fotosNoticias(req.query.dias)); return; }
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
