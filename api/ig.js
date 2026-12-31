// Publicação automática no Instagram, todos os dias às 9:45 de Lisboa (por omissão só o post do feed).
//   GET /api/ig?action=media&f=post.jpg -> serve as imagens/vídeo do dia (o Instagram vai buscá-las aqui)
//   GET /api/ig?action=run              -> chamado pelo pg_cron de 5 em 5 minutos de manhã:
//        a partir das 9:35 prepara as publicações; a partir das 9:45 publica-as (uma só vez por dia)
//   GET /api/ig?action=status           -> estado do dia (sem segredos)
// A tarefa diária põe os ficheiros no ramo "media" do GitHub (só os do dia: o ramo é substituído).
// Precisa da variável IG_TOKEN na Vercel (token da Meta com instagram_content_publish).
import { caption as igCaption, newsDay } from '../lib/igpost.js';
import { carouselData, carouselCaption, reelCaption } from '../lib/carousel.js';
// reel automático (vídeo feito pelo site com as notícias do dia): só nestes dias da semana (0 = domingo) e a partir desta data
const REEL_FROM = process.env.IG_REEL_FROM || '2027-01-04';
const REEL_DAYS = String(process.env.IG_REEL_DAYS || '1,3,5').split(',').map(Number);
// nesses dias o reel substitui o carrossel (seria a mesma informação) e sai à mesma hora, 9:45
const isReelDay = d => d >= REEL_FROM && REEL_DAYS.includes(new Date(d + 'T12:00:00Z').getUTCDay());
// a partir deste dia o post do feed passa a ser um carrossel (capa + notícias + convite)
const CAROUSEL_FROM = process.env.IG_CAROUSEL_FROM || '2027-01-01';
const RAW = 'https://raw.githubusercontent.com/henriquesilva05/Daily-Alpha/media/';
const FILES = { 'post.jpg': 'image/jpeg', 'historia.jpg': 'image/jpeg', 'reel.mp4': 'video/mp4', 'meta.json': 'application/json' };
const SITE = 'https://www.dailyalpha.pt';
const V = 'v26.0';

function lisbon() {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date()).map(x => [x.type, x.value]));
  return { day: `${p.year}-${p.month}-${p.day}`, min: (+p.hour % 24) * 60 + +p.minute };
}
async function db(path, opt = {}) {
  const u = process.env.SUPABASE_URL, k = process.env.SUPABASE_SERVICE_ROLE_KEY;
  const r = await fetch(`${u}/rest/v1/${path}`, { ...opt, headers: { apikey: k, Authorization: `Bearer ${k}`, 'Content-Type': 'application/json', Prefer: 'return=representation,resolution=merge-duplicates', ...(opt.headers || {}) } });
  const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch {}
  if (!r.ok) throw new Error(`db ${r.status} ${t.slice(0, 200)}`);
  return j;
}
async function getRow(day) { const r = await db(`ig_posts?day=eq.${day}&select=*`); return r && r[0] ? r[0] : null; }
async function putRow(row) { row.updated_at = new Date().toISOString(); await db('ig_posts?on_conflict=day', { method: 'POST', body: JSON.stringify(row) }); return row; }

function api() {
  const tok = process.env.IG_TOKEN || '';
  const host = tok.startsWith('IG') ? 'https://graph.instagram.com' : 'https://graph.facebook.com';
  async function call(path, params = {}, method = 'GET') {
    const qs = new URLSearchParams({ ...params, access_token: tok });
    const r = await fetch(`${host}/${V}/${path}${method === 'GET' ? '?' + qs : ''}`, method === 'GET' ? {} : { method, headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: qs });
    const j = await r.json().catch(() => ({}));
    if (!r.ok || j.error) throw new Error((j.error && j.error.message) || `HTTP ${r.status}`);
    return j;
  }
  async function userId() {
    if (process.env.IG_USER_ID) return process.env.IG_USER_ID;
    if (host.includes('instagram')) { const me = await call('me', { fields: 'user_id' }); return me.user_id || me.id; }
    // token da Página (não expira): a própria página diz qual é a conta de Instagram ligada
    try { const me = await call('me', { fields: 'instagram_business_account' }); if (me.instagram_business_account) return me.instagram_business_account.id; } catch {}
    // token de utilizador: procura nas páginas que ele gere
    const pg = await call('me/accounts', { fields: 'instagram_business_account,name' });
    const a = (pg.data || []).find(p => p.instagram_business_account);
    if (!a) throw new Error('Nenhuma página do Facebook com conta de Instagram profissional ligada a este token.');
    return a.instagram_business_account.id;
  }
  return { tok, call, userId };
}

// a versão exata do ramo "media" (o raw.githubusercontent.com guarda cópias antigas uns minutos)
async function headSha() {
  try {
    const r = await fetch('https://api.github.com/repos/henriquesilva05/Daily-Alpha/commits/media', { headers: { Accept: 'application/vnd.github.sha', 'User-Agent': 'daily-alpha' } });
    const t = (await r.text()).trim();
    return /^[0-9a-f]{40}$/.test(t) ? t : null;
  } catch { return null; }
}
const RAWAT = sha => sha ? `https://raw.githubusercontent.com/henriquesilva05/Daily-Alpha/${sha}/` : RAW;
async function meta() {
  const sha = await headSha();
  const r = await fetch(RAWAT(sha) + 'meta.json', { cache: 'no-store' });
  if (!r.ok) return null;
  try { const m = await r.json(); m._sha = sha; return m; } catch { return null; }
}

async function run() {
  const A = api(), now = lisbon();
  if (!A.tok) return { ok: false, reason: 'Falta a variável IG_TOKEN na Vercel.' };
  if (now.min < 9 * 60 + 35 || now.min > 12 * 60) return { ok: true, reason: 'fora da janela (9:35–12:00)' };
  // o post do feed é feito pelo próprio site, com as notícias de hoje guardadas na base de dados;
  // a história e o Reel (se estiverem ligados em IG_PUBLISH) continuam a vir do ramo "media"
  const d = await newsDay(now.day);
  const post0 = d && d.posts && d.posts[0];
  if (!post0) return { ok: true, reason: 'as notícias de hoje ainda não estão guardadas' };
  let m = await meta();
  if (!m || m.day !== now.day) m = { day: now.day };
  m.post = 'gerado'; m.caption = igCaption(post0);
  let row = (await getRow(now.day)) || { day: now.day, containers: {}, published: {}, errors: {} };
  if (row.done) return { ok: true, reason: 'já publicado hoje', row };
  const ig = await A.userId();
  const url = f => `${SITE}/api/ig?action=media&f=${f}&d=${now.day}` + (m._sha ? `&s=${m._sha}` : '');
  // 1) preparar (contentores)
  // o que publicar sozinho: por omissão só o post do feed (a história leva o autocolante do link,
  // que a API não permite, e o Reel não é publicado). Para mudar: variável IG_PUBLISH=post,story,reel
  const on = String(process.env.IG_PUBLISH || 'post').split(',').map(x => x.trim());
  // se o reel falhar e às 10:30 ainda não tiver saído, publica o carrossel nesse dia (o feed nunca fica vazio)
  const reelFalhou = isReelDay(now.day) && !row.published.reel && row.errors.reel && now.min >= 10 * 60 + 30;
  const want = { post: !!m.post && on.includes('post') && (!isReelDay(now.day) || reelFalhou), story: !!m.story && on.includes('story'), reel: ((!!m.reel && on.includes('reel')) || isReelDay(now.day)) && !(reelFalhou && !row.containers.reel) };
  for (const k of Object.keys(want)) {
    if (!want[k] || row.containers[k] || row.published[k]) continue;
    try {
      let p;
      if (k === 'post' && now.day >= CAROUSEL_FROM) {
        // fotos das notícias primeiro (normalmente já estão), depois os slides
        try { await fetch(`${SITE}/api/media?action=news&dias=1`); } catch {}
        const C = await carouselData(now.day);
        if (!C) throw new Error('sem notícias para o carrossel');
        const v = encodeURIComponent(String(post0.titulo || '').slice(0, 30));
        const urls = Array.from({ length: C.n }, (_, i) => `${SITE}/api/igcarousel?d=${now.day}&s=${i}&v=${v}`);
        const chk = await Promise.all(urls.map(u => fetch(u).then(r => r.ok && String(r.headers.get('content-type') || '').startsWith('image/')).catch(() => false)));
        if (!chk.every(Boolean)) throw new Error('não consegui gerar todos os slides do carrossel');
        row.containers.items = row.containers.items || [];
        for (let i = row.containers.items.length; i < urls.length; i++) {
          const c = await A.call(`${ig}/media`, { image_url: urls[i], is_carousel_item: 'true' }, 'POST');
          row.containers.items.push(c.id); await putRow(row);
        }
        const dia = await newsDay(now.day);
        p = { media_type: 'CAROUSEL', children: row.containers.items.join(','), caption: carouselCaption(C, dia) };
      } else if (k === 'post') {
        const img = `${SITE}/api/igpost?d=${now.day}&v=${encodeURIComponent(String(post0.titulo || '').slice(0, 40))}`;
        const chk = await fetch(img); // gera a imagem (e fica em cache) antes de a pedir ao Instagram
        if (!chk.ok || !String(chk.headers.get('content-type') || '').startsWith('image/')) throw new Error('não consegui gerar a imagem do post (' + chk.status + ')');
        p = { image_url: img, caption: m.caption || '' };
      }
      if (k === 'story') p = { image_url: url(m.story), media_type: 'STORIES' };
      if (k === 'reel' && isReelDay(now.day)) {
        const v = await (await fetch(`${SITE}/api/igvideo?d=${now.day}`)).json();
        if (!v.ok || !v.url) throw new Error('não consegui fazer o vídeo do reel: ' + (v.error || ''));
        const C = await carouselData(now.day);
        p = { video_url: v.url, media_type: 'REELS', caption: reelCaption(C, await newsDay(now.day)), share_to_feed: 'true' };
      } else if (k === 'reel') p = { video_url: url(m.reel), media_type: 'REELS', caption: m.reel_caption || m.caption || '', share_to_feed: 'true' };
      const c = await A.call(`${ig}/media`, p, 'POST');
      row.containers[k] = c.id; delete row.errors[k];
    } catch (e) { row.errors[k] = String(e.message || e).slice(0, 300); }
  }
  await putRow(row);
  // 2) publicar às 9:45 ou depois
  if (now.min >= 9 * 60 + 45) {
    for (const k of ['post', 'story', 'reel']) {
      const cid = row.containers[k];
      if (!cid || row.published[k]) continue;
      try {
        const s = await A.call(cid, { fields: 'status_code' });
        if (s.status_code === 'ERROR' || s.status_code === 'EXPIRED') { row.errors[k] = 'O Instagram recusou o ficheiro (' + s.status_code + ').'; delete row.containers[k]; continue; }
        if (s.status_code !== 'FINISHED') continue; // o vídeo ainda está a ser processado: tenta na próxima volta
        const p = await A.call(`${ig}/media_publish`, { creation_id: cid }, 'POST');
        row.published[k] = p.id; delete row.errors[k];
      } catch (e) { row.errors[k] = String(e.message || e).slice(0, 300); }
    }
    row.done = Object.keys(want).filter(k => want[k]).every(k => row.published[k]);
    await putRow(row);
  }
  return { ok: true, row: { day: row.day, containers: Object.keys(row.containers), published: row.published, errors: row.errors, done: !!row.done } };
}

// Teste do carrossel: cria os contentores no Instagram mas NÃO publica (expiram sozinhos em 24 h)
async function carouselTest(day) {
  const A = api(); if (!A.tok) return { ok: false, reason: 'Falta IG_TOKEN' };
  const C = await carouselData(day); if (!C) return { ok: false, reason: 'sem notícias' };
  const ig = await A.userId(), items = [];
  for (let i = 0; i < C.n; i++) { const c = await A.call(`${ig}/media`, { image_url: `${SITE}/api/igcarousel?d=${day}&s=${i}&v=t`, is_carousel_item: 'true' }, 'POST'); items.push(c.id); }
  const car = await A.call(`${ig}/media`, { media_type: 'CAROUSEL', children: items.join(','), caption: carouselCaption(C, await newsDay(day)) }, 'POST');
  let st = null; for (let t = 0; t < 8; t++) { st = await A.call(car.id, { fields: 'status_code' }); if (st.status_code === 'FINISHED' || st.status_code === 'ERROR') break; await new Promise(r => setTimeout(r, 2500)); }
  return { ok: true, items: items.length, carousel: car.id, status: st && st.status_code, publicado: false };
}

// Publicações especiais (fora do post diário): cada uma só é publicada uma vez e só até à data "ate".
// Imagem em /especial/ (JPEG). Estado guardado em market_cache (só o servidor lhe acede).
const ESPECIAL = {
  'natal-2026': { img: '/especial/natal-2026.jpg', ate: '2026-12-26', caption: "Feliz Natal! 🎄✨\n\n2026 foi um ano a aprender, uma notícia de cada vez. Obrigado por estares desse lado e por acompanhares o Daily Alpha.\n\nQue as tuas festas sejam como um bom investimento: com tempo, paciência e as pessoas certas. 📈\n\nBoas festas, e até 2027! 🥂\n\n👉 Notícias da bolsa explicadas todos os dias em dailyalpha.pt\n\n#FelizNatal #BoasFestas #Bolsa #Investir #InvestirEmPortugal #LiteraciaFinanceira #DailyAlpha" }
};
async function especial(id) {
  const e = ESPECIAL[id];
  if (!e) return { ok: false, reason: 'não existe' };
  const now = lisbon();
  if (now.day > e.ate) return { ok: false, reason: 'fora de prazo' };
  const A = api();
  if (!A.tok) return { ok: false, reason: 'Falta a variável IG_TOKEN na Vercel.' };
  const key = 'ig-especial|' + id;
  const g = await db(`market_cache?key=eq.${encodeURIComponent(key)}&select=data`);
  const st = (g && g[0] && g[0].data) || {};
  if (st.published) return { ok: true, reason: 'já publicado', st };
  const save = async () => db('market_cache?on_conflict=key', { method: 'POST', body: JSON.stringify({ key, data: st, updated_at: new Date().toISOString() }) });
  const ig = await A.userId();
  if (!st.container) {
    const c = await A.call(`${ig}/media`, { image_url: SITE + e.img, caption: e.caption }, 'POST');
    st.container = c.id; await save();
  }
  for (let t = 0; t < 10; t++) {
    const s = await A.call(st.container, { fields: 'status_code' });
    if (s.status_code === 'FINISHED') break;
    if (s.status_code === 'ERROR' || s.status_code === 'EXPIRED') { st.container = null; st.error = s.status_code; await save(); return { ok: false, reason: 'O Instagram recusou a imagem (' + s.status_code + ').' }; }
    await new Promise(r => setTimeout(r, 3000));
  }
  const p = await A.call(`${ig}/media_publish`, { creation_id: st.container }, 'POST');
  st.published = p.id; st.at = new Date().toISOString(); await save();
  return { ok: true, published: p.id };
}

export const config = { maxDuration: 120 };
export default async function handler(req, res) {
  const action = String(req.query.action || '');
  try {
    if (action === 'media') {
      const f = String(req.query.f || '');
      if (!FILES[f]) { res.status(404).end(); return; }
      const sha = /^[0-9a-f]{40}$/.test(String(req.query.s || '')) ? String(req.query.s) : null;
      const r = await fetch(RAWAT(sha) + f);
      if (!r.ok) { res.status(404).end(); return; }
      const buf = Buffer.from(await r.arrayBuffer());
      res.setHeader('Content-Type', FILES[f]);
      res.setHeader('Cache-Control', 'public, s-maxage=600, max-age=600');
      res.status(200).send(buf);
      return;
    }
    res.setHeader('Cache-Control', 'no-store');
    if (action === 'run') { res.status(200).json(await run()); return; }
    if (action === 'carousel_test') { res.status(200).json(await carouselTest(String(req.query.d || lisbon().day))); return; }
    if (action === 'especial') { res.status(200).json(await especial(String(req.query.id || ''))); return; }
    if (action === 'status') {
      const now = lisbon(), m = await meta(), row = await getRow(now.day).catch(() => null);
      let conta = null; if (process.env.IG_TOKEN) { try { const A = api(), id = await A.userId(); const u = await A.call(id, { fields: 'username' }); conta = '@' + u.username; } catch (e) { conta = 'erro: ' + String(e.message || e).slice(0, 160); } }
      const nd = await newsDay(now.day).catch(() => null);
      res.status(200).json({ hoje: now.day, token: !!process.env.IG_TOKEN, conta, noticias_de_hoje: !!(nd && nd.posts && nd.posts.length), ficheiros_de_hoje: !!(m && m.day === now.day), publicado: row ? row.published : {}, erros: row ? row.errors : {} });
      return;
    }
    res.status(400).json({ error: 'action' });
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(500).json({ ok: false, error: String(e.message || e).slice(0, 300) });
  }
}
