// Intermediário de dados de mercado: esconde as chaves e partilha a cache entre todos os leitores.
import { hasFinnhub, isUS, fhQuote, fhOverview, fhProfile } from '../lib/finnhub.js';
import { yahooSymbol, yQuote, ySeries, ySeriesSym, yDividends } from '../lib/yahoo.js';
import { sessionDone, lastCloseMs, completedBars, toClosing } from '../lib/closing.js';
const TD = 'https://api.twelvedata.com';
const AV = 'https://www.alphavantage.co/query';
// Tempo de cache (segundos) por pedido, partilhado na CDN da Vercel
const TTL = {
  search_symbol: 86400, get_quote: 300, get_time_series: 21600,
  get_dividends: 86400, get_statistics: 86400, get_company_info: 604800,
  DIVIDENDS: 86400, ETF_PROFILE: 86400,
  // Dados fundamentais para a calculadora de valor intrínseco
  OVERVIEW: 86400, CASH_FLOW: 86400,
  // Setor e país (análise da carteira)
  PROFILE: 604800
};
const SAFE = /^[A-Za-z0-9.\/\-: &]{1,40}$/;

function qs(o) {
  return Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== '')
    .map(([k, v]) => encodeURIComponent(k) + '=' + encodeURIComponent(v)).join('&');
}
async function getJSON(url) {
  const r = await fetch(url, { headers: { 'User-Agent': 'daily-alpha' } });
  const t = await r.text();
  try { return JSON.parse(t); } catch { return { status: 'error', message: t.slice(0, 300) }; }
}

// Cache persistente no Supabase: cada histórico é pedido à Twelve Data no máximo de 12 em 12 horas,
// para todos os visitantes (o plano gratuito só aceita 8 pedidos por minuto).
async function cacheGet(key) {
  const u = process.env.SUPABASE_URL, k = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!u || !k) return null;
  try {
    const r = await fetch(`${u}/rest/v1/market_cache?key=eq.${encodeURIComponent(key)}&select=data,updated_at`, { headers: { apikey: k, Authorization: `Bearer ${k}` } });
    if (!r.ok) return null;
    const rows = await r.json();
    return rows && rows[0] ? rows[0] : null;
  } catch { return null; }
}
async function cacheSet(key, data) {
  const u = process.env.SUPABASE_URL, k = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!u || !k) return;
  try {
    await fetch(`${u}/rest/v1/market_cache?on_conflict=key`, { method: 'POST', headers: { apikey: k, Authorization: `Bearer ${k}`, 'Content-Type': 'application/json', Prefer: 'resolution=merge-duplicates,return=minimal' }, body: JSON.stringify({ key, data, updated_at: new Date().toISOString() }) });
  } catch {}
}
const SERIES_FRESH_MS = 12 * 3600e3;

async function twelve(tool, i) {
  const key = process.env.TWELVE_DATA_API_KEY;
  if (!key) return { status: 'error', message: 'Falta configurar TWELVE_DATA_API_KEY.' };
  const base = { symbol: i.symbol, mic_code: i.mic_code, apikey: key };
  if (tool === 'search_symbol') {
    const j = await getJSON(`${TD}/symbol_search?${qs({ symbol: i.symbol, outputsize: Math.min(+i.outputsize || 15, 30), apikey: key })}`);
    if (j.status === 'error') return j;
    let data = Array.isArray(j.data) ? j.data : [];
    if (i.instrument_type) {
      const f = String(i.instrument_type).toLowerCase();
      data = data.filter(d => String(d.instrument_type || '').toLowerCase().includes(f === 'stock' ? 'stock' : f));
    }
    return data;
  }
  if (tool === 'get_quote') {
    // O site mostra só preços de fecho: se a sessão de hoje ainda não acabou, usa o fecho da última sessão terminada
    const q = await liveQuote(i, key, base);
    if (!Array.isArray(q) || !q[0]) return q;
    if (sessionDone(q[0].datetime, i.symbol || q[0].symbol, i.mic_code || q[0].mic_code)) return [toClosing(q[0], null)];
    let bars = null;
    try { const s = await twelve('get_time_series', { ...i, outputsize: 10 }); if (Array.isArray(s)) bars = s; } catch {}
    // ações dos EUA: se a Twelve Data recusar (limite por minuto, ou a bolsa indicada), tenta sem bolsa e depois a Yahoo
    if ((!bars || bars.length < 2) && isUS(i.symbol, i.mic_code) && i.mic_code) {
      try { const s = await twelve('get_time_series', { symbol: i.symbol, outputsize: 10 }); if (Array.isArray(s)) bars = s; } catch {}
    }
    if ((!bars || bars.length < 2) && isUS(i.symbol, i.mic_code)) {
      try { const y = await ySeriesSym(String(i.symbol).toUpperCase().replace('.', '-'), 10); if (y && y.length) bars = completedBars(y, i.symbol, i.mic_code); } catch {}
    }
    const c = toClosing(q[0], bars);
    return c ? [c] : q;
  }
  if (tool === 'get_time_series') {
    const size = Math.min(+i.outputsize || 30, 5000);
    const ck = `ts|${String(i.symbol).toUpperCase()}|${i.mic_code || ''}|${size}`;
    const c = await cacheGet(ck);
    // a cópia guardada serve se for recente e tiver sido feita depois do último fecho
    if (c && Date.now() - Date.parse(c.updated_at) < SERIES_FRESH_MS && Date.parse(c.updated_at) >= lastCloseMs(i.symbol, i.mic_code)) return completedBars(c.data, i.symbol, i.mic_code);
    return completedBars(await rawSeries(i, key, base, size, ck, c), i.symbol, i.mic_code);
  }
  return twelveRest(tool, i, key, base);
}

// Cotação tal como vem dos fornecedores (pode ser de uma sessão ainda a decorrer)
async function liveQuote(i, key, base) {
  {
    // ações dos EUA: primeiro a Finnhub (60 pedidos/min), para poupar os 800 pedidos diários da Twelve Data
    if (hasFinnhub() && isUS(i.symbol, i.mic_code)) {
      try { const f = await fhQuote(i.symbol); if (f) return [f]; } catch {}
    }
    // bolsas europeias (Lisboa, Paris...): a Twelve Data gratuita não as tem, vai à Yahoo
    const ext = !isUS(i.symbol, i.mic_code) && yahooSymbol(i.symbol, i.mic_code);
    if (ext) {
      const ck = `q|${String(i.symbol).toUpperCase()}|${i.mic_code || ''}`;
      try { const y = await yQuote(i.symbol, i.mic_code); if (y) { cacheSet(ck, y); return [y]; } } catch {}
      const c = await cacheGet(ck); if (c) return [c.data];
    }
    const j = await getJSON(`${TD}/quote?${qs(base)}`);
    if (j.status === 'error' || j.code) return j;
    const fw = j.fifty_two_week || {};
    return [{ ...j, fifty_two_week: undefined, fifty_two_week_low: fw.low, fifty_two_week_high: fw.high }];
  }
}

// Histórico diário dos fornecedores (guardado na cache do Supabase)
async function rawSeries(i, key, base, size, ck, c) {
  {
    if (!isUS(i.symbol, i.mic_code) && yahooSymbol(i.symbol, i.mic_code)) {
      try { const y = await ySeries(i.symbol, i.mic_code, size); if (y && y.length) { await cacheSet(ck, y); return y; } } catch {}
      if (c) return c.data;
    }
    const j = await getJSON(`${TD}/time_series?${qs({ ...base, interval: '1day', outputsize: size })}`);
    if (j.status === 'error' || j.code) {
      if (c) return c.data; // a Twelve Data recusou (limite): serve a cópia anterior
      return j;
    }
    const vals = Array.isArray(j.values) ? j.values : [];
    if (vals.length) await cacheSet(ck, vals);
    return vals;
  }
}

async function twelveRest(tool, i, key, base) {
  if (tool === 'get_dividends') {
    // histórico de dividendos: Yahoo para todas as bolsas (grátis), guardado 1 dia na cache
    const ck = `div|${String(i.symbol).toUpperCase()}|${i.mic_code || ''}`;
    const c = await cacheGet(ck);
    if (c && Date.now() - Date.parse(c.updated_at) < 24 * 3600e3) return c.data;
    const ysym = yahooSymbol(i.symbol, i.mic_code) || (isUS(i.symbol, i.mic_code) ? String(i.symbol).toUpperCase().replace('.', '-') : null);
    if (ysym) {
      try {
        const d = await yDividends(ysym);
        if (d) { const out = { meta: { symbol: i.symbol, source: 'Yahoo Finance' }, dividends: d }; await cacheSet(ck, out); return out; }
      } catch {}
    }
    if (c) return c.data;
    return getJSON(`${TD}/dividends?${qs({ ...base, range: 'full' })}`);
  }
  if (tool === 'get_statistics') return getJSON(`${TD}/statistics?${qs(base)}`);
  if (tool === 'get_company_info') return getJSON(`${TD}/profile?${qs(base)}`);
  return { status: 'error', message: 'Pedido desconhecido.' };
}

async function alpha(tool, i) {
  if (tool === 'PROFILE') return (hasFinnhub() && isUS(i.symbol)) ? await fhProfile(i.symbol) : {};
  if (tool === 'OVERVIEW' && hasFinnhub() && isUS(i.symbol)) {
    try { const o = await fhOverview(i.symbol); if (o) return o; } catch {}
  }
  const key = process.env.ALPHA_VANTAGE_API_KEY;
  if (!key) return { Information: 'Falta configurar ALPHA_VANTAGE_API_KEY.' };
  return getJSON(`${AV}?${qs({ function: tool, symbol: i.symbol, apikey: key })}`);
}

function isError(server, out) {
  if (server === 'td') {
    try { const j = JSON.parse(out.result); return !!(j && !Array.isArray(j) && (j.status === 'error' || j.code)); } catch { return true; }
  }
  return !!(out && (out.Information || out.Note || out['Error Message'] || out.error));
}

export default async function handler(req, res) {
  if (req.method !== 'GET') { res.status(405).json({ error: 'method' }); return; }
  const { server, tool } = req.query;
  let input = {};
  try { input = JSON.parse(req.query.input || '{}') || {}; } catch { input = {}; }
  if (!TTL[tool] || (server !== 'td' && server !== 'av') || !SAFE.test(String(input.symbol || ''))) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(400).json({ error: 'bad_request' });
    return;
  }
  if (input.mic_code && !/^[A-Z0-9_]{2,20}$/.test(input.mic_code)) delete input.mic_code;
  try {
    const out = server === 'td' ? { result: JSON.stringify(await twelve(tool, input)) } : await alpha(tool, input);
    const err = isError(server, out);
    const plan = err && /plan|upgrade|premium|exclusively/i.test(JSON.stringify(out));
    res.setHeader('Cache-Control', !err ? `public, s-maxage=${TTL[tool]}, stale-while-revalidate=${TTL[tool]}` : plan ? 'public, s-maxage=3600' : 'no-store');
    res.status(200).json(out);
  } catch (e) {
    res.setHeader('Cache-Control', 'no-store');
    res.status(502).json({ error: 'upstream' });
  }
}
