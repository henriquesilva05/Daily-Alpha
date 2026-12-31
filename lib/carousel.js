// Carrossel diário do Instagram (1080x1350): capa + 1 slide por notícia (foto, número grande, gráfico de fecho,
// "Porque importa") + slide final. Usado por api/igcarousel.js (imagens) e api/ig.js (publicação e legenda).
import { TEMPLATE, dataLonga, newsDay } from './igpost.js';
import { ySeriesSym } from './yahoo.js';
import { fhProfile, hasFinnhub } from './finnhub.js';

export { newsDay };
const FONTS = (TEMPLATE.match(/@font-face\{[^}]+\}/g) || []).join('');
const ICON = 'https://www.dailyalpha.pt/icon-192.png';

// símbolo da notícia -> símbolo na Yahoo (para o gráfico) ; null = sem gráfico
const IDX = {
  's&p 500': '^GSPC', 'futuros s&p 500': '^GSPC', nasdaq: '^IXIC', 'nasdaq 100': '^NDX', 'futuros nasdaq 100': '^NDX', 'dow jones': '^DJI', 'futuros dow jones': '^DJI',
  'stoxx 600': '^STOXX', psi: 'PSI20.LS', 'psi (lisboa)': 'PSI20.LS', dax: '^GDAXI', cac: '^FCHI', 'cac 40': '^FCHI', ibex: '^IBEX', 'ibex 35': '^IBEX', ftse: '^FTSE', 'ftse 100': '^FTSE',
  nikkei: '^N225', 'hang seng': '^HSI', brent: 'BZ=F', 'petróleo brent': 'BZ=F', wti: 'CL=F', ouro: 'GC=F', prata: 'SI=F', 'gás natural': 'NG=F',
  bitcoin: 'BTC-USD', ethereum: 'ETH-USD', 'eur/usd': 'EURUSD=X', 'usd/jpy': 'JPY=X', 'gbp/eur': 'GBPEUR=X', 'eur/gbp': 'EURGBP=X'
};
const LIS = ['GALP', 'EDP', 'EDPR', 'BCP', 'JMT', 'EGL', 'CTT', 'NOS', 'SON', 'NVG', 'ALTR', 'SEM', 'RENE', 'COR', 'IBS', 'TDSA', 'SCP', 'GVOLT', 'MCP', 'PHR', 'SONC', 'ESON'];
const NOMES = { '^GSPC': 'S&P 500', '^IXIC': 'Nasdaq', '^NDX': 'Nasdaq 100', '^DJI': 'Dow Jones', '^STOXX': 'Stoxx 600', 'PSI20.LS': 'PSI', 'BZ=F': 'Brent', 'GC=F': 'Ouro', 'BTC-USD': 'Bitcoin', 'EURUSD=X': 'EUR/USD' };

function ysym(s) {
  const k = String(s || '').trim(), l = k.toLowerCase();
  if (IDX[l]) return IDX[l];
  const u = k.toUpperCase();
  if (LIS.includes(u)) return u + '.LS';
  if (/^[A-Z]{1,5}(\.[A-Z])?$/.test(u)) return u.replace('.', '-'); // ações dos EUA
  return null;
}
const isUSStock = s => { const u = String(s || '').toUpperCase(); return /^[A-Z]{1,5}$/.test(u) && !LIS.includes(u) && !IDX[String(s).toLowerCase()]; };
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const pctTxt = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(2).replace('.', ',') + '%';
function porque(p) {
  let t = String(p.explica || '').replace(/^O que é que isto significa\?\s*/i, '').trim();
  if (t.length > 280) { const cut = t.slice(0, 280); const i = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('! '), cut.lastIndexOf('? ')); t = i > 100 ? cut.slice(0, i + 1) : cut.replace(/\s+\S*$/, '') + '…'; }
  return t;
}
function ticks(p) { try { const t = typeof p.tickers === 'string' ? JSON.parse(p.tickers.replace(/'/g, '"')) : p.tickers; return Array.isArray(t) ? t : []; } catch { return []; } }

// escolhe até 4 notícias: a manchete e depois temas diferentes, de preferência com números
export function pick(posts) {
  const out = [], cats = new Set();
  const score = p => (ticks(p).length ? 2 : 0) + (p.foto ? 1 : 0);
  if (posts[0]) { out.push(0); cats.add(posts[0].cat); }
  // o público é português: uma notícia de Portugal entra sempre, se houver
  const pt = posts.findIndex((p, i) => i > 0 && /portugal/i.test(p.cat || ''));
  if (pt > 0 && !cats.has(posts[pt].cat)) { out.push(pt); cats.add(posts[pt].cat); }
  const rest = posts.map((p, i) => i).slice(1).sort((a, b) => score(posts[b]) - score(posts[a]) || a - b);
  for (const i of rest) { if (out.length >= 4) break; if (!cats.has(posts[i].cat)) { out.push(i); cats.add(posts[i].cat); } }
  for (const i of rest) { if (out.length >= 4) break; if (!out.includes(i)) out.push(i); }
  return out.sort((a, b) => a - b);
}

async function slideData(p, day) {
  const t = ticks(p)[0] || null;
  const d = { cat: p.cat || '', tit: p.titulo || '', why: porque(p), src: (p.fonte || {}).nome || '', img: p.foto && p.foto.url || '', big: '', up: p.humor === 'sobe', label: '', data: null, logo: '' };
  if (t && isFinite(+t.v)) { d.big = pctTxt(+t.v); d.up = +t.v >= 0; }
  const ys = t ? ysym(t.s) : null;
  if (ys) {
    try {
      const s = await ySeriesSym(ys, 30);
      // só sessões já fechadas: o carrossel sai de manhã, por isso tira o dia de hoje
      const hoje = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Lisbon', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
      const done = (s || []).filter(x => String(x.datetime) < hoje && String(x.datetime) <= day);
      if (done.length > 5) d.data = done.slice(0, 22).reverse().map(x => [x.datetime, +x.close]);
    } catch {}
  }
  if (t) d.label = String(t.s);
  if (t && isUSStock(t.s) && hasFinnhub()) { try { const pr = await fhProfile(String(t.s).toUpperCase()); if (pr.logo) d.logo = pr.logo; if (pr.name) d.label = `${pr.name} (${String(t.s).toUpperCase()})`; } catch {} }
  return d;
}

export async function carouselData(day) {
  const dia = await newsDay(day);
  if (!dia || !dia.posts || !dia.posts.length) return null;
  const idx = pick(dia.posts);
  const S = [];
  for (const i of idx) S.push(await slideData(dia.posts[i], day));
  return { day, data: dataLonga(day), S, n: S.length + 2 };
}

const CSS = `
*{box-sizing:border-box}html,body{margin:0;width:1080px;height:1350px;overflow:hidden}
body{background:radial-gradient(1200px 900px at 50% 20%,#13213f 0%,#0a1019 62%);font-family:'Inter',sans-serif;color:#fff;position:relative}
.top{position:absolute;top:58px;left:64px;right:64px;display:flex;align-items:center;justify-content:space-between;z-index:3}
.brand{display:flex;align-items:center;gap:18px;font-size:34px;font-weight:700;letter-spacing:-.5px;text-shadow:0 2px 12px rgba(0,0,0,.5)}.brand b{font-weight:400;color:#c7d2fe}
.logo{width:60px;height:60px;border-radius:16px;display:block}
.pg{font-size:24px;color:#cbd5e1;font-weight:600;text-shadow:0 2px 12px rgba(0,0,0,.6)}
.hero{position:absolute;left:0;right:0;top:0;height:640px;background-size:cover;background-position:center}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,16,25,.55) 0%,rgba(10,16,25,.15) 30%,rgba(10,16,25,.6) 70%,#0a1019 100%)}
.ov{position:absolute;left:72px;right:72px;top:390px;z-index:2}
.pill{display:inline-block;font-size:24px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;color:#a5b4fc;background:rgba(10,16,25,.72);padding:10px 20px;border-radius:99px}
.row1{display:flex;align-items:center;gap:22px;margin-top:18px}
.lg{width:80px;height:80px;border-radius:18px;background:#fff;object-fit:contain;padding:7px}
.big{font-family:'Inter Display','Inter',sans-serif;font-size:132px;font-weight:800;letter-spacing:-5px;line-height:1;text-shadow:0 4px 30px rgba(0,0,0,.45)}
.up{color:#22c55e}.dn{color:#ef4444}
.lab{font-size:26px;color:#dbe3f0;font-weight:600;margin-top:8px}
.body2{position:absolute;left:72px;right:72px;top:646px}
h2{font-family:'Inter Display','Inter',sans-serif;font-size:50px;line-height:1.12;font-weight:800;letter-spacing:-1.2px;margin:0 0 22px}
.why{font-size:29px;line-height:1.45;color:#c4cede;border-left:6px solid #6c9bff;padding-left:26px}.why b{color:#fff}
.src{position:absolute;left:72px;bottom:60px;font-size:22px;color:#6b7a96;font-weight:600}
.sw{position:absolute;right:72px;bottom:56px;font-size:26px;color:#6c9bff;font-weight:700}
.grid4{position:absolute;left:0;right:0;top:0;height:470px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr}
.grid4 div{background-size:cover;background-position:center;background-color:#13213f}
.grid4:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,16,25,.6),rgba(10,16,25,.25) 40%,#0a1019)}
.wrap{position:absolute;left:72px;right:72px;top:350px;z-index:2}
.cdate{font-size:30px;color:#6c9bff;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.ch1{font-family:'Inter Display','Inter',sans-serif;font-size:84px;line-height:1.02;font-weight:800;letter-spacing:-3px;margin:14px 0 34px}
.row{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:22px 0;border-top:1.5px solid rgba(147,164,195,.18);font-size:32px;font-weight:600}
.row:last-child{border-bottom:1.5px solid rgba(147,164,195,.18)}.row span{flex:1;line-height:1.25}.row b{font-size:36px;font-weight:800;white-space:nowrap}
.cta{top:190px}.cta h1{font-family:'Inter Display','Inter',sans-serif;font-size:92px;line-height:1.04;font-weight:800;letter-spacing:-3px;margin:30px 0 40px}.cta h1 span{color:#6c9bff}
.cta p{font-size:34px;line-height:1.45;color:#c4cede;margin:0 0 30px}
.btn{display:inline-block;background:#6c9bff;color:#0a1019;font-weight:800;font-size:38px;padding:26px 44px;border-radius:24px;margin-top:20px}
.ic{margin-top:70px;font-size:28px;color:#93a4c3;font-weight:600}
.legal{position:absolute;left:72px;right:72px;bottom:60px;font-size:22px;color:#6b7a96}
`;

function chart(d, w, h) {
  const D = d.data; if (!D) return '';
  const v = D.map(x => x[1]); let mn = Math.min(...v), mx = Math.max(...v); const pad = (mx - mn) * .12 || 1; mn -= pad; mx += pad;
  const X = i => 14 + i / (D.length - 1) * (w - 40), Y = x => h - (x - mn) / (mx - mn) * h;
  const P = D.map((x, i) => [X(i), Y(x[1])]); const col = d.up ? '#22c55e' : '#ef4444';
  const path = 'M' + P.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' L'); const L = P[P.length - 1];
  const m = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'], fd = s => { const q = s.split('-'); return (+q[2]) + ' ' + m[+q[1] - 1]; };
  return `<svg width="${w}" height="${h + 50}" viewBox="0 0 ${w} ${h + 50}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".32"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs>` +
    [.25, .5, .75].map(f => `<line x1="0" x2="${w}" y1="${h * f}" y2="${h * f}" stroke="#93a4c3" stroke-opacity=".12" stroke-width="2"/>`).join('') +
    `<path d="${path} L${L[0]},${h} L${P[0][0]},${h} Z" fill="url(#g)"/><path d="${path}" fill="none" stroke="${col}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/>` +
    `<circle cx="${L[0]}" cy="${L[1]}" r="11" fill="${col}"/><circle cx="${L[0]}" cy="${L[1]}" r="22" fill="${col}" fill-opacity=".25"/>` +
    `<text x="14" y="${h + 42}" fill="#6b7a96" font-size="22" font-family="Inter" font-weight="600">${fd(D[0][0])}</text><text x="${w - 26}" y="${h + 42}" fill="#6b7a96" font-size="22" font-family="Inter" font-weight="600" text-anchor="end">${fd(D[D.length - 1][0])}</text></svg>`;
}

const head = (i, n, right) => `<div class="top"><div class="brand"><img src="${ICON}" class="logo"><span>Daily <b>Alpha</b></span></div><div class="pg">${right || (i + '/' + n)}</div></div>`;

export function slideHtml(C, k) {
  const N = C.n; let h = '';
  if (k === 0) {
    const ttl = `As ${C.S.length} notícias que mexem com a bolsa hoje`;
    h = `<div class="grid4">${C.S.slice(0, 4).map(s => `<div style="background-image:url('${esc(s.img)}')"></div>`).join('')}</div>${head(0, 0, '&nbsp;')}` +
      `<div class="wrap"><div class="cdate">${esc(C.data)}</div><div class="ch1">${ttl}</div>` +
      C.S.map(s => `<div class="row"><span>${esc(s.tit)}</span>${s.big ? `<b class="${s.up ? 'up' : 'dn'}">${s.big}</b>` : ''}</div>`).join('') + `</div><div class="sw">Desliza →</div>`;
  } else if (k <= C.S.length) {
    const s = C.S[k - 1], ch = s.data ? 200 : 0;
    h = (s.img ? `<div class="hero" style="background-image:url('${esc(s.img)}')"></div>` : '') + head(k + 1, N) +
      `<div class="ov"><div><span class="pill">${esc(s.cat)}</span></div>` +
      (s.big ? `<div class="row1">${s.logo ? `<img class="lg" src="${esc(s.logo)}">` : ''}<div class="big ${s.up ? 'up' : 'dn'}">${s.big}</div></div><div class="lab">${esc(s.label)}</div>` : '') + `</div>` +
      `<div class="body2" style="${ch ? '' : 'top:700px'}">${ch ? `<div style="margin:6px 0 22px">${chart(s, 936, ch)}</div>` : ''}<h2>${esc(s.tit)}</h2><div class="why"><b>Porque importa:</b> ${esc(s.why)}</div></div>` +
      `<div class="src">${s.src ? 'Fonte: ' + esc(s.src) + ' · ' : ''}${s.data ? 'preços de fecho · ' : ''}${s.img ? 'foto: Pixabay' : ''}</div><div class="sw">→</div>`;
  } else {
    h = head(N, N) + `<div class="wrap cta"><div class="cdate">E há mais</div><h1>Estas e outras notícias, <span>explicadas</span> para quem começa</h1>` +
      `<p>Todas as manhãs, em português simples. Com portfólio gratuito, simuladores e glossário.</p><div class="btn">dailyalpha.pt</div>` +
      `<div class="ic">Guarda este post · Partilha · Segue @dailyalpha.app</div></div><div class="legal">Conteúdo educativo. Não é aconselhamento financeiro.</div>`;
  }
  return `<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><style>${FONTS}${CSS}</style></head><body>${h}</body></html>`;
}

export function carouselCaption(C, dia) {
  const L = [`📰 As ${C.S.length} notícias que mexem com a bolsa hoje (${C.data}) 👇`, ''];
  const num = ['1️⃣', '2️⃣', '3️⃣', '4️⃣'];
  C.S.forEach((s, i) => L.push(`${num[i] || '•'} ${s.tit}${s.big ? ` (${s.big})` : ''}`));
  if (dia && dia.resumo) L.push('', `💡 ${dia.resumo}`);
  L.push('', 'Lê todas as notícias do dia explicadas de forma simples em dailyalpha.pt (link na bio) 👆', '',
    'Conteúdo educativo. Não é aconselhamento financeiro. Fotos: Pixabay.', '',
    '#dailyalpha #bolsa #investir #financaspessoais #mercados #noticias #literaciafinanceira');
  return L.join('\n');
}

// ---------- Reel (1080x1920): os mesmos slides, na vertical e com as zonas seguras do Instagram ----------
// (em cima ~220 px e em baixo ~380 px ficam tapados pelos botões e pela legenda)
const RCSS = `
*{box-sizing:border-box}html,body{margin:0;width:1080px;height:1920px;overflow:hidden}
body{background:radial-gradient(1300px 1100px at 50% 25%,#13213f 0%,#0a1019 62%);font-family:'Inter',sans-serif;color:#fff;position:relative}
.top{position:absolute;top:150px;left:72px;right:72px;display:flex;align-items:center;justify-content:space-between;z-index:3}
.brand{display:flex;align-items:center;gap:18px;font-size:38px;font-weight:700;letter-spacing:-.5px;text-shadow:0 2px 12px rgba(0,0,0,.5)}.brand b{font-weight:400;color:#c7d2fe}
.logo{width:68px;height:68px;border-radius:18px;display:block}
.pg{font-size:28px;color:#e2e8f0;font-weight:700;text-shadow:0 2px 12px rgba(0,0,0,.6)}
.hero{position:absolute;left:0;right:0;top:0;height:960px;background-size:cover;background-position:center}
.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,16,25,.6) 0%,rgba(10,16,25,.1) 30%,rgba(10,16,25,.55) 68%,#0a1019 100%)}
.ov{position:absolute;left:72px;right:72px;top:560px;z-index:2}
.pill{display:inline-block;font-size:28px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;color:#a5b4fc;background:rgba(10,16,25,.75);padding:12px 24px;border-radius:99px}
.row1{display:flex;align-items:center;gap:24px;margin-top:20px}
.lg{width:96px;height:96px;border-radius:22px;background:#fff;object-fit:contain;padding:8px}
.big{font-family:'Inter Display','Inter',sans-serif;font-size:160px;font-weight:800;letter-spacing:-6px;line-height:1;text-shadow:0 4px 30px rgba(0,0,0,.45)}
.up{color:#22c55e}.dn{color:#ef4444}
.lab{font-size:30px;color:#dbe3f0;font-weight:600;margin-top:10px}
.body2{position:absolute;left:72px;right:72px;top:960px}
h2{font-family:'Inter Display','Inter',sans-serif;font-size:58px;line-height:1.1;font-weight:800;letter-spacing:-1.5px;margin:0 0 24px}
.why{font-size:33px;line-height:1.42;color:#c4cede;border-left:6px solid #6c9bff;padding-left:26px}.why b{color:#fff}
.src{position:absolute;left:72px;right:72px;top:1530px;font-size:24px;color:#6b7a96;font-weight:600}
.grid4{position:absolute;left:0;right:0;top:0;height:760px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr}
.grid4 div{background-size:cover;background-position:center;background-color:#13213f}
.grid4:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,16,25,.65),rgba(10,16,25,.2) 40%,#0a1019)}
.wrap{position:absolute;left:72px;right:72px;top:540px;z-index:2}
.cdate{font-size:34px;color:#6c9bff;font-weight:700;letter-spacing:1px;text-transform:uppercase}
.ch1{font-family:'Inter Display','Inter',sans-serif;font-size:100px;line-height:1.02;font-weight:800;letter-spacing:-3.5px;margin:16px 0 36px}
.row{display:flex;align-items:center;justify-content:space-between;gap:24px;padding:24px 0;border-top:1.5px solid rgba(147,164,195,.18);font-size:36px;font-weight:600}
.row:last-child{border-bottom:1.5px solid rgba(147,164,195,.18)}.row span{flex:1;line-height:1.25}.row b{font-size:40px;font-weight:800;white-space:nowrap}
.lim{position:absolute;left:0;top:1540px;height:1px;width:1px}
.cta{top:420px}.cta h1{font-family:'Inter Display','Inter',sans-serif;font-size:108px;line-height:1.03;font-weight:800;letter-spacing:-4px;margin:30px 0 44px}.cta h1 span{color:#6c9bff}
.cta p{font-size:40px;line-height:1.45;color:#c4cede;margin:0 0 36px}
.btn{display:inline-block;background:#6c9bff;color:#0a1019;font-weight:800;font-size:46px;padding:30px 52px;border-radius:28px;margin-top:20px}
.ic{margin-top:70px;font-size:32px;color:#93a4c3;font-weight:600}
.legal{position:absolute;left:72px;right:72px;top:1500px;font-size:26px;color:#6b7a96}
`;
const curto = t => { t = String(t || ''); if (t.length <= 190) return t; const c = t.slice(0, 190), i = Math.max(c.lastIndexOf('. '), c.lastIndexOf('! '), c.lastIndexOf('? ')); return i > 80 ? c.slice(0, i + 1) : c.replace(/[\s,;:]+\S*$/, '') + '…'; };
const rhead = (right) => `<div class="top"><div class="brand"><img src="${ICON}" class="logo"><span>Daily <b>Alpha</b></span></div><div class="pg">${right || ''}</div></div>`;

export function reelHtml(C, k) {
  const N = C.n; let h = '';
  if (k === 0) {
    h = `<div class="grid4">${C.S.slice(0, 4).map(s => `<div style="background-image:url('${esc(s.img)}')"></div>`).join('')}</div>${rhead('')}` +
      `<div class="wrap"><div class="cdate">${esc(C.data)}</div><div class="ch1">As ${C.S.length} notícias que mexem com a bolsa hoje</div>` +
      C.S.map(s => `<div class="row"><span>${esc(s.tit)}</span>${s.big ? `<b class="${s.up ? 'up' : 'dn'}">${s.big}</b>` : ''}</div>`).join('') + `</div><div class="lim"></div>`;
  } else if (k <= C.S.length) {
    const s = C.S[k - 1], ch = s.data ? 210 : 0;
    h = (s.img ? `<div class="hero" style="background-image:url('${esc(s.img)}')"></div>` : '') + rhead(k + '/' + C.S.length) +
      `<div class="ov"><div><span class="pill">${esc(s.cat)}</span></div>` +
      (s.big ? `<div class="row1">${s.logo ? `<img class="lg" src="${esc(s.logo)}">` : ''}<div class="big ${s.up ? 'up' : 'dn'}">${s.big}</div></div><div class="lab">${esc(s.label)}</div>` : '') + `</div>` +
      `<div class="body2" style="${ch ? '' : 'top:1000px'}">${ch ? `<div style="margin:0 0 20px">${chart(s, 936, ch)}</div>` : ''}<h2>${esc(s.tit)}</h2><div class="why"><b>Porque importa:</b> ${esc(curto(s.why))}</div></div>` +
      `<div class="lim"></div><div class="src">${s.src ? 'Fonte: ' + esc(s.src) + ' · ' : ''}${s.data ? 'preços de fecho · ' : ''}${s.img ? 'foto: Pixabay' : ''}</div>`;
  } else {
    h = rhead('') + `<div class="wrap cta"><div class="cdate">E há mais</div><h1>Todas as notícias, <span>explicadas</span> para quem começa</h1>` +
      `<p>Todas as manhãs, em português simples.</p><div class="btn">dailyalpha.pt</div>` +
      `<div class="ic">Segue @dailyalpha.app para não perderes nada</div></div><div class="legal">Conteúdo educativo. Não é aconselhamento financeiro.</div>`;
  }
  return `<!doctype html><html lang="pt-PT"><head><meta charset="utf-8"><style>${FONTS}${RCSS}</style></head><body>${h}</body></html>`;
}

export function reelCaption(C, dia) {
  const L = [`🎬 As ${C.S.length} notícias que mexem com a bolsa hoje (${C.data}) em menos de 30 segundos 👇`, ''];
  C.S.forEach(s => L.push(`• ${s.tit}${s.big ? ` (${s.big})` : ''}`));
  L.push('', 'Lê tudo explicado de forma simples em dailyalpha.pt (link na bio) 👆', '',
    'Conteúdo educativo. Não é aconselhamento financeiro. Fotos: Pixabay.', '',
    '#dailyalpha #bolsa #investir #financaspessoais #mercados #noticias #reels');
  return L.join('\n');
}
