// Alertas de preço.
//   GET /api/alerts?action=key   -> chave pública para as notificações (Web Push)
//   GET /api/alerts?action=check -> verifica os alertas ativos e envia as notificações
//   POST /api/alerts?action=news-sub   -> ativa a notificação diária das notícias (sem conta)
//   POST /api/alerts?action=news-unsub -> desativa-a
//   GET  /api/alerts?action=news-send  -> envia a notificação do dia (chamada pelo pg_cron;
//        só envia uma vez por dia, depois das 9h25 de Lisboa e com as notícias de hoje já guardadas)
// A verificação é chamada de 20 em 20 minutos pelo Supabase (pg_cron) e tem um travão
// interno de 10 minutos, por isso chamá-la mais vezes não gasta pedidos ao Twelve Data.
// A chave privada das notificações é derivada da SUPABASE_SERVICE_ROLE_KEY (não é preciso
// criar nenhuma variável nova na Vercel).
import crypto from 'node:crypto';
import webpush from 'web-push';
import { hasFinnhub, isUS, fhQuote } from '../lib/finnhub.js';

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
  if (hasFinnhub() && isUS(symbol, null, exchange)) {
    try { const f = await fhQuote(symbol); if (f) return { price: +f.close, pct: +f.percent_change, currency: f.currency || 'USD' }; } catch {}
  }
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
  // os símbolos dos EUA vão à Finnhub (até 40 por ronda); os outros à Twelve Data (MAX_SYMBOLS por ronda)
  const usK = hasFinnhub() ? order.filter(k => { const [s0, x0] = k.split('|'); return isUS(s0, null, x0); }) : [];
  const pick = usK.slice(0, 40).concat(order.filter(k => !usK.includes(k)).slice(0, MAX_SYMBOLS));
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


/* ---------- notificação diária das notícias ---------- */
const PUSH_HOSTS = /(^|\.)(fcm\.googleapis\.com|googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com|push\.microsoft\.com)$/;

function validSub(b) {
  if (!b || typeof b !== 'object') return null;
  const ep = String(b.endpoint || ''), k = b.keys || {};
  let u; try { u = new URL(ep); } catch (_) { return null; }
  if (u.protocol !== 'https:' || !PUSH_HOSTS.test(u.hostname) || ep.length > 800) return null;
  const p256dh = String(k.p256dh || ''), auth = String(k.auth || '');
  if (!/^[A-Za-z0-9_-]{40,200}$/.test(p256dh) || !/^[A-Za-z0-9_-]{10,60}$/.test(auth)) return null;
  return { endpoint: ep, p256dh, auth, lang: b.lang === 'en' ? 'en' : 'pt' };
}

function lisbonNow() {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date()).map(p => [p.type, p.value]));
  return { day: `${parts.year}-${parts.month}-${parts.day}`, mins: +parts.hour * 60 + +parts.minute };
}

function cut(t, n) { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > n ? t.slice(0, n - 1).replace(/\s\S*$/, '') + '…' : t; }

function newsMessage(day, lang) {
  const en = lang === 'en' && day.en && day.en.resumo;
  const d = new Date(day.data + 'T12:00:00Z');
  const mPT = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
  const mEN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return en
    ? { title: `☕ Today’s market news · ${d.getUTCDate()} ${mEN[d.getUTCMonth()]}`, body: cut(day.en.resumo, 170), url: `${SITE}/en/news/${day.data}/?source=push`, tag: 'da-news' }
    : { title: `☕ As notícias de hoje · ${d.getUTCDate()} ${mPT[d.getUTCMonth()]}`, body: cut(day.resumo, 170), url: `${SITE}/noticias/${day.data}/?source=push`, tag: 'da-news' };
}

async function newsSend(force) {
  const now = lisbonNow();
  if (!force && (now.mins < 9 * 60 + 25 || now.mins > 12 * 60 + 30)) return { skipped: 'hora' };
  const runs = await db('alert_runs?id=eq.1&select=news_last_day');
  if (!force && runs && runs[0] && runs[0].news_last_day === now.day) return { skipped: 'ja_enviado' };
  const rows = await db("site_content?key=eq.news&select=data");
  const day = rows && rows[0] && rows[0].data && rows[0].data.dias && rows[0].data.dias[0];
  if (!day || day.data !== now.day) return { skipped: 'sem_noticias_de_hoje' };
  const keys = vapid();
  if (!keys) return { error: 'no_key' };
  // marca primeiro, para duas chamadas seguidas não enviarem duas vezes
  if (!force) {
    const claim = await db(`alert_runs?id=eq.1&or=(news_last_day.is.null,news_last_day.neq.${now.day})`, { method: 'PATCH', body: JSON.stringify({ news_last_day: now.day }) });
    if (!claim || !claim.length) return { skipped: 'ja_enviado' };
  }
  webpush.setVapidDetails(SITE, keys.publicKey, keys.privateKey);
  const msg = { pt: JSON.stringify(newsMessage(day, 'pt')), en: JSON.stringify(newsMessage(day, 'en')) };
  let sent = 0, gone = 0, failed = 0, from = 0;
  for (;;) {
    const subs = await db(`news_subs?select=id,endpoint,p256dh,auth,lang&order=id.asc&id=gt.${from}&limit=200`);
    if (!subs.length) break;
    from = subs[subs.length - 1].id;
    await Promise.all(subs.map(async s => {
      try {
        await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, msg[s.lang] || msg.pt, { TTL: 6 * 3600, urgency: 'normal', topic: 'da-news' });
        sent++;
      } catch (e) {
        if (e && (e.statusCode === 404 || e.statusCode === 410)) { gone++; await db(`news_subs?id=eq.${s.id}`, { method: 'DELETE' }).catch(() => {}); }
        else failed++;
      }
    }));
    if (subs.length < 200) break;
  }
  return { day: day.data, sent, gone, failed };
}

async function readBody(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  if (typeof req.body === 'string') { try { return JSON.parse(req.body); } catch (_) { return null; } }
  return null;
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
  if (action === 'news-sub' || action === 'news-unsub') {
    res.setHeader('Cache-Control', 'no-store');
    if (req.method !== 'POST') { res.status(405).json({ error: 'method' }); return; }
    try {
      const b = await readBody(req);
      if (action === 'news-unsub') {
        const ep = b && String(b.endpoint || '');
        if (!ep || ep.length > 800) { res.status(400).json({ error: 'bad_request' }); return; }
        await db(`news_subs?endpoint=eq.${encodeURIComponent(ep)}`, { method: 'DELETE', headers: { Prefer: 'return=minimal' } });
        res.status(200).json({ ok: true });
        return;
      }
      const sub = validSub(b);
      if (!sub) { res.status(400).json({ error: 'bad_subscription' }); return; }
      // limite: no máximo 5 subscrições novas por hora a partir do mesmo endereço (guardado só como código anónimo)
      const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || '').split(',')[0].trim();
      sub.ip_hash = crypto.createHash('sha256').update('da-ip:' + (process.env.SUPABASE_SERVICE_ROLE_KEY || '').slice(-16) + ':' + ip).digest('hex').slice(0, 32);
      const since = new Date(Date.now() - 3600e3).toISOString();
      const recent = await db(`news_subs?select=id&ip_hash=eq.${sub.ip_hash}&created_at=gte.${encodeURIComponent(since)}&endpoint=neq.${encodeURIComponent(sub.endpoint)}&limit=6`);
      if (Array.isArray(recent) && recent.length >= 5) { res.status(429).json({ error: 'rate_limited' }); return; }
      await db('news_subs?on_conflict=endpoint', { method: 'POST', body: JSON.stringify(sub), headers: { Prefer: 'resolution=merge-duplicates,return=minimal' } });
      res.status(200).json({ ok: true });
    } catch (e) {
      if (/limite/.test(String(e && e.message))) { res.status(429).json({ error: 'rate_limited' }); return; }
      res.status(500).json({ error: 'db' });
    }
    return;
  }
  if (action === 'news-send') {
    res.setHeader('Cache-Control', 'no-store');
    try { res.status(200).json(await newsSend(false)); } catch (e) { res.status(500).json({ error: String(e.message || e).slice(0, 200) }); }
    return;
  }
  res.status(400).json({ error: 'bad_request' });
}
