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

// Data (AAAA-MM-DD, hora da bolsa) do último fecho já passado
export function lastCloseDate(symbol, mic, now = Date.now()) {
  return parts(rule(symbol, mic).tz, lastCloseMs(symbol, mic, now) - 60e3).date;
}

// Transforma uma cotação no preço de fecho da última sessão terminada.
// bars: histórico diário já sem a sessão em curso (mais recente primeiro), ou null se não houver.
// Durante a sessão, o "fecho anterior" que vem na própria cotação é o fecho da última sessão terminada;
// o histórico só serve para saber o fecho do dia antes desse (e calcular a variação).
export function toClosing(q, bars) {
  if (!q || typeof q !== 'object') return q;
  const base = { ...q, is_market_open: false, closing: true };
  if (sessionDone(q.datetime, q.symbol, q.mic_code)) return base; // a cotação já é o fecho
  const B = Array.isArray(bars) ? bars.filter(b => b && b.close != null && isFinite(+b.close)) : [];
  const pc = q.previous_close != null && isFinite(+q.previous_close) ? +q.previous_close : null;
  let c = null, d = '', p = null, bar = null;
  if (pc != null) {
    c = pc;
    const same = B[0] && Math.abs(+B[0].close - pc) <= Math.abs(pc) * 1e-6;
    if (same) { bar = B[0]; d = String(B[0].datetime).slice(0, 10); p = B[1] ? +B[1].close : null; }
    else { d = lastCloseDate(q.symbol, q.mic_code); p = B[0] && String(B[0].datetime).slice(0, 10) < d ? +B[0].close : null; }
  } else if (B[0]) {
    bar = B[0]; c = +B[0].close; d = String(B[0].datetime).slice(0, 10); p = B[1] ? +B[1].close : null;
  } else return null;
  return {
    ...base, datetime: d, timestamp: null, last_quote_at: undefined,
    open: bar ? bar.open : null, high: bar ? bar.high : null, low: bar ? bar.low : null, volume: bar ? bar.volume : null,
    close: String(c), previous_close: p != null ? String(p) : null,
    change: p != null ? String(c - p) : null, percent_change: p ? String((c - p) / p * 100) : null
  };
}
