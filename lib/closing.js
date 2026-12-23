// Preços de fecho: o site mostra o preço de fecho da última sessão terminada, nunca o preço ao minuto.
// (As licenças dos dados para mostrar preços em tempo real ao público são caras; os de fecho têm regras mais leves.)

// Hora de fecho (minutos desde a meia-noite, hora local da bolsa) + 15 min de margem para o leilão de fecho e os dados chegarem
const EU = ['XLIS', 'XPAR', 'XAMS', 'XBRU', 'XETR', 'XFRA', 'XMIL', 'XMAD', 'XDUB', 'XWBO', 'XHEL', 'XSTO', 'XCSE', 'XOSL', 'XSWX', 'XETRA'];
const TZ = {
  XLIS: 'Europe/Lisbon', XDUB: 'Europe/Dublin', XLON: 'Europe/London',
  XPAR: 'Europe/Paris', XAMS: 'Europe/Amsterdam', XBRU: 'Europe/Brussels', XETR: 'Europe/Berlin', XETRA: 'Europe/Berlin', XFRA: 'Europe/Berlin',
  XMIL: 'Europe/Rome', XMAD: 'Europe/Madrid', XWBO: 'Europe/Vienna', XHEL: 'Europe/Helsinki', XSTO: 'Europe/Stockholm',
  XCSE: 'Europe/Copenhagen', XOSL: 'Europe/Oslo', XSWX: 'Europe/Zurich'
};

function rule(symbol, mic) {
  const s = String(symbol || ''), m = String(mic || '').toUpperCase();
  if (s.includes('/')) return { tz: 'UTC', close: 24 * 60, days: 7 };             // cripto e moedas: o "dia" fecha à meia-noite UTC
  if (m === 'XLON') return { tz: 'Europe/London', close: 16 * 60 + 50, days: 5 };
  if (m === 'XLIS' || m === 'XDUB') return { tz: TZ[m], close: 16 * 60 + 50, days: 5 }; // 16:30 em Lisboa/Dublin
  if (m === 'XASX') return { tz: 'Australia/Sydney', close: 16 * 60 + 20, days: 5 };
  if (m === 'XHKG') return { tz: 'Asia/Hong_Kong', close: 16 * 60 + 20, days: 5 };
  if (EU.includes(m)) return { tz: TZ[m] || 'Europe/Paris', close: 17 * 60 + 50, days: 5 };
  return { tz: 'America/New_York', close: 16 * 60 + 15, days: 5 };               // EUA (e por omissão)
}

function parts(tz, ms) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', weekday: 'short', hourCycle: 'h23' }).formatToParts(new Date(ms)).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, mins: +p.hour * 60 + +p.minute, wd: p.weekday };
}

// A sessão deste dia (AAAA-MM-DD) já terminou?
export function sessionDone(date, symbol, mic, now = Date.now()) {
  const d = String(date || '').slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d)) return true;
  const r = rule(symbol, mic), t = parts(r.tz, now);
  if (d < t.date) return true;
  if (d > t.date) return false;
  return t.mins >= r.close;
}

// Momento (ms) do último fecho já passado: serve para saber se uma cópia em cache ainda é válida
export function lastCloseMs(symbol, mic, now = Date.now()) {
  const r = rule(symbol, mic);
  for (let back = 0; back < 10; back++) {
    // percorre os dias para trás, de hora a hora, até encontrar a hora de fecho de um dia útil
    const t = parts(r.tz, now - back * 86400e3);
    if (r.days === 5 && (t.wd === 'Sat' || t.wd === 'Sun')) continue;
    const ms = now - back * 86400e3 - (t.mins - r.close) * 60e3;
    if (ms <= now) return ms;
  }
  return now - 3 * 86400e3;
}

// Tira do histórico diário (mais recente primeiro) a barra de uma sessão que ainda não terminou
export function completedBars(vals, symbol, mic) {
  if (!Array.isArray(vals)) return vals;
  let k = 0;
  while (k < vals.length && vals[k] && !sessionDone(vals[k].datetime, symbol, mic)) k++;
  return k ? vals.slice(k) : vals;
}

// Transforma uma cotação no preço de fecho da última sessão terminada.
// bars: histórico diário já sem a sessão em curso (mais recente primeiro), ou null se não houver.
export function toClosing(q, bars) {
  if (!q || typeof q !== 'object') return q;
  const base = { ...q, is_market_open: false, closing: true };
  if (sessionDone(q.datetime, q.symbol, q.mic_code)) return base; // a cotação já é o fecho
  const b0 = bars && bars[0], b1 = bars && bars[1];
  if (b0 && b0.close != null) {
    const c = +b0.close, p = b1 && b1.close != null ? +b1.close : null;
    return {
      ...base, datetime: String(b0.datetime).slice(0, 10), timestamp: null,
      open: b0.open, high: b0.high, low: b0.low, close: String(c), volume: b0.volume,
      previous_close: p != null ? String(p) : null,
      change: p != null ? String(c - p) : null, percent_change: p ? String((c - p) / p * 100) : null
    };
  }
  // sem histórico: usa o fecho anterior que vem na própria cotação, sem variação
  if (q.previous_close != null) {
    return { ...base, close: String(q.previous_close), previous_close: null, change: null, percent_change: null, open: null, high: null, low: null, volume: null, timestamp: null, datetime: '' };
  }
  return null;
}
