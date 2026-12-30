// Finnhub: cotações das ações dos EUA (plano gratuito: 60 pedidos por minuto).
// Só é usada se existir a variável FINNHUB_API_KEY na Vercel; sem ela, tudo continua na Twelve Data.
const FH = 'https://finnhub.io/api/v1';
const US_MIC = new Set(['XNAS', 'XNYS', 'ARCX', 'BATS', 'XASE', 'XNGS', 'XNMS', 'XNCM', 'IEXG', 'PINX', 'PSGM', 'OTCM', 'OTCQ', 'EXPM', 'OTCB']);
const US_EX = /^(NASDAQ|NYSE|NYSE ARCA|NYSE MKT|NYSE AMERICAN|AMEX|BATS|CBOE|ARCA)$/i;
const mem = new Map(); // cache em memória enquanto a função está "quente"

export function hasFinnhub() { return !!process.env.FINNHUB_API_KEY; }

// Decide se um símbolo é uma ação dos EUA que a Finnhub cobre no plano gratuito
export function isUS(symbol, mic, exchange) {
  const s = String(symbol || '');
  if (!/^[A-Z]{1,5}([.-][A-Z])?$/.test(s)) return false;
  if (mic) return US_MIC.has(String(mic).toUpperCase());
  if (exchange) return US_EX.test(String(exchange).trim());
  return true; // sem bolsa indicada, um ticker simples (AAPL, BP) é tratado como americano
}

async function fh(path, params, ttl) {
  const key = process.env.FINNHUB_API_KEY;
  const q = new URLSearchParams({ ...params, token: key }).toString();
  const ck = path + '?' + new URLSearchParams(params).toString();
  const hit = mem.get(ck);
  if (hit && hit.exp > Date.now()) return hit.v;
  const r = await fetch(`${FH}${path}?${q}`, { headers: { 'User-Agent': 'daily-alpha' } });
  if (!r.ok) throw new Error('finnhub ' + r.status);
  const v = await r.json();
  if (ttl) mem.set(ck, { v, exp: Date.now() + ttl * 1000 });
  return v;
}

const str = v => (v === undefined || v === null || Number.isNaN(+v)) ? undefined : String(v);

function nyParts(ms) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short', hourCycle: 'h23' }).formatToParts(new Date(ms)).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, mins: +p.hour * 60 + +p.minute, wd: p.weekday };
}

// Cotação no mesmo formato que a Twelve Data devolve (/quote), para o site não notar diferença
export async function fhQuote(symbol) {
  const sym = String(symbol).replace('-', '.'); // a Finnhub usa BRK.B
  const q = await fh('/quote', { symbol: sym }, 0);
  if (!q || !q.c || !q.t) return null; // símbolo desconhecido ou sem negociação
  let prof = {}, met = {};
  try { prof = await fh('/stock/profile2', { symbol: sym }, 86400) || {}; } catch {}
  try { met = (await fh('/stock/metric', { symbol: sym, metric: 'all' }, 21600) || {}).metric || {}; } catch {}
  const now = nyParts(Date.now());
  const open = !['Sat', 'Sun'].includes(now.wd) && now.mins >= 570 && now.mins < 960;
  const ex = String(prof.exchange || '');
  return {
    symbol, name: prof.name || symbol,
    exchange: /NASDAQ/i.test(ex) ? 'NASDAQ' : /NEW YORK/i.test(ex) ? 'NYSE' : (ex || 'US'),
    mic_code: /NASDAQ/i.test(ex) ? 'XNAS' : /NEW YORK/i.test(ex) ? 'XNYS' : '',
    currency: prof.currency || 'USD',
    datetime: nyParts(q.t * 1000).date, timestamp: q.t,
    // a Twelve Data devolve os números como texto: fazemos igual
    open: str(q.o), high: str(q.h), low: str(q.l), close: str(q.c), previous_close: str(q.pc),
    change: str(q.d), percent_change: str(q.dp),
    is_market_open: open,
    fifty_two_week_low: str(met['52WeekLow']), fifty_two_week_high: str(met['52WeekHigh']),
    source: 'finnhub'
  };
}

// Dados para a calculadora de intrinsic value, no formato do OVERVIEW da Alpha Vantage
// (o OVERVIEW passou a ser pago na Alpha Vantage; na Finnhub é gratuito para empresas dos EUA)
export async function fhOverview(symbol) {
  const sym = String(symbol).replace('-', '.');
  let prof = {}, met = {};
  try { prof = await fh('/stock/profile2', { symbol: sym }, 86400) || {}; } catch {}
  try { met = (await fh('/stock/metric', { symbol: sym, metric: 'all' }, 21600) || {}).metric || {}; } catch {}
  const pick = (...k) => { for (const x of k) { const v = met[x]; if (v !== undefined && v !== null && isFinite(+v)) return +v; } return null; };
  let q0 = null; try { q0 = (await fh('/quote', { symbol: sym }, 300) || {}).c || null; } catch {}
  const eps = pick('epsTTM', 'epsBasicExclExtraItemsTTM', 'epsInclExtraItemsTTM', 'epsAnnual');
  const sh = prof.shareOutstanding ? +prof.shareOutstanding * 1e6 : null;
  if (eps === null && !sh) return null;
  const s = v => (v === null || v === undefined) ? 'None' : String(v);
  return {
    Symbol: symbol, Name: prof.name || symbol, Currency: prof.currency || 'USD',
    EPS: s(eps), SharesOutstanding: s(sh),
    BookValue: s(pick('bookValuePerShareQuarterly', 'bookValuePerShareAnnual')),
    DividendPerShare: s(pick('dividendPerShareTTM', 'dividendPerShareAnnual')),
    PERatio: s(pick('peTTM', 'peBasicExclExtraTTM')),
    EPSGrowth5Y: s(pick('epsGrowth5Y')), RevenueGrowth5Y: s(pick('revenueGrowth5Y')),
    FCFPerShare: s(pick('freeCashFlowPerShareTTM', 'fcfPerShareTTM') ?? (pick('pfcfShareTTM') && q0 ? q0 / pick('pfcfShareTTM') : null)),
    AnalystTargetPrice: 'None', Source: 'Finnhub'
  };
}

// Setor e país de uma empresa dos EUA (para a análise da carteira)
export async function fhProfile(symbol) {
  const sym = String(symbol).replace('-', '.');
  let prof = {};
  try { prof = await fh('/stock/profile2', { symbol: sym }, 604800) || {}; } catch {}
  if (!prof || !prof.finnhubIndustry) return {};
  return { symbol, name: prof.name || symbol, industry: prof.finnhubIndustry || '', country: prof.country || '', currency: prof.currency || '', logo: prof.logo || '', source: 'finnhub' };
}
