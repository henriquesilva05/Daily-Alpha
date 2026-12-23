// Preços de bolsas fora dos EUA (Lisboa, Paris, Amesterdão...) pela Yahoo Finance.
// O plano gratuito da Twelve Data só dá os EUA; a Yahoo não pede chave.
// Devolve os dados no mesmo formato da Twelve Data, para o site não notar a diferença.
const SUF = {
  XLIS: '.LS', XPAR: '.PA', XAMS: '.AS', XBRU: '.BR', XMAD: '.MC', XMIL: '.MI', MTAA: '.MI',
  XETR: '.DE', XFRA: '.F', XLON: '.L', XSWX: '.SW', XDUB: '.IR', XOSL: '.OL', XSTO: '.ST',
  XCSE: '.CO', XHEL: '.HE', XWBO: '.VI', XTSE: '.TO', XASX: '.AX', XHKG: '.HK'
};
const NAMES = { XLIS: 'Euronext Lisbon', XPAR: 'Euronext Paris', XAMS: 'Euronext Amsterdam', XBRU: 'Euronext Brussels', XETR: 'XETRA', XMAD: 'BME', XMIL: 'Borsa Italiana', XLON: 'LSE' };
const UA = { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', Accept: 'application/json' };

export function yahooSymbol(symbol, mic) {
  const s = String(symbol || '').toUpperCase();
  if (/\.[A-Z]{1,2}$/.test(s) && !mic) return s;
  const suf = SUF[String(mic || '').toUpperCase()];
  return suf ? s.replace(/\s+/g, '-') + suf : null;
}

async function chart(ysym, range, interval) {
  let last;
  for (const host of ['query1', 'query2']) {
    try {
      const r = await fetch(`https://${host}.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ysym)}?range=${range}&interval=${interval}&includePrePost=false&events=div`, { headers: UA });
      if (!r.ok) { last = 'HTTP ' + r.status; continue; }
      const j = await r.json();
      const res = j && j.chart && j.chart.result && j.chart.result[0];
      if (res) return res;
      last = (j && j.chart && j.chart.error && j.chart.error.description) || 'sem dados';
    } catch (e) { last = String(e && e.message || e); }
  }
  throw new Error(last || 'yahoo');
}
const f = (n, d = 4) => (n == null || !isFinite(n)) ? null : String(+(+n).toFixed(d));
const day = (t, gmt) => new Date((t + (gmt || 0)) * 1000).toISOString().slice(0, 10);

export async function yQuote(symbol, mic) {
  const y = yahooSymbol(symbol, mic);
  if (!y) return null;
  const r = await chart(y, '1y', '1d');
  const m = r.meta || {};
  const q = (r.indicators && r.indicators.quote && r.indicators.quote[0]) || {};
  const cl = (q.close || []).map((v, k) => [v, k]).filter(x => x[0] != null);
  const price = m.regularMarketPrice != null ? m.regularMarketPrice : (cl.length ? cl[cl.length - 1][0] : null);
  if (price == null) return null;
  const prev = cl.length > 1 ? cl[cl.length - 2][0] : m.chartPreviousClose;
  const lastIdx = cl.length ? cl[cl.length - 1][1] : -1;
  const highs = (q.high || []).filter(v => v != null), lows = (q.low || []).filter(v => v != null);
  const ch = prev ? price - prev : null;
  return {
    symbol: String(symbol).toUpperCase(), name: m.longName || m.shortName || symbol,
    exchange: NAMES[mic] || m.fullExchangeName || m.exchangeName || '', mic_code: mic || '',
    currency: m.currency || 'EUR', datetime: m.regularMarketTime ? day(m.regularMarketTime, m.gmtoffset) : '',
    timestamp: m.regularMarketTime || null,
    open: f(lastIdx >= 0 ? q.open[lastIdx] : null), high: f(m.regularMarketDayHigh), low: f(m.regularMarketDayLow),
    close: f(price), volume: m.regularMarketVolume != null ? String(m.regularMarketVolume) : null,
    previous_close: f(prev), change: f(ch), percent_change: prev ? f(ch / prev * 100) : null,
    is_market_open: false,
    fifty_two_week_low: f(m.fiftyTwoWeekLow != null ? m.fiftyTwoWeekLow : (lows.length ? Math.min(...lows) : null)),
    fifty_two_week_high: f(m.fiftyTwoWeekHigh != null ? m.fiftyTwoWeekHigh : (highs.length ? Math.max(...highs) : null)),
    source: 'Yahoo Finance'
  };
}

export async function ySeries(symbol, mic, size) {
  const y = yahooSymbol(symbol, mic);
  if (!y) return null;
  return ySeriesSym(y, size);
}

// O mesmo, a partir do símbolo da Yahoo (ex.: AAPL, BRK-B)
export async function ySeriesSym(y, size) {
  const range = size <= 22 ? '1mo' : size <= 66 ? '3mo' : size <= 130 ? '6mo' : size <= 260 ? '1y' : size <= 520 ? '2y' : size <= 1300 ? '5y' : size <= 2600 ? '10y' : 'max';
  const r = await chart(y, range, '1d');
  const q = (r.indicators && r.indicators.quote && r.indicators.quote[0]) || {};
  const ts = r.timestamp || [], g = (r.meta && r.meta.gmtoffset) || 0, out = [];
  for (let k = ts.length - 1; k >= 0 && out.length < size; k--) {
    if (q.close[k] == null) continue;
    out.push({ datetime: day(ts[k], g), open: f(q.open[k]), high: f(q.high[k]), low: f(q.low[k]), close: f(q.close[k]), volume: q.volume[k] != null ? String(q.volume[k]) : '0' });
  }
  return out; // mais recente primeiro, como a Twelve Data
}

// Dividendos pagos (histórico) — usados no calendário de dividendos
export async function yDividends(y) {
  if (!y) return null;
  const r = await chart(y, '5y', '1mo');
  const d = (r.events && r.events.dividends) || {};
  const g = (r.meta && r.meta.gmtoffset) || 0;
  return Object.values(d).map(x => ({ ex_date: day(x.date, g), amount: +x.amount })).sort((a, b) => a.ex_date < b.ex_date ? 1 : -1);
}
