// Alertas de preço.
//   GET /api/alerts?action=key   -> chave pública para as notificações (Web Push)
//   GET /api/alerts?action=check -> verifica os alertas ativos e envia as notificações
// A verificação é chamada de 20 em 20 minutos pelo Supabase (pg_cron) e tem um travão
// interno de 10 minutos, por isso chamá-la mais vezes não gasta pedidos ao Twelve Data.
// A chave privada das notificações é derivada da SUPABASE_SERVICE_ROLE_KEY (não é preciso
// criar nenhuma variável nova na Vercel).
import crypto from 'node:crypto';
import webpush from 'web-push';

const MAX_SYMBOLS = 7;          // o plano gratuito do Twelve Data aceita 8 pedidos por minuto
const MIN_GAP_MS = 10 * 60 * 1000;
const SITE = 'https://www.dailyalpha.pt';

function b64url(buf) { return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); }

function vapid() {
  const seed = process.env.SUPABASE_SERVICE_ROLE_KEY || '';
  if (!seed) return null;
  const priv = crypto.createHash('sha256').update('daily-alpha-vapid:' + seed).digest();
  const ecdh = crypto.createECDH('prime256v1');
  ecdh.setPrivateKey(priv);
  return { publicKey: b64url(ecdh.getPublicKey()), privateKey: b64url(priv) };
}

async function db(path, opts = {}) {
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  const r = await fetch(`${url}/rest/v1/${path}`, {
    ...opts,
    headers: { apikey: key, Authorization: `Bearer ${key}`, 'Content-Type': 'application/json', Prefer: 'return=representation', ...(opts.headers || {}) }
  });
  const t = await r.text();
  if (!r.ok) throw new Error(`db ${r.status}: ${t.slice(0, 200)}`);
  return t ? JSON.parse(t) : null;
}

async function quote(symbol, exchange) {
  const key = process.env.TWELVE_DATA_API_KEY;
  const p = new URLSearchParams({ symbol, apikey: key });
  if (exchange) p.set('exchange', exchange);
  const r = await fetch(`https://api.twelvedata.com/quote?${p}`);
  const j = await r.json().catch(() => null);
  if (!j || j.status === 'error' || j.code || !j.close) return null;
  return { price: +j.close, pct: +j.percent_change, currency: j.currency || '' };
}

function fmt(n, lang) {
  return Number(n).toLocaleString(lang === 'en' ? 'en-GB' : 'pt-PT', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function message(a, q, lang) {
  const nm = a.name || a.symbol, cur = q.currency || a.currency || '';
  const en = lang === 'en';
  let body;
  if (a.kind === 'above') body = en ? `${nm} rose above ${fmt(a.target, lang)} ${cur}: now ${fmt(q.price, lang)} ${cur}.` : `${nm} subiu acima de ${fmt(a.target, lang)} ${cur}: está agora a ${fmt(q.price, lang)} ${cur}.`;
  else if (a.kind === 'below') body = en ? `${nm} fell below ${fmt(a.target, lang)} ${cur}: now ${fmt(q.price, lang)} ${cur}.` : `${nm} desceu abaixo de ${fmt(a.target, lang)} ${cur}: está agora a ${fmt(q.price, lang)} ${cur}.`;
  else body = en ? `${nm} is moving ${q.pct > 0 ? '+' : ''}${fmt(q.pct, lang)}% today (${fmt(q.price, lang)} ${cur}).` : `${nm} está a mexer ${q.pct > 0 ? '+' : ''}${fmt(q.pct, lang)}% hoje (${fmt(q.price, lang)} ${cur}).`;
  return { title: en ? '🔔 Price alert' : '🔔 Alerta de preço', body, url: SITE + '/#portfolio', tag: 'alerta-' + a.id };
}

async function check() {
  const runs = await db('alert_runs?id=eq.1&select=last_run');
  const last = runs && runs[0] && runs[0].last_run ? Date.parse(runs[0].last_run) : 0;
  if (Date.now() - last < MIN_GAP_MS) return { skipped: true };
  await db('alert_runs?id=eq.1', { method: 'PATCH', body: JSON.stringify({ last_run: new Date().toISOString() }) });

  const alerts = await db('price_alerts?active=eq.true&select=id,user_id,symbol,name,exchange,currency,kind,target,last_checked&order=last_checked.asc.nullsfirst&limit=500');
  if (!alerts.length) return { alerts: 0 };
  // escolhe os símbolos verificados há mais tempo
  const order = [], seen = new Set();
  for (const a of alerts) { const k = a.symbol + '|' + (a.exchange || ''); if (!seen.has(k)) { seen.add(k); order.push(k); } }
  const pick = order.slice(0, MAX_SYMBOLS);
  const quotes = {};
  for (const k of pick) { const [s, x] = k.split('|'); quotes[k] = await quote(s, x); }

  const keys = vapid();
  if (keys) webpush.setVapidDetails(SITE, keys.publicKey, keys.privateKey);
  const now = new Date().toISOString();
  let fired = 0, sent = 0;
  const checked = [];
  for (const a of alerts) {
    const k = a.symbol + '|' + (a.exchange || '');
    if (!pick.includes(k)) continue;
    checked.push(a.id);
    const q = quotes[k];
    if (!q) continue;
    const t = +a.target;
    const hit = a.kind === 'above' ? q.price >= t : a.kind === 'below' ? q.price <= t : Math.abs(q.pct) >= t;
    if (!hit) continue;
    fired++;
    await db(`price_alerts?id=eq.${a.id}`, { method: 'PATCH', body: JSON.stringify({ active: false, triggered_at: now, triggered_price: q.price, seen: false, last_checked: now }) });
    if (!keys) continue;
    const subs = await db(`push_subs?user_id=eq.${a.user_id}&select=id,endpoint,p256dh,auth,lang`);
    for (const s of subs) {
      try {
        await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, JSON.stringify(message(a, q, s.lang)), { TTL: 3600 });
        sent++;
      } catch (e) {
        if (e && (e.statusCode === 404 || e.statusCode === 410)) await db(`push_subs?id=eq.${s.id}`, { method: 'DELETE' });
      }
    }
  }
  if (checked.length) await db(`price_alerts?id=in.(${checked.join(',')})&active=eq.true`, { method: 'PATCH', body: JSON.stringify({ last_checked: now }) });
  return { alerts: alerts.length, symbols: pick.length, fired, sent };
}

export default async function handler(req, res) {
  const action = req.query.action;
  if (action === 'key') {
    const k = vapid();
    res.setHeader('Cache-Control', 'public, s-maxage=86400');
    if (!k) { res.status(503).json({ error: 'no_key' }); return; }
    res.status(200).json({ publicKey: k.publicKey });
    return;
  }
  if (action === 'check') {
    res.setHeader('Cache-Control', 'no-store');
    try { res.status(200).json(await check()); } catch (e) { res.status(500).json({ error: String(e.message || e).slice(0, 200) }); }
    return;
  }
  res.status(400).json({ error: 'bad_request' });
}
