"""Gera as páginas estáticas do Daily Alpha: uma por dia de notícias e o glossário.

Uso: python3 gerar.py dados.json pasta_de_saida privacidade.html
As ligações entre páginas novas são relativas; "Início" e "Abrir o Daily Alpha" apontam para o site.
"""
import json, os, re, sys, html, math, unicodedata, datetime

SITE = 'https://www.dailyalpha.pt'
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
DIAS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
HUMOR = {'sobe': ('up', 'Sobe', '▲'), 'desce': ('dn', 'Desce', '▼'), 'neutro': ('flat', 'Atenção', '●')}

e = lambda s: html.escape(str(s or ''), quote=True)

# Ícones simples (traço) e cor de cada tema
ICON = {
    'europa': ''.join(f'<circle cx="{12+7*math.cos(i*math.pi/6):.1f}" cy="{12+7*math.sin(i*math.pi/6):.1f}" r="1.3" fill="currentColor" stroke="none"/>' for i in range(12)),
    'portugal': '<rect x="4" y="4" width="16" height="16" rx="2"/><circle cx="12" cy="12" r="4"/><path d="M12 8l4 4-4 4-4-4z"/>',
    'tecnologia': '<rect x="7" y="7" width="10" height="10" rx="1.5"/><path d="M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>',
    'juros': '<path d="M6 18L18 6"/><circle cx="7.5" cy="7.5" r="2.5"/><circle cx="16.5" cy="16.5" r="2.5"/>',
    'energia': '<path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z"/>',
    'moeda': '<path d="M17 6.5A6.5 6.5 0 1 0 17 17.5M5 10h9M5 14h9"/>',
    'ouro': '<path d="M3 19l2.5-5h6L14 19zM10 19l2.5-5h6L21 19zM6.5 13l2.5-5h6l2.5 5"/>',
    'cripto': '<path d="M8 5v14M11 5v2M11 17v2M8 7h6a2.5 2.5 0 0 1 0 5H8h7a2.5 2.5 0 0 1 0 5H8"/>',
    'empresas': '<path d="M4 20V8l6-3v15M10 20V10l10 3v7M3 20h18"/>',
    'economia': '<path d="M4 19h16M6 16v-4M10 16V9M14 16v-6M18 16V6"/>',
    'mercados': '<path d="M3 17l5-5 4 4 8-8M15 8h5v5"/>',
}
COR = {'europa': '#2b59c3', 'portugal': '#0f8a5f', 'tecnologia': '#7c3aed', 'juros': '#c2410c', 'energia': '#b45309',
       'moeda': '#0e7490', 'ouro': '#a16207', 'cripto': '#db6d00', 'empresas': '#1d4ed8', 'economia': '#be185d', 'mercados': '#334155'}


def tema(cat):
    c = unicodedata.normalize('NFD', str(cat or '')).encode('ascii', 'ignore').decode().lower()
    for k in ICON:
        if k in c: return k
    if 'inflac' in c or 'macro' in c: return 'economia'
    if 'petrol' in c: return 'energia'
    if 'bitcoin' in c: return 'cripto'
    return 'mercados'


def icon(cat, size=22):
    return f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[tema(cat)]}</svg>'


def slug(s):
    s = unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def data_longa(iso):
    d = datetime.date.fromisoformat(iso)
    return f'{d.day} de {MESES[d.month - 1]} de {d.year}'


def pct(v):
    v = float(v)
    return ('+' if v > 0 else '−' if v < 0 else '') + f'{abs(v):.2f}'.replace('.', ',') + '%'


def cls(v):
    v = float(v)
    return 'up' if v > 0 else 'dn' if v < 0 else ''


def frases(t):
    """Divide um texto em frases sem partir números como 1,5% ou siglas."""
    return [f.strip() for f in re.split(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ"«])', t or '') if f.strip()]


def sem_prefixo(t):
    return re.sub(r'^O que é que isto significa\?\s*', '', t or '')


CSS = r'''
/* VOICE: claro e confiante, como uma app de notícias para principiantes
   IDEA: o "boletim do dia" da bolsa, que se lê num relance, com o detalhe escondido
   PICTURE: faixa azul-noite com o humor do dia; mercados em mosaico; cartões com ícone e cor por tema
   COLOUR/TYPE: azul-noite e azul da marca, verde e vermelho só para subidas e descidas; Montserrat + Figtree
   LAYOUT: faixa de topo a toda a largura, depois cartões em duas colunas; uma coluna no telemóvel */
:root{--bg:#f4f6fb;--surface:#fff;--ink:#141a2e;--muted:#5c6680;--line:#e2e7f0;--accent:#2563eb;--soft:#eaf0ff;
--up:#0b7a46;--up-soft:#dcf3e6;--dn:#c8323a;--dn-soft:#fbe3e4;--flat:#8a6a00;--flat-soft:#fbf0cf;
--night:#0b1430;--night2:#1d3a8a;--glow:#34d399;--band:radial-gradient(55% 90% at 88% 0%,rgba(37,99,235,.14),transparent 70%),radial-gradient(35% 45% at 6% 55%,rgba(52,211,153,.10),transparent 70%);--pagebg:linear-gradient(180deg,#dde7ff 0%,#e9effd 18%,#eef5f6 45%,#eef6f1 65%,#f2f1fb 85%,#f4f6fb 100%);--bink:#141a2e;--bmuted:#4f5a74;--bkick:#0f8a5f;--glass:rgba(255,255,255,.72);--glassline:rgba(20,26,46,.08);--bchip:rgba(20,26,46,.07);--bglow:none;
--f-d:"Montserrat","Avenir Next",system-ui,sans-serif;--f-b:"Figtree","Segoe UI",system-ui,-apple-system,sans-serif;color-scheme:light}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#080d1b;--surface:#101829;--ink:#e8edf7;--muted:#9aa4bb;--line:#1f2a40;--accent:#7ea4ff;--soft:#16234a;
--up:#4fd18e;--up-soft:#10301f;--dn:#ff7c82;--dn-soft:#3a1619;--flat:#f0c75a;--flat-soft:#342a0c;--night:#060b1a;--night2:#15296a;--band:radial-gradient(120% 140% at 85% 0%,var(--night2) 0%,var(--night) 60%);--bink:#fff;--bmuted:rgba(255,255,255,.8);--bkick:#34d399;--glass:rgba(255,255,255,.07);--glassline:rgba(255,255,255,.14);--bchip:rgba(255,255,255,.12);--bglow:radial-gradient(closest-side,rgba(52,211,153,.22),transparent);--pagebg:none;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#080d1b;--surface:#101829;--ink:#e8edf7;--muted:#9aa4bb;--line:#1f2a40;--accent:#7ea4ff;--soft:#16234a;
--up:#4fd18e;--up-soft:#10301f;--dn:#ff7c82;--dn-soft:#3a1619;--flat:#f0c75a;--flat-soft:#342a0c;--night:#060b1a;--night2:#15296a;--band:radial-gradient(120% 140% at 85% 0%,var(--night2) 0%,var(--night) 60%);--bink:#fff;--bmuted:rgba(255,255,255,.8);--bkick:#34d399;--glass:rgba(255,255,255,.07);--glassline:rgba(255,255,255,.14);--bchip:rgba(255,255,255,.12);--bglow:radial-gradient(closest-side,rgba(52,211,153,.22),transparent);--pagebg:none;color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--pagebg) var(--bg);min-height:100vh;color:var(--ink);font:16px/1.55 var(--f-b);overflow-x:clip}
.wrap{max-width:1040px;margin:0 auto;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
a{color:var(--accent)}
h1,h2,h3{font-family:var(--f-d);letter-spacing:-.02em;text-wrap:balance;margin:0;line-height:1.12}
.top{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.bar{display:flex;align-items:center;gap:16px;padding-block:10px}
.logo{display:flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none}
.mark{width:34px;height:34px;border-radius:10px;border:1px solid var(--line);background:#fff __MARK__ no-repeat 50% 56%/56% auto;flex:none}
.name{font:800 20px/1 var(--f-d);letter-spacing:-.02em}.name span{font-weight:500;color:var(--muted)}
.nav{display:flex;gap:4px;margin-left:8px}.nav a{color:var(--muted);text-decoration:none;font-weight:600;font-size:15px;padding:8px 12px;border-radius:10px}.nav a:hover{background:var(--surface);color:var(--ink)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:40px;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:999px;padding:8px 18px;font-weight:700;font-size:14.5px;text-decoration:none;white-space:nowrap;cursor:pointer}
.btn.pri{background:var(--accent);border-color:var(--accent);color:#fff}
.open{margin-left:auto}
@media (max-width:640px){.nav{display:none}.open{padding:7px 13px;font-size:13.5px}.name{font-size:18px}}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:8px}

.hero{background:var(--band);color:var(--bink);position:relative;overflow:hidden}
.hero::after{content:"";position:absolute;inset:auto -10% -60% 40%;height:120%;background:var(--bglow);pointer-events:none}
.hero .wrap{position:relative;z-index:1;padding-block:clamp(26px,4vw,48px)}
.crumbs{font-size:13.5px;color:var(--bmuted);display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}.crumbs a{color:var(--bink)}
.kicker{display:inline-flex;align-items:center;gap:8px;font-weight:700;font-size:14px;color:var(--bkick)}
.hero h1{font-size:clamp(30px,5.6vw,52px);margin:8px 0 14px;color:var(--bink)}
.hero .lead{font-size:clamp(16.5px,2vw,19px);line-height:1.5;color:var(--bink);opacity:.9;max-width:62ch;margin:0}
.hero-grid{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:clamp(18px,3vw,36px);align-items:center}
@media (max-width:820px){.hero-grid{grid-template-columns:minmax(0,1fr)}}
.mood{background:var(--glass);border:1px solid var(--glassline);border-radius:20px;padding:18px;-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px)}
.mood h2{font-size:15px;font-family:var(--f-b);font-weight:600;color:var(--bmuted);letter-spacing:0}
.mood .big{font:800 30px/1.1 var(--f-d);margin:4px 0 12px}
.meter{display:flex;height:12px;border-radius:99px;overflow:hidden;background:var(--bchip);gap:2px}
.meter i{display:block}.meter .u{background:#34d399}.meter .f{background:#f5c451}.meter .d{background:#ff7c82}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:10px;font-size:13.5px;color:var(--bmuted)}
.legend b{font-weight:700;color:var(--bink)}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
.upd{margin:14px 0 0;font-size:13px;color:var(--bmuted)}

.mk{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:-30px;position:relative;z-index:2}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:12px 14px;display:grid;gap:2px;box-shadow:0 10px 24px -18px rgba(11,20,48,.5)}
.tile span{font-size:13px;color:var(--muted);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile b{font:700 18px/1.25 var(--f-d);font-variant-numeric:tabular-nums;white-space:nowrap;min-height:1.25em}
.tile .chg{font-size:14px}
.chg{display:inline-flex;align-items:center;gap:4px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.tile .chg.up{color:var(--up)}.tile .chg.dn{color:var(--dn)}
.tile b.chg{font-family:var(--f-d)}
.spark{height:4px;border-radius:99px;background:var(--line);position:relative;margin-top:6px;overflow:hidden}
.spark i{position:absolute;top:0;bottom:0}.spark .up{background:var(--up)}.spark .dn{background:var(--dn)}

.sec{margin-top:clamp(28px,4vw,44px)}
.sec>h2{font-size:clamp(22px,3vw,28px);margin-bottom:14px}
.quick{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
.quick a{display:flex;gap:12px;align-items:center;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:14px;text-decoration:none;color:var(--ink);font-weight:700;line-height:1.35}
.quick a:hover{border-color:var(--accent)}
.ic{flex:none;width:40px;height:40px;border-radius:12px;display:grid;place-items:center;color:#fff}

.term{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--soft);border:1px solid color-mix(in srgb,var(--accent) 25%,var(--line));border-radius:20px;padding:18px 20px;text-decoration:none;color:var(--ink)}
.term .ic{width:52px;height:52px;border-radius:16px;background:var(--accent);font:800 22px/1 var(--f-d)}
.term small{display:block;font-weight:700;color:var(--accent);font-size:13.5px}
.term b{display:block;font:800 22px/1.2 var(--f-d);margin:2px 0 4px}
.term p{margin:0;color:var(--muted);font-size:15px}
.term .go{font-weight:700;color:var(--accent);white-space:nowrap}
@media (max-width:600px){.term{grid-template-columns:auto minmax(0,1fr)}.term .go{grid-column:1/-1}}

.filters{display:flex;gap:8px;overflow-x:auto;padding-bottom:4px;margin-bottom:14px;scrollbar-width:none}
.filters::-webkit-scrollbar{display:none}
.chip{flex:none;border:1px solid var(--line);background:var(--surface);color:var(--muted);border-radius:999px;padding:8px 14px;font:600 14px var(--f-b);cursor:pointer;min-height:40px}
.chip[aria-pressed="true"]{background:var(--ink);border-color:var(--ink);color:var(--bg)}
.posts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;align-items:start}
@media (max-width:760px){.posts{grid-template-columns:minmax(0,1fr)}}
.post{background:var(--surface);border:1px solid var(--line);border-radius:20px;overflow:hidden;display:flex;flex-direction:column;scroll-margin-top:80px}
.post .cover{position:relative;display:block;width:100%;aspect-ratio:16/8;max-width:100%;border:0;padding:0;margin:0;cursor:pointer;overflow:hidden}
.post .cover>svg{position:absolute;inset:0;width:100%;height:100%}
.post .cover .tag{position:absolute;left:12px;top:12px;z-index:1;display:inline-flex;align-items:center;gap:6px;background:rgba(6,10,20,.55);color:#fff;border-radius:999px;padding:4px 10px 4px 6px;font-weight:700;font-size:13px;-webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px)}
.post .cover .tag .ic{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:rgba(255,255,255,.18)}
.post .cover .mo{position:absolute;right:12px;top:12px;z-index:1;margin:0;background:#fff;border-radius:999px;padding:4px 10px;font-weight:700;font-size:13px;box-shadow:0 4px 12px rgba(0,0,0,.18)}
.post:target{outline:3px solid var(--accent);outline-offset:3px}
.thumb{flex:none;width:52px;height:52px;border-radius:14px;overflow:hidden;position:relative}
.thumb svg{position:absolute;inset:0;width:100%;height:100%}
.cv-photo{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;filter:saturate(.92) brightness(.9);opacity:0;transition:opacity .35s ease}.cv-photo.on{opacity:1}svg:has(~.cv-photo) .cv-art{display:none}.cv-cred{position:absolute;right:10px;bottom:7px;z-index:1;font-size:10.5px;font-weight:600;color:rgba(255,255,255,.8);text-shadow:0 1px 4px rgba(0,0,0,.7);pointer-events:none}.sv .art{overflow:hidden}.sv .art .cv-cred{top:58px;bottom:auto;right:16px}
.hero-act{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-top:18px}.hero-act .upd{margin:0}
.sv[hidden]{display:none!important}
.sv{position:fixed;inset:0;z-index:50;background:rgba(4,8,16,.82);display:grid;place-items:center;padding:12px}
.sv .sheet{position:relative;width:min(440px,100%);height:min(820px,100%);border-radius:22px;overflow:hidden;background:#0c1524;color:#fff;display:flex;flex-direction:column}
.sv .sheet{--art:30%}.sv .art{position:absolute;inset:0 0 auto 0;height:var(--art)}.sv .art svg{width:100%;height:100%;display:block}
.sv .fade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(12,21,36,.55) 0%,rgba(12,21,36,0) 16%,rgba(12,21,36,0) calc(var(--art) - 9%),#0c1524 var(--art))}@media (max-height:700px){.sv .sheet{--art:24%}}
.sv .bars{position:relative;z-index:2;display:flex;gap:4px;padding:12px 12px 0}.sv .bars span{flex:1;height:3px;border-radius:3px;background:rgba(255,255,255,.3);overflow:hidden}.sv .bars i{display:block;height:100%;width:0;background:#fff}.sv .bars .done i{width:100%}
.sv .stop{position:relative;z-index:2;display:flex;justify-content:space-between;align-items:center;padding:10px 14px;font-weight:700;font-size:14px}
.sv .x{background:rgba(255,255,255,.15);border:0;color:#fff;width:38px;height:38px;border-radius:50%;font-size:18px;cursor:pointer}
.sv .txt{position:absolute;top:var(--art);left:0;right:0;bottom:0;z-index:2;margin:0;align-content:start;padding:14px 22px 74px;display:grid;gap:.65em;overflow:hidden;min-height:0;font-size:var(--sfs,17px)}
.sv .txt h2{font-size:1.42em;color:#fff;line-height:1.12}.sv .txt p{margin:0;color:rgba(255,255,255,.9);font-size:1em;line-height:1.45}
.sv .why{background:rgba(255,255,255,.1);border-radius:14px;padding:.7em .85em;font-size:.88em}.sv .why b{display:block;font-size:13px;color:#a9c1ff;margin-bottom:3px}
.sv .mo{justify-self:start;background:#fff;border-radius:999px;padding:3px 10px;font-size:13px;font-weight:700}
.sv .tap{position:absolute;top:70px;bottom:70px;width:34%;z-index:1;background:transparent;border:0;cursor:pointer}.sv .tap.l{left:0}.sv .tap.r{right:0}
.sv .nav{position:absolute;bottom:20px;left:22px;right:22px;z-index:3;display:flex;justify-content:center}.sv .side{position:absolute;top:50%;transform:translateY(-50%);z-index:4;width:46px;height:46px;border-radius:50%;border:0;background:rgba(255,255,255,.22);color:#fff;font:700 28px/1 var(--f-b);cursor:pointer;display:grid;place-items:center;padding:0 0 3px;-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);box-shadow:0 6px 18px rgba(0,0,0,.25)}.sv .side:hover{background:rgba(255,255,255,.34)}.sv .side:disabled{opacity:0;pointer-events:none}.sv .side.l{left:10px}.sv .side.r{right:10px}.sv .txt{padding-left:64px!important;padding-right:64px!important;padding-bottom:58px!important}@media (max-width:520px){.sv .side{width:34px;height:34px;font-size:22px}.sv .side.l{left:4px}.sv .side.r{right:4px}.sv .txt{padding-left:44px!important;padding-right:44px!important}}
.sv .nav button{background:rgba(255,255,255,.15);border:0;color:#fff;min-width:44px;height:44px;border-radius:999px;font:700 15px var(--f-b);cursor:pointer;padding:0 16px}
.sv .nav a{color:rgba(255,255,255,.75);font-size:13px;flex:1;min-width:0;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.sv .nav button{white-space:nowrap;flex:none}
.post .band{display:flex;align-items:center;gap:10px;padding:12px 16px;color:#fff}
.post .band .ic{width:34px;height:34px;border-radius:10px;background:rgba(255,255,255,.18)}
.post .band>span{font-weight:700;font-size:14px}
.post .band .mo{margin-left:auto;background:#fff;border-radius:999px;padding:3px 10px;font-size:13px;font-weight:700}
.mo.up{color:#0b7a46}.mo.dn{color:#c8323a}.mo.flat{color:#7a5d00}
.post .in{padding:16px 18px;display:flex;flex-direction:column;gap:10px;flex:1}
.post h3{font-size:19px;line-height:1.25}
.post p{margin:0}
.tk{display:flex;flex-wrap:wrap;gap:6px}
.tk span{display:inline-flex;gap:6px;align-items:center;border-radius:999px;padding:3px 10px;font-size:13px;font-weight:700;background:var(--bg);white-space:nowrap}
.tk a{display:inline-flex;gap:6px;align-items:center;border-radius:999px;padding:3px 10px;font-size:13px;font-weight:700;background:var(--bg);white-space:nowrap;text-decoration:none}.tk a.up{background:var(--up-soft);color:var(--up)}.tk a.dn{background:var(--dn-soft);color:var(--dn)}.tk a b{color:var(--ink)}
.tk span.up{background:var(--up-soft);color:var(--up)}.tk span.dn{background:var(--dn-soft);color:var(--dn)}
.tk span b{color:var(--ink)}
details{border-top:1px solid var(--line);padding-top:8px}
details+details{border-top:0;padding-top:0}
summary{cursor:pointer;list-style:none;font-weight:700;color:var(--accent);display:flex;align-items:center;gap:8px;min-height:34px}
summary::-webkit-details-marker{display:none}
summary::after{content:"";width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg) translateY(-2px);transition:transform .2s}
details[open] summary::after{transform:rotate(225deg) translateY(-2px)}
details p{margin:4px 0 6px!important;font-size:15px}
.why p{background:var(--soft);border-radius:12px;padding:10px 12px}
.src{margin-top:auto!important;padding-top:4px;font-size:13px;color:var(--muted)}.src a{color:var(--muted)}
.post[hidden]{display:none}

.pager{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-top:24px}
.cta{margin-top:clamp(32px,5vw,56px);background:radial-gradient(120% 160% at 100% 0%,var(--night2),var(--night) 65%);color:#fff;border-radius:24px;padding:clamp(22px,4vw,36px);display:grid;grid-template-columns:minmax(0,1fr) auto;gap:18px;align-items:center}
.cta h2{font-size:clamp(22px,3vw,28px)}.cta p{margin:6px 0 0;color:rgba(255,255,255,.82)}
.cta ul{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0;padding:0;list-style:none}
.cta li{background:rgba(255,255,255,.1);border-radius:999px;padding:5px 12px;font-size:13.5px;font-weight:600}
.cta .btn{background:var(--glow);border-color:var(--glow);color:#06281b}
@media (max-width:700px){.cta{grid-template-columns:minmax(0,1fr)}.cta .btn{justify-self:start}}
.foot{border-top:1px solid var(--line);margin-top:48px;padding-block:20px 40px;color:var(--muted);font-size:13.5px}.foot p{margin:4px 0}.foot a{color:var(--muted)}

.arch{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.day{display:flex;flex-direction:column;gap:8px;background:var(--surface);border:1px solid var(--line);border-radius:18px;padding:16px;text-decoration:none;color:var(--ink);transition:transform .15s,border-color .15s}
a.day:hover{border-color:var(--accent);transform:translateY(-2px)}
.day .dd{display:flex;align-items:baseline;gap:8px}.day .dd b{font:800 34px/1 var(--f-d)}.day .dd span{color:var(--muted);font-weight:600;font-size:14px}
.day p{margin:0;font-size:15px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.day .more{margin-top:auto;font-weight:700;color:var(--accent);font-size:14px}
.day.soon .more{color:var(--muted);font-weight:600}
.day.hot{border-color:color-mix(in srgb,var(--accent) 45%,var(--line));background:var(--soft)}
.month{font:800 20px var(--f-d);margin:30px 0 12px}
.month:first-child{margin-top:-6px}

.search{position:relative;margin-top:20px;max-width:560px}
.search input{width:100%;font:16px var(--f-b);border:1px solid var(--glassline);background:#fff;color:#141a2e;border-radius:16px;padding:15px 16px 15px 48px;box-shadow:0 12px 30px -16px rgba(11,20,48,.45)}
.search svg{position:absolute;left:16px;top:50%;transform:translateY(-50%);color:#5c6680}
.letters{display:flex;flex-wrap:wrap;gap:6px;margin-top:16px}
.letters a{min-width:38px;height:38px;display:grid;place-items:center;border-radius:10px;background:var(--bchip);color:var(--bink);text-decoration:none;font-weight:700}
.letters a:hover{background:var(--accent);color:#fff}
.today{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:16px;align-items:center;background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:18px 20px;margin-top:-30px;position:relative;z-index:2;box-shadow:0 14px 30px -20px rgba(11,20,48,.55);text-decoration:none;color:var(--ink)}
.today .ic{width:52px;height:52px;border-radius:16px;background:var(--accent);font:800 22px/1 var(--f-d)}
.today small{font-weight:700;color:var(--accent)}.today b{display:block;font:800 22px/1.2 var(--f-d);margin:2px 0}.today p{margin:0;color:var(--muted);font-size:15px}
@media (max-width:600px){.today{grid-template-columns:auto minmax(0,1fr)}.today .btn{grid-column:1/-1;justify-self:start}}
.lt{font:800 26px/1 var(--f-d);color:var(--accent);margin:28px 0 12px;display:flex;align-items:center;gap:12px}
.lt::after{content:"";flex:1;height:1px;background:var(--line)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
.card{display:flex;flex-direction:column;gap:8px;background:var(--surface);border:1px solid var(--line);border-radius:18px;padding:16px;text-decoration:none;color:var(--ink);transition:transform .15s,border-color .15s}
.card:hover{border-color:var(--accent);transform:translateY(-2px)}
.card .av{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;color:#fff;font:800 18px/1 var(--f-d)}
.card b{font:700 17px/1.25 var(--f-d)}.card span{font-size:14.5px;color:var(--muted)}
.card[hidden],.grp[hidden]{display:none}
.empty{display:none;color:var(--muted);margin-top:16px}

.tdef{font:600 clamp(19px,2.6vw,24px)/1.45 var(--f-b);color:var(--bink);max-width:42ch;margin:0}
.facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:-30px;position:relative;z-index:2}
@media (max-width:700px){.facts{grid-template-columns:minmax(0,1fr)}}
.fact{background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:18px;display:flex;gap:14px;box-shadow:0 14px 30px -22px rgba(11,20,48,.55)}
.fact .ic{width:44px;height:44px;border-radius:14px}
.fact h2{font-size:16px;margin-bottom:4px}.fact p{margin:0;font-size:15.5px}
.news{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px;background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:18px;align-items:start}
.cal{width:72px;border-radius:14px;overflow:hidden;text-align:center;border:1px solid var(--line);background:var(--bg)}
.cal span{display:block;background:var(--accent);color:#fff;font-weight:700;font-size:12.5px;padding:3px 0}
.cal b{display:block;font:800 30px/1.3 var(--f-d)}
.news p{margin:0 0 8px;color:var(--muted);font-size:15px}
.news a{font-weight:700}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips a{border:1px solid var(--line);background:var(--surface);border-radius:999px;padding:9px 15px;text-decoration:none;color:var(--ink);font-weight:700;font-size:14.5px}
.chips a:hover{border-color:var(--accent);color:var(--accent)}
.hm-head{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}.hm-head span{font-size:13.5px;color:var(--muted)}
.hm-note{margin:6px 0 12px;color:var(--muted);font-size:15px}
.hm-g{background:var(--surface);border:1px solid var(--line);border-radius:18px;padding:14px;margin-top:10px}
.hm-g h3{font-size:15px;margin-bottom:10px}
.hm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(78px,1fr));gap:6px}
.hm-c{border-radius:10px;padding:8px 6px;text-align:center;display:grid;gap:1px;font-variant-numeric:tabular-nums}
.hm-c b{font:800 13px/1.2 var(--f-d)}.hm-c span{font-size:12.5px;font-weight:700}
.hm .src{margin-top:8px!important}
.ig-link{display:inline-flex;align-items:center;gap:5px;vertical-align:middle}
.ig-badge{flex:none;width:58px;height:58px;border-radius:18px;display:grid;place-items:center;color:#fff;background:radial-gradient(circle at 30% 110%,#fdf497 0%,#fd5949 40%,#d6249f 65%,#285aeb 100%)}
.ig-btn{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:10px 20px;border-radius:999px;color:#fff!important;font-weight:700;font-size:14.5px;text-decoration:none;white-space:nowrap;background:linear-gradient(90deg,#f58529,#dd2a7b 50%,#8134af)}
.cta-act{display:flex;flex-direction:column;gap:10px;align-items:stretch}
@media (max-width:700px){.cta-act{flex-direction:row;flex-wrap:wrap}}
.ig-end{position:absolute;inset:0;display:flex;flex-direction:column;background:radial-gradient(120% 90% at 50% 0%,#3b1a5a 0%,#0c1524 65%);color:#fff;z-index:6}
.ig-end .ig-x{position:absolute;top:22px;right:14px}
.ig-end .ig-mid{margin:auto 0;padding:0 30px;display:grid;justify-items:center;text-align:center;gap:12px}
.ig-end .ig-badge{width:76px;height:76px;border-radius:24px}
.ig-end h2{margin:4px 0 0;font:800 28px/1.15 var(--f-d);color:#fff}.ig-end p{margin:0;color:rgba(255,255,255,.85);font-size:16px;max-width:30ch}
.ig-end .ig-nav{display:flex;justify-content:space-between;padding:16px 18px 20px}
.ig-end .ig-nav button{background:rgba(255,255,255,.15);border:0;color:#fff;height:44px;border-radius:999px;padding:0 18px;font:700 15px var(--f-b);cursor:pointer}
.pf{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:auto;flex-wrap:wrap}.pf .src{margin:0!important}
.sh-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:999px;padding:6px 12px;font:600 13px var(--f-b);cursor:pointer}
.sh-btn:hover{border-color:var(--accent);color:var(--accent)}
.sh-pop{position:absolute;z-index:80;display:grid;min-width:190px;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:0 18px 40px -16px rgba(0,0,0,.4);padding:6px}
.sh-pop a,.sh-pop button{display:block;text-align:left;padding:10px 12px;border-radius:10px;color:var(--ink);text-decoration:none;font:600 14.5px var(--f-b);background:none;border:0;cursor:pointer}
.sh-pop a:hover,.sh-pop button:hover{background:var(--bg)}
.sv .x svg{display:block;margin:auto}
.emp-k[hidden]{display:none!important}
.emp-ks{display:flex;flex-wrap:wrap;gap:12px;margin-top:18px}
.emp-k{background:var(--glass);border:1px solid var(--glassline);border-radius:16px;padding:12px 16px;display:grid;gap:2px;min-width:170px}
.emp-k span{font-size:13px;color:var(--bmuted);font-weight:600}.emp-k b{font:800 24px/1.2 var(--f-d)}.emp-k small{font-size:12.5px;color:var(--bmuted)}
.emp-k b.up,.lv-c.up{color:var(--up)}.emp-k b.dn,.lv-c.dn{color:var(--dn)}
.emp-live .lv-p{font:800 24px/1.2 var(--f-d);color:var(--bink)}.emp-live .lv-c{font-weight:700}.emp-live .lv-t{font-size:12.5px}
.emp-card{background:var(--surface);border:1px solid var(--line);border-radius:20px;padding:16px}
.ec-h{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.ec-h h2{margin:0}.ec-r{display:flex;gap:4px;background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:3px}
.ec-r button{border:0;background:transparent;color:var(--muted);font:700 14px var(--f-b,inherit);padding:8px 14px;border-radius:999px;cursor:pointer;min-height:36px}.ec-r button[aria-pressed=true]{background:var(--ink);color:var(--bg)}
#echart .emp-card{margin-top:12px}.ec-ch{margin:0 0 8px;color:var(--muted)}.ec-ch b.up{color:var(--up)}.ec-ch b.dn{color:var(--dn)}.ec-svg svg{display:block;width:100%;height:220px}
.ec-ax{display:flex;justify-content:space-between;gap:8px;font-size:12.5px;color:var(--muted);margin-top:6px}.ec-k{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin-top:14px}
.ec-k>div{border-top:1px solid var(--line);padding-top:10px;display:grid;gap:2px}.ec-k span{font-size:13px;color:var(--muted)}.ec-k b{font-size:16px}
.emp-card .note{margin:0 0 12px;color:var(--muted);font-size:15px}
.ebars{display:flex;gap:3px;height:120px;align-items:stretch}
.eb{flex:1;display:grid;grid-template-rows:1fr 1fr;min-width:3px}
.eb .tp,.eb .bt{position:relative;display:block}.eb .tp i{position:absolute;bottom:0;left:0;right:0;background:var(--up);border-radius:3px 3px 0 0}
.eb .bt i{position:absolute;top:0;left:0;right:0;background:var(--dn);border-radius:0 0 3px 3px}.eb .bt{border-top:1px solid var(--line)}
.eb-axis{display:flex;justify-content:space-between;font-size:12.5px;color:var(--muted);margin-top:6px}
.en-list{display:grid;gap:8px}
.en-i{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:12px 14px;text-decoration:none;color:var(--ink)}
.en-i:hover{border-color:var(--accent)}.en-d{font-size:13px;font-weight:700;color:var(--accent);white-space:nowrap}.en-i b{font-weight:700;line-height:1.3}.en-c{font-size:12.5px;color:var(--muted)}
@media (max-width:560px){.en-i{grid-template-columns:minmax(0,1fr)}}
.emp-tools{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
.emp-t{display:grid;gap:4px;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:14px;text-decoration:none;color:var(--ink)}.emp-t:hover{border-color:var(--accent)}
.emp-t b{font:700 16px var(--f-d)}.emp-t span{font-size:14px;color:var(--muted)}
.emp-sym{font:800 12px var(--f-d);letter-spacing:.06em;color:var(--accent)}
.card .chg{font-size:14px}.card .chg.up{color:var(--up)}.card .chg.dn{color:var(--dn)}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
'''


ILUSTRA = "  /* ---------- Ilustrações ---------- */\n  function seedOf(s){var h=2166136261;s=String(s);for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}\n  function rng(seed){return function(){seed|=0;seed=seed+0x6D2B79F5|0;var t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}\n  var THEMES={\n    economia:{bg:['#3a2306','#8a560f'],fg:'#ffd27a',m:'tag'},\n    juros:{bg:['#1b1846','#3f37a8'],fg:'#cfd8ff',m:'bank'},\n    empresas:{bg:['#062a42','#0b6a9a'],fg:'#c3ecff',m:'city'},\n    europa:{bg:['#081a44','#1f4fd0'],fg:'#ffe14d',m:'stars'},\n    portugal:{bg:['#0a2858','#1f5fb0'],fg:'#ffffff',m:'tiles'},\n    energia:{bg:['#2a1105','#a8400f'],fg:'#ffc08a',m:'oil'},\n    tecnologia:{bg:['#032c2b','#0f7d73'],fg:'#a5f5e6',m:'chip'},\n    ouro:{bg:['#2a1f04','#8f5a0c'],fg:'#ffe08a',m:'gold'},\n    cripto:{bg:['#2a1503','#a8520a'],fg:'#ffd9a3',m:'btc'},\n    mercados:{bg:['#0f172a','#334155'],fg:'#e2e8f0',m:'chart'}\n  };\n  function themeFor(cat){\n    var c=String(cat||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');\n    var keys=['economia','juros','empresas','europa','portugal','energia','tecnologia','ouro','cripto'];\n    for(var i=0;i<keys.length;i++){if(c.indexOf(keys[i])>=0)return THEMES[keys[i]]}\n    if(/inflac|macro|emprego/.test(c))return THEMES.economia;\n    if(/banco|fed|bce|obriga/.test(c))return THEMES.juros;\n    if(/petrol|gas|commod/.test(c))return THEMES.energia;\n    if(/chip|ia|tech/.test(c))return THEMES.tecnologia;\n    if(/bitcoin|cripto|crypto/.test(c))return THEMES.cripto;if(/metais/.test(c))return THEMES.ouro;\n    return THEMES.mercados;\n  }\n  function star(cx,cy,r){var p=[];for(var i=0;i<10;i++){var a=Math.PI/2+i*Math.PI/5,rr=i%2?r*.42:r;p.push((cx+Math.cos(a)*rr).toFixed(1)+','+(cy-Math.sin(a)*rr).toFixed(1))}return '<polygon points=\"'+p.join(' ')+'\"/>'}\n  function motif(t,R,fg,bg){\n    var s='';\n    switch(t.m){\n      case 'tag':\n        s+='<polyline points=\"96,172 150,142 188,154 262,96\" fill=\"none\" stroke=\"'+fg+'\" stroke-width=\"7\" stroke-linecap=\"round\" stroke-linejoin=\"round\" opacity=\".55\"/><polygon points=\"262,96 236,98 258,118\" fill=\"'+fg+'\" opacity=\".55\"/>';\n        s+='<g transform=\"rotate(-14 210 100)\"><path d=\"M150 66 h92 l38 34 l-38 34 h-92 a10 10 0 0 1 -10 -10 v-48 a10 10 0 0 1 10 -10z\" fill=\"'+fg+'\"/><circle cx=\"246\" cy=\"100\" r=\"8\" fill=\"'+bg+'\"/><text x=\"190\" y=\"116\" text-anchor=\"middle\" font-family=\"Bricolage Grotesque,system-ui,sans-serif\" font-weight=\"800\" font-size=\"46\" fill=\"'+bg+'\">€</text></g>';\n        break;\n      case 'bank':\n        s+='<g fill=\"'+fg+'\"><polygon points=\"118,88 200,46 282,88\"/><rect x=\"122\" y=\"90\" width=\"156\" height=\"9\" rx=\"2\"/>';\n        for(var i=0;i<5;i++)s+='<rect x=\"'+(132+i*28)+'\" y=\"104\" width=\"16\" height=\"54\" rx=\"3\"/>';\n        s+='<rect x=\"114\" y=\"160\" width=\"172\" height=\"11\" rx=\"2\"/></g><text x=\"314\" y=\"96\" text-anchor=\"middle\" font-family=\"Bricolage Grotesque,system-ui,sans-serif\" font-weight=\"800\" font-size=\"64\" fill=\"'+fg+'\" opacity=\".9\">%</text>';\n        break;\n      case 'city':\n        var x=104;\n        while(x<300){var w=22+Math.floor(R()*16),hgt=50+Math.floor(R()*95);s+='<rect x=\"'+x+'\" y=\"'+(172-hgt)+'\" width=\"'+w+'\" height=\"'+hgt+'\" fill=\"'+fg+'\" opacity=\"'+(.75+R()*.25).toFixed(2)+'\" rx=\"2\"/>';\n          for(var wy=172-hgt+8;wy<164;wy+=12)for(var wx=x+5;wx<x+w-6;wx+=8)if(R()>.45)s+='<rect x=\"'+wx+'\" y=\"'+wy+'\" width=\"4\" height=\"6\" fill=\"'+bg+'\" opacity=\".55\"/>';\n          x+=w+5}\n        break;\n      case 'stars':\n        s+='<g fill=\"'+fg+'\">';for(var k=0;k<12;k++){var a=k*Math.PI/6;s+=star(200+Math.cos(a)*62,104+Math.sin(a)*62,11)}s+='</g>';\n        s+='<circle cx=\"200\" cy=\"104\" r=\"30\" fill=\"none\" stroke=\"'+fg+'\" stroke-width=\"3\" opacity=\".35\"/>';\n        break;\n      case 'tiles':\n        for(var r=0;r<2;r++)for(var c=0;c<4;c++){var tx=96+c*54,ty=50+r*54;\n          s+='<g><rect x=\"'+tx+'\" y=\"'+ty+'\" width=\"52\" height=\"52\" fill=\"'+fg+'\"/>'+\n            '<circle cx=\"'+(tx+26)+'\" cy=\"'+(ty+26)+'\" r=\"15\" fill=\"none\" stroke=\"'+bg+'\" stroke-width=\"3\"/>'+\n            '<polygon points=\"'+(tx+26)+','+(ty+16)+' '+(tx+36)+','+(ty+26)+' '+(tx+26)+','+(ty+36)+' '+(tx+16)+','+(ty+26)+'\" fill=\"'+bg+'\"/>'+\n            '<path d=\"M'+tx+' '+(ty+12)+' a12 12 0 0 0 12 -12 M'+(tx+40)+' '+ty+' a12 12 0 0 0 12 12 M'+(tx+52)+' '+(ty+40)+' a12 12 0 0 0 -12 12 M'+(tx+12)+' '+(ty+52)+' a12 12 0 0 0 -12 -12\" fill=\"none\" stroke=\"'+bg+'\" stroke-width=\"3\"/></g>'}\n        break;\n      case 'oil':\n        s+='<path d=\"M170 42 C170 42 128 98 128 126 a42 42 0 0 0 84 0 C212 98 170 42 170 42z\" fill=\"'+fg+'\"/><path d=\"M150 128 a20 20 0 0 0 20 20\" fill=\"none\" stroke=\"'+bg+'\" stroke-width=\"5\" stroke-linecap=\"round\" opacity=\".6\"/>';\n        s+='<g><rect x=\"236\" y=\"74\" width=\"62\" height=\"92\" rx=\"10\" fill=\"'+fg+'\" opacity=\".85\"/><rect x=\"236\" y=\"96\" width=\"62\" height=\"6\" fill=\"'+bg+'\" opacity=\".5\"/><rect x=\"236\" y=\"138\" width=\"62\" height=\"6\" fill=\"'+bg+'\" opacity=\".5\"/><ellipse cx=\"267\" cy=\"76\" rx=\"31\" ry=\"7\" fill=\"'+fg+'\"/></g>';\n        break;\n      case 'chip':\n        s+='<g stroke=\"'+fg+'\" stroke-width=\"3\" opacity=\".5\"><path d=\"M60 104 H140 M260 104 H340 M200 20 V44 M200 164 V200 M90 60 H140 V80 M310 150 H260 V128\"/></g>';\n        s+='<rect x=\"146\" y=\"50\" width=\"108\" height=\"108\" rx=\"12\" fill=\"'+fg+'\"/><rect x=\"170\" y=\"74\" width=\"60\" height=\"60\" rx=\"6\" fill=\"'+bg+'\"/>';\n        for(var p=0;p<6;p++){var o=60+p*17;s+='<rect x=\"'+(146+12+p*17)+'\" y=\"40\" width=\"7\" height=\"10\" fill=\"'+fg+'\"/><rect x=\"'+(146+12+p*17)+'\" y=\"158\" width=\"7\" height=\"10\" fill=\"'+fg+'\"/><rect x=\"136\" y=\"'+o+'\" width=\"10\" height=\"7\" fill=\"'+fg+'\"/><rect x=\"254\" y=\"'+o+'\" width=\"10\" height=\"7\" fill=\"'+fg+'\"/>'}\n        s+='<text x=\"200\" y=\"112\" text-anchor=\"middle\" font-family=\"JetBrains Mono,monospace\" font-weight=\"700\" font-size=\"17\" fill=\"'+fg+'\">AI</text>';\n        break;\n      case 'gold':\n        s+='<g fill=\"'+fg+'\"><polygon points=\"110,172 124,140 192,140 206,172\"/><polygon points=\"212,172 226,140 294,140 308,172\" opacity=\".9\"/><polygon points=\"160,136 174,104 242,104 256,136\" opacity=\".95\"/></g>';\n        s+='<g fill=\"'+bg+'\" opacity=\".25\"><rect x=\"130\" y=\"150\" width=\"56\" height=\"5\"/><rect x=\"232\" y=\"150\" width=\"56\" height=\"5\"/><rect x=\"180\" y=\"114\" width=\"56\" height=\"5\"/></g>';\n        break;\n      case 'btc':\n        s+='<ellipse cx=\"204\" cy=\"172\" rx=\"58\" ry=\"9\" fill=\"#000\" opacity=\".22\"/>';\n        s+='<circle cx=\"200\" cy=\"106\" r=\"62\" fill=\"#c76a06\"/><circle cx=\"200\" cy=\"100\" r=\"62\" fill=\"#f7931a\"/>';\n        s+='<circle cx=\"200\" cy=\"100\" r=\"50\" fill=\"none\" stroke=\"#fff\" stroke-opacity=\".35\" stroke-width=\"3\"/>';\n        s+='<path d=\"M162 70a50 50 0 0 1 60-14\" fill=\"none\" stroke=\"#fff\" stroke-opacity=\".55\" stroke-width=\"5\" stroke-linecap=\"round\"/>';\n        s+='<text x=\"200\" y=\"125\" text-anchor=\"middle\" font-family=\"Figtree,system-ui,sans-serif\" font-weight=\"800\" font-size=\"72\" fill=\"#fff\" transform=\"rotate(12 200 100)\">₿</text>';\n        break;\n      default:\n        var pts=[],y=150;for(var q=0;q<=10;q++){y+=(R()-.62)*26;y=Math.max(50,Math.min(165,y));pts.push((90+q*22)+','+y.toFixed(0))}\n        s+='<polygon points=\"90,175 '+pts.join(' ')+' 310,175\" fill=\"'+fg+'\" opacity=\".18\"/><polyline points=\"'+pts.join(' ')+'\" fill=\"none\" stroke=\"'+fg+'\" stroke-width=\"6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>';\n    }\n    return s;\n  }\n  function cover(p,uid,crop){\n    var t=themeFor(p.cat),R=rng(seedOf((p.titulo||'')+uid)),id='g'+uid;\n    var trend=p.humor==='sobe'?-1:p.humor==='desce'?1:0;\n    var vb=crop?'100 4 200 200':'0 0 400 225';\n    var s='<svg viewBox=\"'+vb+'\" preserveAspectRatio=\"xMidYMid slice\" aria-hidden=\"true\" xmlns=\"http://www.w3.org/2000/svg\">'+\n      '<defs><linearGradient id=\"'+id+'\" x1=\"0\" y1=\"0\" x2=\"1\" y2=\"1\"><stop offset=\"0\" stop-color=\"'+t.bg[0]+'\"/><stop offset=\"1\" stop-color=\"'+t.bg[1]+'\"/></linearGradient>'+\n      '<radialGradient id=\"'+id+'r\" cx=\".7\" cy=\".3\" r=\".6\"><stop offset=\"0\" stop-color=\"#fff\" stop-opacity=\".18\"/><stop offset=\"1\" stop-color=\"#fff\" stop-opacity=\"0\"/></radialGradient></defs>'+\n      '<rect width=\"400\" height=\"225\" fill=\"url(#'+id+')\"/><rect width=\"400\" height=\"225\" fill=\"url(#'+id+'r)\"/>';\n    s+='<g class=\"cv-art\">';\n    s+='<g stroke=\"#fff\" stroke-opacity=\".07\" stroke-width=\"1\">';for(var gx=25;gx<400;gx+=25)s+='<line x1=\"'+gx+'\" y1=\"0\" x2=\"'+gx+'\" y2=\"225\"/>';for(var gy=25;gy<225;gy+=25)s+='<line x1=\"0\" y1=\"'+gy+'\" x2=\"400\" y2=\"'+gy+'\"/>';s+='</g>';\n    var base=196,prev=base;s+='<g opacity=\".42\">';\n    for(var i=0;i<20;i++){var open=prev,close=open+trend*3.2+(R()-.5)*14;close=Math.max(160,Math.min(214,close));var hi=Math.min(open,close)-3-R()*6,lo=Math.max(open,close)+3+R()*6,up=close<open,col=up?'#4ade80':'#f87171',x=10+i*19.5;\n      s+='<line x1=\"'+(x+4)+'\" y1=\"'+hi.toFixed(1)+'\" x2=\"'+(x+4)+'\" y2=\"'+lo.toFixed(1)+'\" stroke=\"'+col+'\" stroke-width=\"1.5\"/><rect x=\"'+x+'\" y=\"'+Math.min(open,close).toFixed(1)+'\" width=\"8\" height=\"'+Math.max(2,Math.abs(close-open)).toFixed(1)+'\" fill=\"'+col+'\" rx=\"1\"/>';prev=close}\n    s+='</g>'+motif(t,R,t.fg,t.bg[0])+'</g></svg>';\n    if(p.foto&&p.foto.url&&/^https:\\/\\/[a-z0-9]+\\.supabase\\.co\\/storage\\/v1\\/object\\/public\\/news-img\\//.test(p.foto.url)){var fs=String(crop&&p.foto.thumb?p.foto.thumb:p.foto.url).replace(/\"/g,'');s+='<img class=\"cv-photo\" src=\"'+fs+'\" alt=\"\" '+(/^s/.test(uid)?'':'loading=\"lazy\" ')+'decoding=\"async\" onload=\"this.classList.add(\\'on\\')\" onerror=\"this.remove()\">'+(crop?'':'<span class=\"cv-cred\">Foto: Pixabay</span>')}\n    return s;\n  }"
STORIES_JS = r'''
{const P=JSON.parse(document.getElementById("posts").textContent),$=s=>document.querySelector(s);
const esc=s=>String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pct=v=>(v>0?"+":v<0?"−":"")+Math.abs(v).toFixed(2).replace(".",",")+"%";
const X=JSON.parse(document.getElementById("txt").textContent);const MO={sobe:["#0b7a46","▲ "+X.up],desce:["#c8323a","▼ "+X.down],neutro:["#7a5d00","● "+X.flat]};
try{document.querySelectorAll(".post .cover").forEach(el=>{const p=P[+el.dataset.i];el.insertAdjacentHTML("afterbegin",cover(p,"c"+el.dataset.i))});
document.querySelectorAll(".thumb").forEach(el=>{const p=P[+el.dataset.i];el.innerHTML=cover(p,"t"+el.dataset.i,true)})}catch(e){}
const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;let i=0,t0=0,acc=0,paused=false,raf=0,last=null;const DUR=9000;
function show(){cancelAnimationFrame(raf);const p=P[i],m=MO[p.humor]||MO.neutro,f=p.fonte||{};
 $("#sheet").innerHTML='<div class="art">'+cover(p,"s"+i)+'</div><div class="fade"></div><div class="bars">'+P.map((_,k)=>'<span class="'+(k<i?"done":"")+'"><i></i></span>').join("")+'</div>'+
 '<div class="stop"><span>'+esc(p.catL||p.cat)+' · '+(i+1)+' '+X.of+' '+P.length+'</span><span style="display:flex;gap:8px"><button class="x" data-sh="'+i+'" aria-label="'+X.share+'">'+X.shIcon+'</button><button class="x" data-close aria-label="'+X.close+'">✕</button></span></div>'+
 '<button class="tap l" data-prev aria-label="'+X.prev+'"></button><button class="tap r" data-next aria-label="'+X.next+'"></button>'+
 '<div class="txt"><span class="mo" style="color:'+m[0]+'">'+m[1]+'</span><h2>'+esc(p.titulo)+'</h2><p>'+esc(p.texto)+'</p>'+
 '<div class="why"><b>'+X.why+'</b>'+esc(String(p.explica||"").replace(/^(O que é que isto significa|What does this mean)\?\s*/,""))+'</div></div>'+
 '<button class="side l" data-prev aria-label="'+X.prevN+'"'+(i===0?' disabled':'')+'>‹</button><button class="side r" data-next aria-label="'+(i<P.length-1?X.nextN:X.close)+'">›</button>'+
 '<div class="nav">'+(f.url?'<a href="'+esc(f.url)+'" target="_blank" rel="noopener nofollow">'+X.src+' '+esc(f.nome)+' ↗</a>':'')+'</div>';
 const tx=document.querySelector("#sheet .txt");let fs=17;tx.style.setProperty("--sfs",fs+"px");while(tx.scrollHeight>tx.clientHeight+1&&fs>11.5){fs-=.5;tx.style.setProperty("--sfs",fs+"px")}
 const bar=document.querySelectorAll("#sheet .bars i")[i];acc=0;paused=false;
 if(reduce){bar.style.width="100%";return}t0=performance.now();
 const tick=n=>{if(!paused){const e=acc+(n-t0);bar.style.width=Math.min(100,e/DUR*100)+"%";if(e>=DUR){next();return}}raf=requestAnimationFrame(tick)};raf=requestAnimationFrame(tick)}
function open(k){E=0;i=k||0;last=document.activeElement;$("#sv").hidden=false;document.body.style.overflow="hidden";if(window.__daSG&&i>=3){i=2;E=1;end()}else show();setTimeout(()=>{const x=$("#sheet .x");x&&x.focus()},30)}
function close(){cancelAnimationFrame(raf);$("#sv").hidden=true;document.body.style.overflow="";if(last)last.focus()}
let E=0;function next(){if(E){close();return}if(i<(window.__daSG?3:P.length)-1){i++;show()}else{E=1;cancelAnimationFrame(raf);end()}}function prev(){if(E){E=0;show();return}if(i>0)i--;show()}
function end(){if(window.__daSG){$("#sheet").innerHTML=window.__daSG(P.length,X);return}$("#sheet").innerHTML='<div class="ig-end"><div class="bars">'+P.map(()=>'<span class="done"><i></i></span>').join("")+'</div><button class="x ig-x" data-close aria-label="'+X.close+'">✕</button><div class="ig-mid"><span class="ig-badge">'+X.igIcon+'</span><h2>'+X.igT+'</h2><p>'+X.igP+'</p><a class="ig-btn" href="https://www.instagram.com/dailyalpha.app/" target="_blank" rel="noopener">'+X.igS+' '+X.igB+'</a></div><div class="ig-nav"><button data-prev>‹ '+X.back+'</button><button data-close>'+X.close+'</button></div></div>'}
document.addEventListener("click",e=>{const t=e.target.closest("[data-story],[data-close],[data-next],[data-prev]");if(!t){if(e.target.id==="sv")close();return}
 if(t.hasAttribute("data-close"))close();else if(t.hasAttribute("data-next"))next();else if(t.hasAttribute("data-prev"))prev();else open(+t.dataset.story)});
document.addEventListener("keydown",e=>{if($("#sv").hidden)return;if(e.key==="Escape")close();else if(e.key==="ArrowRight")next();else if(e.key==="ArrowLeft")prev()});
$("#sv").addEventListener("pointerdown",e=>{if(!e.target.closest("button,a")&&!paused){acc+=performance.now()-t0;paused=true}});
$("#sv").addEventListener("pointerup",()=>{if(paused){t0=performance.now();paused=false}});

document.addEventListener("click",e=>{const b=e.target.closest("[data-sh]");if(!b){const p=document.getElementById("sh-pop");if(p&&!e.target.closest("#sh-pop"))p.remove();return}e.preventDefault();e.stopPropagation();
 const k=+b.dataset.sh,p=P[k],url=X.url+"#n"+(k+1),text=p.titulo+" — Daily Alpha";
 if(navigator.share&&matchMedia("(pointer:coarse)").matches){navigator.share({title:p.titulo,text:text,url:url}).catch(()=>{});return}
 let o=document.getElementById("sh-pop");if(o)o.remove();o=document.createElement("div");o.id="sh-pop";o.className="sh-pop";const en=encodeURIComponent;
 o.innerHTML='<a target="_blank" rel="noopener" href="https://wa.me/?text='+en(text+" "+url)+'">WhatsApp</a><a target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?text='+en(text)+'&url='+en(url)+'">X</a><a target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u='+en(url)+'">Facebook</a><a target="_blank" rel="noopener" href="https://www.linkedin.com/sharing/share-offsite/?url='+en(url)+'">LinkedIn</a><button type="button">'+X.copy+'</button>';
 document.body.appendChild(o);const r=b.getBoundingClientRect(),w=o.offsetWidth;o.style.top=(scrollY+r.bottom+6)+"px";o.style.left=Math.max(8,Math.min(innerWidth-w-8,r.right-w))+"px";
 o.querySelector("button").onclick=function(){(navigator.clipboard?navigator.clipboard.writeText(url):Promise.reject()).then(()=>{this.textContent=X.copied;setTimeout(()=>o.remove(),900)},()=>prompt(X.copy,url))}},true);
}
'''


MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
DAYS_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
CAT_EN = {'Tudo': 'All', 'Tecnologia': 'Technology', 'Portugal': 'Portugal', 'Economia': 'Economy', 'Energia': 'Energy', 'Europa': 'Europe', 'Juros': 'Interest rates',
          'Empresas': 'Companies', 'Moeda': 'Currencies', 'Cripto': 'Crypto', 'Ouro': 'Gold', 'Mercados': 'Markets', 'Resultados': 'Earnings'}
TERMOS = {k: v for k, v in {"_nota": "Chave = termo em português como está nos dados. pt = como aparece na versão portuguesa (inglês + explicação). en = nome na versão inglesa. def_en = definição em inglês (só quando os dados ainda não a têm).", "Rendibilidade das obrigações": {"pt": "Bond yield (rendibilidade das obrigações)", "en": "Bond yield"}, "Preços no produtor": {"pt": "PPI (preços no produtor)", "en": "Producer prices (PPI)"}, "Rotação setorial": {"pt": "Sector rotation (rotação setorial)", "en": "Sector rotation"}, "Índice do medo (VIX)": {"pt": "VIX (índice do medo)", "en": "Fear index (VIX)"}, "Época de resultados": {"pt": "Earnings season (época de resultados)", "en": "Earnings season"}, "Prémio de risco da dívida": {"pt": "Spread da dívida (prémio de risco)", "en": "Sovereign spread"}, "Prémio de risco geopolítico": {"pt": "Geopolitical risk premium (prémio de risco geopolítico)", "en": "Geopolitical risk premium"}, "Negociação fora de horas": {"pt": "After-hours trading (negociação fora de horas)", "en": "After-hours trading"}, "Ações sem direito de voto": {"pt": "Non-voting shares (ações sem direito de voto)", "en": "Non-voting shares"}, "Fluxo de caixa livre": {"pt": "Free cash flow (fluxo de caixa livre)", "en": "Free cash flow"}, "Perspetiva negativa": {"pt": "Negative outlook (perspetiva negativa)", "en": "Negative outlook"}, "Liquidação forçada": {"pt": "Forced liquidation (liquidação forçada)", "en": "Forced liquidation"}, "Fusão": {"pt": "Merger (fusão)", "en": "Merger"}, "Entrada em bolsa (IPO)": {"pt": "IPO (entrada em bolsa)", "en": "Initial public offering (IPO)"}, "Taxa diretora": {"pt": "Policy rate (taxa diretora)", "en": "Policy rate"}, "Despesas de investimento": {"pt": "Capex (despesas de investimento)", "en": "Capital expenditure (capex)", "def_en": "The money a company spends on things that will last for years, such as factories, machines or data centres. It helps it grow in the future, but today it reduces the cash left over and can weigh on profits."}, "Variação em cadeia": {"pt": "Quarter-on-quarter (variação em cadeia)", "en": "Sequential change (quarter-on-quarter)", "def_en": "Comparing a figure with the period just before it, for example this quarter against last quarter. A year-on-year change, by contrast, compares it with the same period a year earlier."}, "Correção técnica": {"pt": "Correction (correção técnica)", "en": "Correction"}, "Prova de reservas": {"pt": "Proof of reserves (prova de reservas)", "en": "Proof of reserves", "def_en": "A public check that shows whether a crypto platform really holds the assets it owes its customers. It is used to build trust, especially after a hack or a crisis."}, "Contratos de futuros": {"pt": "Futures (contratos de futuros)", "en": "Futures", "def_en": "Agreements to buy or sell an asset, such as a stock index or oil, at a price fixed today for a future date. Because they trade almost 24 hours a day, they hint at how the stock market will open."}, "Margem bruta": {"pt": "Gross margin (margem bruta)", "en": "Gross margin", "def_en": "The share of sales left after paying the direct cost of making the products, such as parts and manufacturing. If the gross margin shrinks, the company earns less on every euro it sells."}, "Governo dividido": {"pt": "Divided government (governo dividido)", "en": "Divided government", "def_en": "When the president's party does not control the legislature. In the US this forces every law to be negotiated, which usually blocks big changes to taxes and public spending."}, "Lucro recorrente": {"pt": "Recurring earnings (lucro recorrente)", "en": "Recurring earnings", "def_en": "The profit that comes from a company's normal business, leaving out one-off gains or losses such as selling a division. It shows whether the company is really earning more from what it does every day."}, "Suspensão automática da negociação": {"pt": "Circuit breaker (suspensão automática da negociação)", "en": "Circuit breaker", "def_en": "A compulsory pause in trading that kicks in when prices fall too fast in a single day. It gives investors time to catch their breath and helps avoid panic selling."}, "Revisão de dados": {"pt": "Data revision (revisão de dados)", "en": "Data revision", "def_en": "When an official body corrects figures it had already published because it has since received more information. Revisions can show the economy was stronger or weaker than first thought."}, "Recompra de ações": {"pt": "Buyback (recompra de ações)", "en": "Share buyback", "def_en": "When a company uses its own cash to buy its own shares on the stock market. Each remaining share then represents a bigger slice of the company, and it is usually seen as a sign that management thinks the shares are cheap."}, "Governo das sociedades": {"pt": "Corporate governance (governo das sociedades)", "en": "Corporate governance", "def_en": "The rules and bodies that keep an eye on who runs a company, such as the board and the auditors. When there are doubts about a leader's conduct, investors get nervous because they fear poorly controlled decisions."}, "Índice de preços no consumidor": {"pt": "CPI (índice de preços no consumidor)", "en": "Consumer price index (CPI)", "def_en": "The indicator that measures how much, on average, the prices of a basket of goods and services bought by households go up. It is the most common way to measure inflation, and central banks watch it when setting interest rates."}, "Leilão de dívida": {"pt": "Bond auction (leilão de dívida)", "en": "Bond auction", "def_en": "The way a government borrows money: it sells bonds to investors, who say what interest they want. If demand is weak, the government has to pay higher interest to sell them."}, "Risco de pessoa-chave": {"pt": "Key-person risk (risco de pessoa-chave)", "en": "Key-person risk", "def_en": "The danger that a company loses value when someone it depends on heavily leaves, such as a founder or chief executive. Investors fear that without that person the strategy and confidence in the company will be shaken."}, "Índice do dólar (DXY)": {"pt": "DXY (índice do dólar)", "en": "Dollar index (DXY)", "def_en": "A measure that compares the value of the US dollar with a basket of other major currencies, such as the euro and the yen. When it rises, the dollar is getting stronger against the others."}, "Capitalização bolsista": {"pt": "Market cap (capitalização bolsista)", "en": "Market cap", "def_en": "A company's total value on the stock market: the price of each share multiplied by the number of shares. If the shares fall, the market cap shrinks, even if the company hasn't lost any cash."}, "Notação de crédito (rating)": {"pt": "Credit rating (notação de crédito)", "en": "Credit rating", "def_en": "A grade given by agencies such as DBRS, Moody's or Fitch that says whether a country or company is in good shape to repay its debts. The better the grade, the cheaper it is to borrow."}, "Excedente de oferta": {"pt": "Supply glut (excedente de oferta)", "en": "Supply glut", "def_en": "When more of a good, such as oil, is produced than the world consumes. When there is a glut, prices tend to fall."}, "Controlos à exportação": {"pt": "Export controls (controlos à exportação)", "en": "Export controls", "def_en": "Rules a government uses to limit or ban the sale of certain products to other countries, often for security reasons. When they tighten, companies selling those products can lose customers and revenue."}, "Carteira de encomendas": {"pt": "Backlog (carteira de encomendas)", "en": "Order backlog", "def_en": "The total value of contracts a company has already won but not yet delivered. It works as guaranteed work for the coming years: the bigger it is, the more predictable future revenue becomes."}, "Média móvel de 200 dias": {"pt": "200-day moving average (média móvel de 200 dias)", "en": "200-day moving average", "def_en": "The average price of a stock or index over the last 200 trading days, roughly a year. Many investors use it as a trend line: trading below it is usually seen as a sign of weakness."}, "Vendedor a descoberto": {"pt": "Short seller (vendedor a descoberto)", "en": "Short seller", "def_en": "An investor who bets on a share falling: they borrow it, sell it and hope to buy it back cheaper to return it, keeping the difference. If the share rises, they lose money."}, "Ativo de refúgio": {"pt": "Safe haven (ativo de refúgio)", "en": "Safe haven", "def_en": "An investment money flees to when markets are scared, such as US Treasury bonds or shares in companies selling everyday essentials. It tends to hold up better (or even rise) when stocks fall."}, "Quotas de produção": {"pt": "Production quotas (quotas de produção)", "en": "Production quotas", "def_en": "The limits on how much oil each country in a group such as OPEC+ commits to produce. By raising or lowering these quotas, the group tries to influence the price of a barrel."}, "Ressalto técnico": {"pt": "Relief rally (ressalto técnico)", "en": "Relief rally", "def_en": "A quick rise in prices right after a sharp fall, often because shares got cheaper and some investors jump in to buy. It doesn't mean the reasons for the fall have gone away."}, "Volatilidade": {"pt": "Volatility (volatilidade)", "en": "Volatility", "def_en": "A measure of how much and how quickly prices go up and down. High volatility means big swings from one day to the next, which brings more risk but also more opportunities."}, "Índice PCE": {"pt": "PCE (índice de preços PCE)", "en": "PCE index", "def_en": "A measure of US inflation that tracks the prices of everything households spend money on. It is the Fed's preferred gauge when deciding whether to raise or cut interest rates."}, "Inflação subjacente": {"pt": "Core inflation (inflação subjacente)", "en": "Core inflation", "def_en": "Inflation without the prices that swing the most, such as energy and food. Central banks watch it closely because it shows the underlying trend in prices better."}, "Mercado em baixa": {"pt": "Bear market (mercado em baixa)", "en": "Bear market", "def_en": "An index is said to enter a bear market when it falls 20% or more from its latest high. It signals lasting pessimism, more serious than a simple 10% correction."}, "Caça às pechinchas": {"pt": "Buy the dip (caça às pechinchas)", "en": "Buying the dip", "def_en": "When investors buy shares after sharp falls because they think they've become cheap. It helps explain quick recoveries after very bad weeks, but it doesn't guarantee the falls are over."}, "Período de silêncio": {"pt": "Blackout period (período de silêncio)", "en": "Blackout period", "def_en": "The days before each central bank meeting when its members stop giving interviews or speeches about interest rates. It stops them from moving markets at the last minute."}, "Recessão técnica": {"pt": "Technical recession (recessão técnica)", "en": "Technical recession", "def_en": "A country is said to be in a technical recession when its economy shrinks for two quarters in a row. It is a warning sign that activity, jobs and company profits may be slowing."}, "Índice PMI": {"pt": "PMI (índice de gestores de compras)", "en": "PMI (purchasing managers' index)", "def_en": "A monthly survey of company purchasing managers that shows whether factory or services activity is growing or shrinking. Above 50 points means growth; below 50, contraction."}, "Aviso de lucros": {"pt": "Profit warning (aviso de lucros)", "en": "Profit warning", "def_en": "When a company warns investors, before publishing its results, that profits will come in well below expectations. It usually sends the shares sharply lower that same day."}, "Obrigação": {"pt": "Bond (obrigação)", "en": "Bond"}, "Juros compostos": {"pt": "Compound interest (juros compostos)", "en": "Compound interest"}, "Diversificação": {"pt": "Diversification (diversificação)", "en": "Diversification"}, "Liquidez": {"pt": "Liquidity (liquidez)", "en": "Liquidity"}, "Rácio preço/lucro": {"pt": "P/E (rácio preço/lucro)", "en": "Price-to-earnings ratio (P/E)"}, "Lucro por ação": {"pt": "EPS (lucro por ação)", "en": "Earnings per share (EPS)"}, "Previsões": {"pt": "Guidance (previsões da empresa)", "en": "Guidance"}, "Mais-valia": {"pt": "Capital gain (mais-valia)", "en": "Capital gain"}, "Corretora": {"pt": "Broker (corretora)", "en": "Broker"}, "Ordem de mercado": {"pt": "Market order (ordem de mercado)", "en": "Market order"}, "Ordem limitada": {"pt": "Limit order (ordem limitada)", "en": "Limit order"}, "Mercado em alta": {"pt": "Bull market (mercado em alta)", "en": "Bull market"}, "Correção": {"pt": "Correction (correção)", "en": "Correction"}, "Data ex-dividendo": {"pt": "Ex-dividend date (data ex-dividendo)", "en": "Ex-dividend date"}, "Média móvel": {"pt": "Moving average (média móvel)", "en": "Moving average"}, "Investimento periódico": {"pt": "DCA (investimento periódico)", "en": "Dollar-cost averaging (DCA)"}, "Perfil de risco": {"pt": "Risk profile (perfil de risco)", "en": "Risk profile"}, "Alavancagem": {"pt": "Leverage (alavancagem)", "en": "Leverage"}, "Custos anuais (TER)": {"pt": "TER (custos anuais)", "en": "Total expense ratio (TER)"}, "Ganho por realizar": {"pt": "Unrealised gain (ganho por realizar)", "en": "Unrealised gain"}, "Rendibilidade": {"pt": "Return (rendibilidade)", "en": "Return"}}.items() if not k.startswith('_')}


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '').lower()).encode('ascii', 'ignore').decode()
    return re.sub(r'\(.*?\)', '', s).strip()


TERMOS_N = {_norm(k): v for k, v in TERMOS.items()}


def termo_pt(p):
    """Nome do termo na versão portuguesa: inglês com a explicação entre parênteses."""
    x = TERMOS_N.get(_norm(p))
    return x['pt'] if x and x.get('pt') else p


def termo_en(p, pe=None, de=None):
    x = TERMOS_N.get(_norm(p)) or {}
    return (pe or x.get('en')), (de or x.get('def_en'))


class Lang:
    def __init__(self, code):
        self.code = code
        en = code == 'en'
        self.en = en
        self.html_lang = 'en' if en else 'pt-PT'
        self.root = '/en/' if en else '/'
        self.news = 'news' if en else 'noticias'
        self.glos = 'glossary' if en else 'glossario'
        self.app = f'{SITE}/?lang=en' if en else f'{SITE}/'

    def t(self, pt, en):
        return en if self.en else pt

    def cat(self, c):
        return CAT_EN.get(c, c) if self.en else c

    def pct(self, v):
        v = float(v)
        s = f'{abs(v):.2f}'
        return ('+' if v > 0 else '−' if v < 0 else '') + (s if self.en else s.replace('.', ',')) + '%'

    def data_longa(self, iso):
        d = datetime.date.fromisoformat(iso)
        return f'{d.day} {MONTHS[d.month - 1]} {d.year}' if self.en else data_longa(iso)

    def dia_mes(self, iso):
        d = datetime.date.fromisoformat(iso)
        return f'{d.day} {MONTHS[d.month - 1]}' if self.en else f'{d.day} de {MESES[d.month - 1]}'

    def dia_semana(self, iso):
        d = datetime.date.fromisoformat(iso)
        return DAYS_EN[d.weekday()] if self.en else DIAS[d.weekday()]

    def mes(self, m):
        return MONTHS[m - 1] if self.en else MESES[m - 1]


def mk_en(n):
    n = str(n or '')
    n = re.sub(r'^Futuros (.+)$', r'\1 futures', n)
    for a, b in [('Petróleo Brent', 'Brent crude'), ('Gigantes dos EUA', 'US giants'), ('(semana)', '(week)'), ('(sexta)', '(Friday)'), ('(Lisboa)', '(Lisbon)'), ('Euro / Dólar', 'Euro / Dollar')]:
        n = n.replace(a, b)
    return re.sub(r'^Ouro\b', 'Gold', n)


def dt_en(s):
    W = {'segunda-feira': 'Monday', 'terça-feira': 'Tuesday', 'quarta-feira': 'Wednesday', 'quinta-feira': 'Thursday', 'sexta-feira': 'Friday', 'sábado': 'Saturday', 'domingo': 'Sunday'}
    M = {'jan': 'Jan', 'fev': 'Feb', 'mar': 'Mar', 'abr': 'Apr', 'mai': 'May', 'jun': 'Jun', 'jul': 'Jul', 'ago': 'Aug', 'set': 'Sep', 'out': 'Oct', 'nov': 'Nov', 'dez': 'Dec'}
    s = re.sub(r'\b(segunda-feira|terça-feira|quarta-feira|quinta-feira|sexta-feira|sábado|domingo)\b', lambda m: W[m.group(1)], str(s or ''))
    s = re.sub(r'\b(\d{1,2}) (jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\b', lambda m: m.group(1) + ' ' + M[m.group(2)], s)
    return s.replace('(Lisboa)', '(Lisbon)')


def dia_en(dia):
    """Versão inglesa de um dia de notícias, ou None se o dia ainda não tiver tradução."""
    en = dia.get('en') or {}
    if not en.get('posts') or not en.get('resumo'):
        return None
    d = json.loads(json.dumps(dia))
    d['resumo'] = en['resumo']
    if en.get('termo'): d['termo'] = en['termo']
    for p, x in zip(d['posts'], en['posts']):
        for k in ('titulo', 'texto', 'explica'):
            if x.get(k): p[k] = x[k]
    for m in d.get('mercados', []):
        m['nome'] = mk_en(m['nome'])
        m['valor'] = re.sub(r'[.,]', lambda x: ',' if x.group(0) == '.' else '.', str(m.get('valor', '')))
    d['atualizado'] = dt_en(d.get('atualizado', ''))
    return d


SH_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/></svg>'
IG_URL = 'https://www.instagram.com/dailyalpha.app/'
IG_SVG = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>'
IG_BIG = '<svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>'


SIDE_IC = {'news': '<path d="M4 5h13v14H6a2 2 0 0 1-2-2z"/><path d="M17 9h3v8a2 2 0 0 1-2 2"/><path d="M8 9h5M8 13h5"/>',
    'pf': '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    'sr': '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
    'sim': '<rect x="5" y="3" width="14" height="18" rx="2.5"/><path d="M8.5 7.5h7M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 16h.01M12 16h.01M15.5 16h.01"/>',
    'ap': '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11v5c3 2 9 2 12 0v-5"/>',
    'arq': '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M3 9h18M8 2v4M16 2v4"/>',
    'acoes': '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    'corr': '<path d="M3 21h18M5 21V10M19 21V10M9 21v-7M15 21v-7M2 10l10-6 10 6z"/>',
    'glos': '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5V21h16"/>'}


def side_ic(k):
    return f'<svg class="sd-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{SIDE_IC[k]}</svg>'


SIDE_CSS = r"""
.sd-tabs,.sd-sec,.sd-h{display:none}
.sd-ic{width:20px;height:20px;flex:none}
@media (min-width:1100px){
  body{padding-left:256px}
  .top{position:fixed;top:0;left:0;bottom:0;width:256px;z-index:30;border-bottom:0;border-right:1px solid var(--line);overflow-y:auto;
    background:color-mix(in srgb,var(--surface) 94%,transparent)}
  .top .bar{display:flex;flex-direction:column;align-items:stretch;gap:6px;max-width:none;margin:0;padding:20px 14px 16px;min-height:100%}
  .top .logo{padding:0 8px 8px}
  .top .open{margin:0 4px 12px!important;min-height:44px}
  .top .nav{display:none}
  .sd-tabs,.sd-sec{display:flex;flex-direction:column;gap:4px}
  .sd-tabs a,.sd-sec a{display:flex;align-items:center;gap:12px;min-height:46px;padding:0 14px;border-radius:12px;color:var(--ink);text-decoration:none;font-weight:600;font-size:15.5px;opacity:.85}
  .sd-tabs a:hover,.sd-sec a:hover{background:var(--soft);opacity:1}
  .sd-sec a[aria-current]{background:var(--soft);color:var(--accent);opacity:1}
  .sd-h{display:block;margin:14px 14px 4px;font:700 12px/1 var(--f-b);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
  .top .lang{margin:auto 4px 0!important;align-self:flex-start}
  .top .lang+.open{margin-left:4px}
}
@media (max-width:759px){
  .top{backdrop-filter:none!important;-webkit-backdrop-filter:none!important;background:var(--surface)}
  body{padding-bottom:calc(68px + env(safe-area-inset-bottom,0px))}
  .sd-tabs{position:fixed;left:0;right:0;bottom:0;z-index:40;display:flex;padding:4px 4px calc(6px + env(safe-area-inset-bottom,0px));
    background:color-mix(in srgb,var(--surface) 96%,transparent);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-top:1px solid var(--line)}
  .sd-tabs a{flex:1 1 0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;min-height:56px;padding:4px 0;border-radius:12px;
    color:var(--ink);text-decoration:none;font-weight:600;font-size:11.5px;letter-spacing:-.01em;opacity:.75}
  .sd-tabs a .sd-ic{width:22px;height:22px}
  .sd-tabs a[aria-current]{color:var(--accent);opacity:1}
  .sd-tabs a[aria-current] .sd-ic{background:var(--soft);border-radius:999px;padding:3px 14px;box-sizing:content-box}
  .sd-tabs .sd-l{display:none}
}
@media (min-width:760px){.sd-tabs .sd-s{display:none}}
a,a:hover,a:focus,a:visited,button,u,summary,abbr{text-decoration:none!important}
a:not(.btn):not(.logo):hover{opacity:.78}
@media (max-width:1099px){.top .lang{order:1}.top .open{order:2}.top .bar:has(.lang) .open{margin-left:10px}}
"""


def side_nav(L, rel, canon):
    c = canon or ''
    if '/acoes/' in c or '/stocks/' in c: sec, tab = 'acoes', 'sr'
    elif '/corretoras/' in c: sec, tab = 'corr', 'ap'
    elif '/glossario/' in c or '/glossary/' in c: sec, tab = 'glos', 'ap'
    else: sec, tab = 'arq', 'news'
    base_app = L.app
    def app(h): return base_app + (('#' + h) if h else '')
    tabs = [('news', L.t('Notícias', 'News'), L.t('Notícias', 'News'), app('')),
            ('pf', L.t('Portfólio', 'Portfolio'), L.t('Portfólio', 'Portfolio'), app('portfolio')),
            ('sr', L.t('Pesquisar', 'Search'), L.t('Pesquisar', 'Search'), app('pesquisa')),
            ('sim', L.t('Simuladores', 'Simulators'), L.t('Simular', 'Tools'), app('simuladores')),
            ('ap', L.t('Aprender', 'Learn'), L.t('Aprender', 'Learn'), app('aprender'))]
    cur = lambda k, a: ' aria-current="page"' if k == a else ''
    t = ''.join(f'<a href="{e(u)}"{cur(k, tab)}>{side_ic(k)}<span class="sd-l">{lo}</span><span class="sd-s">{sh}</span></a>' for k, lo, sh, u in tabs)
    secs = [('arq', L.t('Arquivo de notícias', 'News archive'), f'{rel}{L.news}/'),
            ('acoes', L.t('Ações', 'Stocks'), f'{rel}{L.t("acoes", "stocks")}/'),
            ('glos', L.t('Glossário', 'Glossary'), f'{rel}{L.glos}/')]
    if not L.en: secs.append(('corr', 'Corretoras', f'{rel}corretoras/'))
    sc = ''.join(f'<a href="{e(u)}"{cur(k, sec)}>{side_ic(k)}<span>{n}</span></a>' for k, n, u in secs)
    return (f'<nav class="sd-tabs" aria-label="{L.t("Daily Alpha", "Daily Alpha")}">{t}</nav>'
            f'<div class="sd-h">{L.t("Explorar", "Explore")}</div><nav class="sd-sec" aria-label="{L.t("Secções", "Sections")}">{sc}</nav>')


def base(L, title, desc, canon, body, jsonld, assets, rel, alt=None):
    ld = ''.join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in jsonld)
    alts = ''
    if alt:
        alts = ''.join(f'<link rel="alternate" hreflang="{h}" href="{e(u)}">' for h, u in alt.items())
        if 'pt-PT' in alt: alts += f'<link rel="alternate" hreflang="x-default" href="{e(alt["pt-PT"])}">'
    other = ''
    if alt:
        if L.en and 'pt-PT' in alt: other = f'<a class="lang" href="{e(alt["pt-PT"])}" hreflang="pt-PT" lang="pt-PT">PT</a>'
        if not L.en and 'en' in alt: other = f'<a class="lang" href="{e(alt["en"])}" hreflang="en" lang="en">EN</a>'
    return f'''<!doctype html>
<html lang="{L.html_lang}">
<head>
<meta charset="utf-8">
<script>try{{var t=localStorage.getItem('da-theme');if(t!=='auto')document.documentElement.setAttribute('data-theme',t==='light'?'light':'dark')}}catch(e){{document.documentElement.setAttribute('data-theme','dark')}}</script>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canon)}">{alts}
<meta property="og:type" content="article"><meta property="og:site_name" content="Daily Alpha"><meta property="og:locale" content="{L.t('pt_PT', 'en_GB')}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canon)}"><meta property="og:image" content="{SITE}/og-image.jpg">
<meta name="twitter:card" content="summary_large_image">
{assets['icon']}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&family=Montserrat:wght@600;700;800&display=swap"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&family=Montserrat:wght@600;700;800&display=swap" media="print" onload="this.media='all'"><noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&family=Montserrat:wght@600;700;800&display=swap"></noscript>
<style>{CSS.replace('__MARK__', assets['mark'])}.top .lang{{font-weight:700;font-size:14px;text-decoration:none;color:var(--ink);border:1px solid var(--line);border-radius:999px;padding:6px 12px;margin-left:auto}}.top .lang+.open{{margin-left:10px}}{SIDE_CSS}</style>
{ld}
</head>
<body>
<header class="top"><div class="wrap bar">
<a class="logo" href="{L.app}" aria-label="Daily Alpha, {L.t('início', 'home')}"><span class="mark" aria-hidden="true"></span><span class="name">Daily <span>Alpha</span></span></a>
<nav class="nav" aria-label="{L.t('Secções', 'Sections')}"><a href="{rel}{L.news}/">{L.t('Notícias', 'News')}</a><a href="{rel}{L.t('acoes', 'stocks')}/">{L.t('Ações', 'Stocks')}</a><a href="{rel}{L.glos}/">{L.t('Glossário', 'Glossary')}</a></nav>
<a class="btn pri open" href="{L.app}">{L.t('Abrir o Daily Alpha', 'Open Daily Alpha')}</a>
{side_nav(L, rel, canon)}{other}
</div></header>
{body}
<footer class="foot"><div class="wrap"><p>{L.t('O Daily Alpha resume notícias públicas para fins educativos e não é aconselhamento financeiro.', 'Daily Alpha summarises public news for educational purposes and is not financial advice.')}</p>
<p><a href="{L.app}">{L.t('Início', 'Home')}</a> · <a href="{rel}{L.news}/">{L.t('Notícias', 'News')}</a> · <a href="{rel}{L.t('acoes', 'stocks')}/">{L.t('Ações', 'Stocks')}</a> · <a href="{rel}{L.glos}/">{L.t('Glossário', 'Glossary')}</a> · <a href="{SITE}/privacidade.html">{L.t('Privacidade', 'Privacy')}</a> · <a class="ig-link" href="{IG_URL}" target="_blank" rel="noopener">{IG_SVG}@dailyalpha.app</a></p></div></footer>
</body></html>
'''


def cta(L):
    return (f'<section class="cta"><div><h2>{L.t("Acompanha a bolsa todos os dias", "Follow the markets every day")}</h2><p>{L.t("Tudo explicado de forma simples, num só sítio. É gratuito.", "Everything explained simply, in one place. It’s free.")}</p>'
            f'<ul><li>{L.t("Notícias do dia", "Daily news")}</li><li>{L.t("O teu portfólio", "Your portfolio")}</li><li>{L.t("Gráficos de ações", "Stock charts")}</li><li>Intrinsic value</li></ul></div>'
            f'<div class="cta-act"><a class="btn" href="{L.app}">{L.t("Abrir o Daily Alpha →", "Open Daily Alpha →")}</a><a class="ig-btn" href="{IG_URL}" target="_blank" rel="noopener">{IG_SVG} {L.t("Seguir no Instagram", "Follow on Instagram")}</a></div></section>')


def humor_box(L, posts):
    c = {'sobe': 0, 'desce': 0, 'neutro': 0}
    for p in posts: c[p.get('humor', 'neutro')] = c.get(p.get('humor', 'neutro'), 0) + 1
    n = max(1, sum(c.values())); sc = (c['sobe'] - c['desce']) / n
    lab = (L.t('Otimista', 'Upbeat') if sc >= .3 else L.t('Animado', 'Positive') if sc >= .1 else L.t('Misto', 'Mixed') if sc > -.1
           else L.t('Cauteloso', 'Cautious') if sc > -.3 else L.t('Pessimista', 'Gloomy'))
    w = lambda k: f'{c[k] / n * 100:.1f}%'
    return (f'<aside class="mood" aria-label="{L.t("Humor do dia", "Mood of the day")}"><h2>{L.t("Humor do mercado hoje", "Market mood today")}</h2><div class="big">{lab}</div>'
            f'<div class="meter" role="img" aria-label="{c["sobe"]} {L.t("notícias positivas", "positive stories")}, {c["neutro"]} {L.t("a acompanhar", "to watch")} {L.t("e", "and")} {c["desce"]} {L.t("negativas", "negative")}">'
            f'<i class="u" style="width:{w("sobe")}"></i><i class="f" style="width:{w("neutro")}"></i><i class="d" style="width:{w("desce")}"></i></div>'
            f'<div class="legend"><span><i class="dot" style="background:#34d399"></i><b>{c["sobe"]}</b> {L.t("a subir", "up")}</span>'
            f'<span><i class="dot" style="background:#f5c451"></i><b>{c["neutro"]}</b> {L.t("a acompanhar", "to watch")}</span>'
            f'<span><i class="dot" style="background:#ff7c82"></i><b>{c["desce"]}</b> {L.t("a descer", "down")}</span></div></aside>')



def mapa_html(L, dia):
    m = dia.get('mapa') or {}
    grupos = [g for g in m.get('grupos') or [] if g.get('itens')]
    if not grupos: return ''
    out = ''
    for g in grupos:
        its = sorted(g['itens'], key=lambda x: -float(x.get('v') or 0))
        cells = ''
        for x in its:
            v = float(x.get('v') or 0); a = min(abs(v) / 3, 1)
            bg = f'rgba(16,163,94,{.14 + .7 * a:.2f})' if v > 0 else f'rgba(220,53,69,{.14 + .7 * a:.2f})' if v < 0 else 'var(--line)'
            ink = '#fff' if a > .45 and v != 0 else 'var(--ink)'
            cells += (f'<div class="hm-c" style="background:{bg};color:{ink}" title="{e(x.get("n") or x.get("s"))}: {L.pct(v)}">'
                      f'<b>{e(x.get("s"))}</b><span>{L.pct(v)}</span></div>')
        nome = mk_en(g.get('nome')) if L.en else g.get('nome')
        out += f'<div class="hm-g"><h3>{e(nome)}</h3><div class="hm-grid">{cells}</div></div>'
    ref = m.get('ref') or ''
    if L.en: ref = dt_en(ref).replace('Última sessão:', 'Last session:')
    fontes = ', '.join(f'<a href="{e(f.get("url"))}" rel="noopener nofollow" target="_blank">{e(f.get("nome"))}</a>' for f in m.get('fonte') or [] if f.get('url'))
    return (f'<section class="sec hm"><div class="hm-head"><h2>{L.t("Mapa do mercado", "Market map")}</h2><span>{e(ref)}</span></div>'
            f'<p class="hm-note">{L.t("Como fecharam as maiores empresas de Lisboa e dos EUA. Verde subiu, vermelho desceu; quanto mais forte a cor, maior o movimento.", "How the biggest companies in Lisbon and the US closed. Green rose, red fell; the stronger the colour, the bigger the move.")}</p>'
            f'{out}' + (f'<p class="src">{L.t("Fontes", "Sources")}: {fontes}</p>' if fontes else '') + '</section>')

def gate_js(L, n):
    """A porta: quem não tem conta lê as 3 primeiras notícias; as outras pedem conta grátis."""
    if n <= 3:
        return ''
    resto = n - 3
    criar = f'{L.app}?conta=criar'; entrar = f'{L.app}?conta=entrar'
    t = {
        'h': L.t(f'Há mais {resto} notícias hoje', f'There are {resto} more stories today'),
        'p': L.t('Cria uma conta grátis para leres todas, guardares o teu portfólio e receberes alertas de preço.',
                 'Create a free account to read them all, save your portfolio and get price alerts.'),
        'c': L.t('Criar conta grátis', 'Create free account'), 'e': L.t('Já tenho conta: entrar', 'I have an account: sign in'),
        'sp': L.t('Cria uma conta grátis para veres o resto das histórias. E segue-nos no Instagram para as receberes todas as manhãs.',
                  'Create a free account to see the rest of the stories. And follow us on Instagram to get them every morning.'),
        'v': L.t('Voltar', 'Back'), 'f': L.t('Sem cartão. Entra com Google ou email.', 'No card needed. Use Google or email.'),
    }
    j = json.dumps(t, ensure_ascii=False).replace('</', '<\\/')
    return ('{const T=' + j + ',C=' + json.dumps(criar) + ',E=' + json.dumps(entrar) + ';'
            'let anon=true;try{anon=!Object.keys(localStorage).some(k=>/^sb-.*-auth-token$/.test(k))}catch(x){}'
            'if(anon){'
            'const st=document.createElement("style");st.textContent=".post.pw{display:none!important}'
            '.da-gate{grid-column:1/-1;background:var(--surface,#121a2e);border:1px solid var(--accent,#6c9bff);border-radius:20px;padding:24px;display:flex;flex-direction:column;gap:10px;align-items:flex-start}'
            '.da-gate h3{margin:0;font-size:22px}.da-gate p{margin:0;color:var(--muted,#a9b6d3);line-height:1.5}.da-gate .row{display:flex;gap:10px;flex-wrap:wrap;margin-top:6px}'
            '.da-gate a{min-height:44px;font-size:16px;line-height:1.2;box-sizing:border-box;display:inline-flex;align-items:center;padding:0 18px;border-radius:999px;font-weight:800;text-decoration:none}'
            '.da-gate .dg-p{background:var(--accent,#6c9bff);color:#0a1020}.da-gate .dg-s{border:1px solid var(--line,#2b3858);color:inherit}.da-gate small{color:var(--muted,#8d9bbb)}'
            '.sv .da-gate{position:absolute;left:16px;right:16px;top:50%;transform:translateY(-50%)}'
            '.ig-end .sg-c{display:inline-flex;align-items:center;justify-content:center;min-height:48px;padding:0 26px;border-radius:999px;background:#fff;color:#0a1020!important;font-weight:800;font-size:16px;text-decoration:none;margin-top:6px}'
            '.ig-end .sg-e{color:rgba(255,255,255,.85)!important;font-size:14.5px;text-decoration:underline;padding:8px}";document.head.appendChild(st);'
            'const card=()=>\'<div class="da-gate"><h3>\'+T.h+\'</h3><p>\'+T.p+\'</p><div class="row"><a class="dg-p" href="\'+C+\'&o=dia">\'+T.c+\'</a><a class="dg-s" href="\'+E+\'&o=dia">\'+T.e+\'</a></div><small>\'+T.f+\'</small></div>\';'
            'const p3=document.getElementById("n3");if(p3)p3.insertAdjacentHTML("afterend",card());'
            'window.__daSG=(n,X)=>\'<div class="ig-end"><div class="bars">\'+Array.from({length:n},(_,k)=>\'<span class="\'+(k<3?"done":"")+\'"><i></i></span>\').join("")+\'</div><button class="x ig-x" data-close aria-label="\'+X.close+\'">✕</button><div class="ig-mid"><span class="ig-badge">\'+X.igIcon+\'</span><h2>\'+T.h+\'</h2><p>\'+T.sp+\'</p><a class="sg-c" href="\'+C+\'&o=historias_dia">\'+T.c+\'</a><a class="ig-btn" href="https://www.instagram.com/dailyalpha.app/" target="_blank" rel="noopener">\'+X.igS+\' \'+X.igB+\'</a><a class="sg-e" href="\'+E+\'&o=historias_dia">\'+T.e+\'</a></div><div class="ig-nav"><button data-prev>‹ \'+X.back+\'</button><button data-close>\'+X.close+\'</button></div></div>\';'
            '}}')


def pagina_dia(L, dia, prev_d, next_d, existe, termo_slug, alt):
    iso = dia['data']
    titulo = L.t(f'Bolsa hoje, {L.data_longa(iso)}: as notícias do dia explicadas', f'Stock market today, {L.data_longa(iso)}: the day’s news explained')
    desc = dia['resumo'][:155].rsplit(' ', 1)[0] + '…' if len(dia['resumo']) > 158 else dia['resumo']
    canon = f'{SITE}{L.root}{L.news}/{iso}/'
    posts = dia['posts']
    HUM = {'sobe': ('up', L.t('Sobe', 'Up'), '▲'), 'desce': ('dn', L.t('Desce', 'Down'), '▼'), 'neutro': ('flat', L.t('Atenção', 'Watch'), '●')}
    n_txt = L.t(f'{len(posts)} notícias', f'{len(posts)} stories')
    hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<a href="../">{L.t("Notícias", "News")}</a>›<span>{L.dia_mes(iso)}</span></nav>'
            f'<div class="hero-grid"><div><span class="kicker">{L.dia_semana(iso).capitalize()} · {n_txt}</span><h1>{L.t("Bolsa hoje", "Markets today")}: {L.dia_mes(iso)}</h1>'
            f'<p class="lead">{e(dia["resumo"])}</p><div class="hero-act"><button type="button" class="btn pri" data-story="0">{L.t("▶ Ver em modo histórias", "▶ View as stories")}</button><span class="upd">{L.t("Atualizado", "Updated")}: {e(dia.get("atualizado", ""))}</span></div></div>{humor_box(L, posts)}</div><div style="height:30px"></div></div></section>')
    mx = max([abs(float(m['var'])) for m in dia.get('mercados', [])] + [0.5])
    tiles = ''
    for m in dia.get('mercados', []):
        v = float(m['var']); w = abs(v) / mx * 50
        arrow = "▲" if v > 0 else "▼" if v < 0 else "•"
        seta = f'<span class="chg {cls(v)}">{arrow} {L.pct(v)}</span>'
        tiles += (f'<div class="tile"><span>{e(m["nome"])}</span>'
                  + (f'<b class="chg {cls(v)}" style="font-size:18px">{arrow} {L.pct(v)}</b>' if m["valor"] in ("EUA", "UE") else f'<b>{e(m["valor"])}</b>{seta}')
                  + f'<div class="spark"><i class="{cls(v)}" style="{"left:50%" if v >= 0 else "right:50%"};width:{w:.1f}%"></i></div></div>')
    quick = ''.join(f'<a href="#n{i+1}"><span class="thumb" data-i="{i}" style="background:{COR[tema(p["cat"])]}"></span><span>{e(p["titulo"])}</span></a>' for i, p in enumerate(posts[:4]))
    t = dia.get('termo') or {}
    tf = frases(t.get('definicao'))
    termo = (f'<a class="term" href="../../{L.glos}/{termo_slug}/"><span class="ic">Aa</span><div><small>{L.t("Termo do dia", "Term of the day")}</small><b>{e(t.get("palavra"))}</b>'
             f'<p>{e(tf[0] if tf else "")}</p></div><span class="go">{L.t("Saber mais →", "Learn more →")}</span></a>') if t and termo_slug else ''
    cats = []
    for p in posts:
        if p['cat'] not in cats: cats.append(p['cat'])
    chips = (f'<div class="filters" role="group" aria-label="{L.t("Filtrar por tema", "Filter by topic")}"><button class="chip" type="button" data-c="" aria-pressed="true">{L.t("Todas", "All")}</button>'
             + ''.join(f'<button class="chip" type="button" data-c="{e(c)}" aria-pressed="false">{e(L.cat(c))}</button>' for c in cats) + '</div>')
    cards = ''
    for i, p in enumerate(posts):
        k = tema(p['cat']); hc, hl, ha = HUM.get(p.get('humor'), HUM['neutro'])
        fr = frases(p['texto']); primeira = fr[0] if fr else p['texto']; resto = ' '.join(fr[1:])
        SLUG = {x[0]: x[1] for x in EMPRESAS}
        tk = ''.join((f'<a class="{cls(x["v"])}" href="../../{L.t("acoes", "stocks")}/{SLUG[str(x["s"]).upper()]}/">' if str(x.get('s', '')).upper() in SLUG else f'<span class="{cls(x["v"])}">')
                     + f'<b>{e(x["s"])}</b>{L.pct(x["v"])}' + ('</a>' if str(x.get('s', '')).upper() in SLUG else '</span>') for x in p.get('tickers') or [])
        f = p.get('fonte') or {}
        why = re.sub(r'^(O que é que isto significa|What does this mean)\?\s*', '', p.get('explica') or '')
        cards += (f'<article class="post{" pw" if i >= 3 else ""}" id="n{i+1}" data-c="{e(p["cat"])}"><button type="button" class="cover" data-i="{i}" data-story="{i}" aria-label="{L.t("Ver em modo histórias", "View as a story")}: {e(p["titulo"])}" style="background:{COR[k]}">'
                  f'<span class="tag"><span class="ic">{icon(p["cat"], 16)}</span>{e(L.cat(p["cat"]))}</span><span class="mo {hc}">{ha} {hl}</span></button><div class="in"><h3>{e(p["titulo"])}</h3><p>{e(primeira)}</p>'
                  + (f'<div class="tk">{tk}</div>' if tk else '')
                  + (f'<details><summary>{L.t("Ler mais", "Read more")}</summary><p>{e(resto)}</p></details>' if resto else '')
                  + f'<details class="why"><summary>{L.t("O que é que isto significa?", "What does this mean?")}</summary><p>{e(why)}</p></details>'
                  f'<div class="pf"><p class="src">{L.t("Fonte", "Source")}: <a href="{e(f.get("url"))}" rel="noopener nofollow" target="_blank">{e(f.get("nome"))}</a></p><button type="button" class="sh-btn" data-sh="{i}">{SH_ICON}<span>{L.t("Partilhar", "Share")}</span></button></div></div></article>')

    def nav(dd, lab):
        if not dd: return '<span></span>'
        return f'<a class="btn" href="../{dd}/">{lab}</a>' if existe(dd) else f'<span class="btn" style="opacity:.45">{lab}</span>'
    txt = {'up': L.t('Sobe', 'Up'), 'down': L.t('Desce', 'Down'), 'flat': L.t('Atenção', 'Watch'), 'of': L.t('de', 'of'), 'close': L.t('Fechar', 'Close'),
           'prev': L.t('Anterior', 'Previous'), 'next': L.t('Seguinte', 'Next'), 'prevN': L.t('Notícia anterior', 'Previous story'), 'nextN': L.t('Notícia seguinte', 'Next story'),
           'why': L.t('O que é que isto significa?', 'What does this mean?'), 'src': L.t('Fonte:', 'Source:'), 'back': L.t('Voltar', 'Back'),
           'igT': L.t('Gostaste?', 'Enjoyed it?'), 'igP': L.t('Segue-nos no Instagram e recebe as notícias do dia em histórias, todas as manhãs.', 'Follow us on Instagram and get the day’s news as stories, every morning.'),
           'igB': L.t('Seguir @dailyalpha.app', 'Follow @dailyalpha.app'), 'igS': IG_SVG, 'igIcon': IG_BIG, 'share': L.t('Partilhar', 'Share'), 'shIcon': SH_ICON, 'copy': L.t('Copiar ligação', 'Copy link'), 'copied': L.t('Copiado ✓', 'Copied ✓'), 'url': canon}
    pj = [dict({k: p.get(k) for k in ('cat', 'titulo', 'texto', 'explica', 'humor', 'tickers', 'fonte', 'foto')}, catL=L.cat(p['cat'])) for p in posts]
    body = (hero + f'<main class="wrap"><div class="mk" aria-label="{L.t("Mercados", "Markets")}">{tiles}</div>'
            + mapa_html(L, dia) + f''
            f'<section class="sec"><h2>{L.t("Em 10 segundos", "In 10 seconds")}</h2><div class="quick">{quick}</div></section>'
            f'<section class="sec">{termo}</section>'
            f'<section class="sec"><h2>{L.t("Todas as notícias", "All the stories")}</h2>{chips}<div class="posts">{cards}</div></section>'
            f'<nav class="pager" aria-label="{L.t("Outros dias", "Other days")}">{nav(prev_d, L.t("← Dia anterior", "← Previous day"))}{nav(next_d, L.t("Dia seguinte →", "Next day →"))}</nav>{cta(L)}</main>'
            '<script>{const cs=document.querySelectorAll(".chip"),ps=document.querySelectorAll(".post");cs.forEach(c=>c.addEventListener("click",()=>{const v=c.dataset.c;'
            'cs.forEach(x=>x.setAttribute("aria-pressed",String(x===c)));ps.forEach(p=>{p.hidden=!!v&&p.dataset.c!==v})}))}</script>'
            + f'<div class="sv" id="sv" hidden role="dialog" aria-modal="true" aria-label="{L.t("Notícias em modo histórias", "News in stories mode")}"><div class="sheet" id="sheet"></div></div>'
            + '<script type="application/json" id="posts">' + json.dumps(pj, ensure_ascii=False).replace('</', '<\\/') + '</script>'
            + '<script type="application/json" id="txt">' + json.dumps(txt, ensure_ascii=False) + '</script>'
            + '<script>' + gate_js(L, len(posts)) + '</script>' + '<script>' + ILUSTRA + STORIES_JS + '</script>')
    ld = [{'@context': 'https://schema.org', '@type': 'NewsArticle', 'headline': titulo[:110], 'description': desc,
           'datePublished': iso, 'dateModified': iso, 'inLanguage': L.html_lang, 'mainEntityOfPage': canon,
           'image': [f'{SITE}/og-image.jpg'], 'author': {'@type': 'Organization', 'name': 'Daily Alpha', 'url': SITE},
           'publisher': {'@type': 'Organization', 'name': 'Daily Alpha', 'logo': {'@type': 'ImageObject', 'url': f'{SITE}/icon-512.png'}},
           **({'isAccessibleForFree': False, 'hasPart': {'@type': 'WebPageElement', 'isAccessibleForFree': False, 'cssSelector': '.pw'}} if len(posts) > 3 else {})},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': L.t('Início', 'Home'), 'item': L.app},
              {'@type': 'ListItem', 'position': 2, 'name': L.t('Notícias', 'News'), 'item': f'{SITE}{L.root}{L.news}/'},
              {'@type': 'ListItem', 'position': 3, 'name': L.data_longa(iso), 'item': canon}]}]
    return titulo, desc, canon, body, ld



# ---------------------------------------------------------------------------
# Páginas das empresas
# ---------------------------------------------------------------------------
# Empresas com página própria: as do PSI e os gigantes dos EUA do mapa do mercado.
# (símbolo, slug, nome, bolsa, grupo, setor_pt, setor_en, padrões de pesquisa nas notícias, descrição pt, descrição en)
EMPRESAS = [
 ('GALP','galp','Galp','Euronext Lisbon','psi','Energia','Energy',[r'\bGalp\b'],
  'A Galp é a maior empresa portuguesa de energia: explora petróleo e gás, sobretudo no Brasil e em Moçambique, refina combustíveis em Sines e vende-os nas suas bombas. Está também a investir em energia solar e em mobilidade elétrica.',
  'Galp is Portugal’s largest energy company: it produces oil and gas, mainly in Brazil and Mozambique, refines fuel in Sines and sells it at its petrol stations. It is also investing in solar power and electric mobility.'),
 ('EDP','edp','EDP','Euronext Lisbon','psi','Eletricidade','Utilities',[r'\bEDP\b(?! ?Renov)'],
  'A EDP produz, distribui e vende eletricidade e gás em Portugal, Espanha, Brasil e outros países. É a dona da maior parte da EDP Renováveis e uma das ações preferidas de quem procura dividendos estáveis.',
  'EDP generates, distributes and sells electricity and gas in Portugal, Spain, Brazil and other countries. It owns most of EDP Renováveis and is a favourite of investors looking for steady dividends.'),
 ('EDPR','edp-renovaveis','EDP Renováveis','Euronext Lisbon','psi','Energias renováveis','Renewable energy',[r'EDP ?Renov', r'\bEDPR\b'],
  'A EDP Renováveis constrói e gere parques eólicos e solares na Europa, na América do Norte e no Brasil. As ações costumam reagir muito às taxas de juro, porque os projetos precisam de muito dinheiro emprestado.',
  'EDP Renováveis builds and runs wind and solar farms in Europe, North America and Brazil. Its shares tend to react strongly to interest rates, because its projects need a lot of borrowed money.'),
 ('BCP','bcp','BCP (Millennium)','Euronext Lisbon','psi','Banca','Banking',[r'\bBCP\b', r'Millennium'],
  'O Banco Comercial Português, que usa a marca Millennium, é o maior banco privado português, com operações também na Polónia e em Moçambique. Os lucros dependem muito das taxas de juro do BCE.',
  'Banco Comercial Português, which trades under the Millennium brand, is Portugal’s largest private bank, with operations in Poland and Mozambique too. Its profits depend heavily on ECB interest rates.'),
 ('JMT','jeronimo-martins','Jerónimo Martins','Euronext Lisbon','psi','Distribuição alimentar','Food retail',[r'Jer[oó]nimo Martins', r'\bJMT\b', r'Pingo Doce'],
  'A Jerónimo Martins é dona do Pingo Doce e do Recheio em Portugal, mas a maior parte das vendas vem da Biedronka, a maior cadeia de supermercados da Polónia, e da Ara, na Colômbia.',
  'Jerónimo Martins owns Pingo Doce and Recheio in Portugal, but most of its sales come from Biedronka, Poland’s largest supermarket chain, and Ara in Colombia.'),
 ('NOS','nos','NOS','Euronext Lisbon','psi','Telecomunicações','Telecoms',[r'\bNOS\b'],
  'A NOS é um dos maiores operadores de telecomunicações em Portugal, com televisão, internet e telemóvel, e é também dona de cinemas. É conhecida por pagar dividendos generosos.',
  'NOS is one of Portugal’s largest telecom operators, offering TV, internet and mobile, and it also owns cinemas. It is known for paying generous dividends.'),
 ('NVG','navigator','The Navigator Company','Euronext Lisbon','psi','Papel e pasta','Paper and pulp',[r'Navigator'],
  'A Navigator é um dos maiores produtores europeus de papel de escritório e de pasta de papel, a partir de eucalipto plantado em Portugal. Os resultados acompanham o preço internacional da pasta.',
  'Navigator is one of Europe’s largest producers of office paper and pulp, made from eucalyptus grown in Portugal. Its results follow international pulp prices.'),
 ('SEM','semapa','Semapa','Euronext Lisbon','psi','Indústria (holding)','Industrial holding',[r'Semapa'],
  'A Semapa é uma holding que controla a Navigator, a cimenteira Secil e negócios de ambiente. Quando compras Semapa, ficas indiretamente com uma parte destas empresas.',
  'Semapa is a holding company that controls Navigator, the cement maker Secil and environmental businesses. Buying Semapa gives you an indirect stake in all of them.'),
 ('SON','sonae','Sonae','Euronext Lisbon','psi','Retalho (holding)','Retail holding',[r'\bSonae\b'],
  'A Sonae é dona do Continente e de várias outras marcas de retalho, além de participações em centros comerciais, telecomunicações e serviços financeiros.',
  'Sonae owns the Continente supermarkets and several other retail brands, plus stakes in shopping centres, telecoms and financial services.'),
 ('RENE','ren','REN','Euronext Lisbon','psi','Redes de energia','Energy networks',[r'\bREN\b'],
  'A REN gere as redes nacionais de transporte de eletricidade e de gás natural em Portugal. Como é um negócio regulado, os lucros são previsíveis e os dividendos estáveis.',
  'REN runs Portugal’s national electricity and natural gas transmission grids. Because it is a regulated business, its profits are predictable and its dividends steady.'),
 ('CTT','ctt','CTT','Euronext Lisbon','psi','Correios e banca','Postal services and banking',[r'\bCTT\b'],
  'Os CTT são os correios de Portugal: entregam cartas e encomendas, e são donos do Banco CTT. O crescimento das compras online tem compensado a quebra no correio tradicional.',
  'CTT is Portugal’s postal service: it delivers letters and parcels, and it owns Banco CTT. Growth in online shopping has made up for the decline in traditional mail.'),
 ('EGL','mota-engil','Mota-Engil','Euronext Lisbon','psi','Construção','Construction',[r'Mota-Engil'],
  'A Mota-Engil é a maior construtora portuguesa, com grandes obras em África e na América Latina, como estradas, portos e minas.',
  'Mota-Engil is Portugal’s largest construction company, with major projects in Africa and Latin America, such as roads, ports and mines.'),
 ('ALTR','altri','Altri','Euronext Lisbon','psi','Papel e pasta','Paper and pulp',[r'\bAltri\b'],
  'A Altri produz pasta de papel e fibras para a indústria têxtil a partir de eucalipto, em fábricas em Portugal.',
  'Altri produces paper pulp and fibres for the textile industry from eucalyptus, at mills in Portugal.'),
 ('COR','corticeira-amorim','Corticeira Amorim','Euronext Lisbon','psi','Cortiça','Cork',[r'Corticeira Amorim', r'\bAmorim\b'],
  'A Corticeira Amorim é a maior empresa de cortiça do mundo: faz rolhas para vinhos e espumantes e materiais de isolamento e revestimento.',
  'Corticeira Amorim is the world’s largest cork company: it makes stoppers for wine and sparkling wine and materials for insulation and flooring.'),
 ('IBS','ibersol','Ibersol','Euronext Lisbon','psi','Restauração','Restaurants',[r'Ibersol'],
  'A Ibersol explora restaurantes de marcas como Burger King, KFC e Pizza Hut em Portugal, Espanha e Angola, além de restaurantes em aeroportos.',
  'Ibersol runs restaurants for brands such as Burger King, KFC and Pizza Hut in Portugal, Spain and Angola, as well as restaurants at airports.'),
 ('TDSA','teixeira-duarte','Teixeira Duarte','Euronext Lisbon','psi','Construção e imobiliário','Construction and real estate',[r'Teixeira Duarte'],
  'A Teixeira Duarte é uma construtora portuguesa com negócios também em imobiliário, hotelaria e distribuição, em Portugal, Angola e no Brasil. As ações valem poucos cêntimos e mexem muito.',
  'Teixeira Duarte is a Portuguese construction company that also has real estate, hotel and distribution businesses in Portugal, Angola and Brazil. Its shares trade for a few cents and move a lot.'),
 ('AAPL','apple','Apple','Nasdaq','eua','Tecnologia','Technology',[r'\bApple\b', r'\bAAPL\b', r'iPhone'],
  'A Apple faz o iPhone, o Mac, o iPad e o Apple Watch, e ganha cada vez mais com serviços como a App Store, o iCloud e o Apple Music. É uma das empresas mais valiosas do mundo.',
  'Apple makes the iPhone, Mac, iPad and Apple Watch, and earns more and more from services such as the App Store, iCloud and Apple Music. It is one of the most valuable companies in the world.'),
 ('MSFT','microsoft','Microsoft','Nasdaq','eua','Tecnologia','Technology',[r'Microsoft', r'\bMSFT\b'],
  'A Microsoft é dona do Windows, do Office e da nuvem Azure, e é a principal parceira da OpenAI na inteligência artificial. Também tem o LinkedIn e a Xbox.',
  'Microsoft owns Windows, Office and the Azure cloud, and is OpenAI’s main partner in artificial intelligence. It also owns LinkedIn and Xbox.'),
 ('NVDA','nvidia','Nvidia','Nasdaq','eua','Semicondutores','Semiconductors',[r'Nvidia', r'\bNVDA\b'],
  'A Nvidia desenha os chips mais usados para treinar e correr inteligência artificial, além de placas gráficas para jogos. Tornou-se uma das maiores empresas do mundo com o boom da IA.',
  'Nvidia designs the chips most widely used to train and run artificial intelligence, as well as graphics cards for gaming. It became one of the world’s largest companies on the back of the AI boom.'),
 ('GOOGL','alphabet','Alphabet (Google)','Nasdaq','eua','Tecnologia','Technology',[r'Alphabet', r'Google', r'\bGOOGL?\b', r'YouTube'],
  'A Alphabet é a dona da Google, do YouTube e do Android. A maior parte das receitas vem da publicidade, mas a nuvem Google Cloud e a inteligência artificial estão a crescer depressa.',
  'Alphabet owns Google, YouTube and Android. Most of its revenue comes from advertising, but Google Cloud and artificial intelligence are growing fast.'),
 ('AMZN','amazon','Amazon','Nasdaq','eua','Comércio online e nuvem','E-commerce and cloud',[r'\bAmazon\b', r'\bAMZN\b', r'\bAWS\b'],
  'A Amazon é a maior loja online do mundo e dona da AWS, o maior serviço de computação na nuvem. A AWS dá a maior parte dos lucros.',
  'Amazon is the world’s largest online store and owns AWS, the biggest cloud computing service. AWS provides most of its profits.'),
 ('META','meta','Meta Platforms','Nasdaq','eua','Redes sociais','Social media',[r'\bMeta\b(?! de)', r'Facebook', r'Instagram', r'WhatsApp'],
  'A Meta é dona do Facebook, do Instagram e do WhatsApp, e ganha dinheiro sobretudo com publicidade. Está a investir muito em inteligência artificial e em óculos inteligentes.',
  'Meta owns Facebook, Instagram and WhatsApp, and makes most of its money from advertising. It is investing heavily in artificial intelligence and smart glasses.'),
 ('AVGO','broadcom','Broadcom','Nasdaq','eua','Semicondutores','Semiconductors',[r'Broadcom', r'\bAVGO\b'],
  'A Broadcom faz chips para redes, telemóveis e centros de dados, incluindo chips de IA feitos à medida para grandes empresas, e vende também software para empresas.',
  'Broadcom makes chips for networks, phones and data centres, including custom AI chips for big tech companies, and also sells business software.'),
 ('TSLA','tesla','Tesla','Nasdaq','eua','Automóveis elétricos','Electric vehicles',[r'Tesla', r'\bTSLA\b'],
  'A Tesla é a fabricante de carros elétricos mais valiosa do mundo e vende também baterias para casas e empresas. As ações são das mais voláteis entre as grandes empresas.',
  'Tesla is the world’s most valuable electric car maker and also sells batteries for homes and businesses. Its shares are among the most volatile of the big companies.'),
 ('JPM','jpmorgan','JPMorgan Chase','NYSE','eua','Banca','Banking',[r'JPMorgan', r'J\.P\. Morgan', r'\bJPM\b'],
  'O JPMorgan Chase é o maior banco dos EUA, com banca de retalho, banca de investimento e gestão de fortunas. Os resultados são vistos como um termómetro da economia americana.',
  'JPMorgan Chase is the largest bank in the US, with retail banking, investment banking and wealth management. Its results are seen as a barometer of the US economy.'),
 ('LLY','eli-lilly','Eli Lilly','NYSE','eua','Farmacêutica','Pharmaceuticals',[r'Eli Lilly', r'\bLilly\b', r'\bLLY\b'],
  'A Eli Lilly é uma farmacêutica americana que cresceu muito com medicamentos para a diabetes e para a perda de peso, como o Mounjaro e o Zepbound.',
  'Eli Lilly is a US drug maker that has grown strongly thanks to diabetes and weight-loss medicines such as Mounjaro and Zepbound.'),
 ('V','visa','Visa','NYSE','eua','Pagamentos','Payments',[r'\bVisa\b'],
  'A Visa gere a maior rede de pagamentos com cartão do mundo. Não empresta dinheiro: ganha uma pequena comissão em cada compra feita com cartões Visa.',
  'Visa runs the world’s largest card payment network. It doesn’t lend money: it earns a small fee on every purchase made with Visa cards.'),
 ('XOM','exxonmobil','ExxonMobil','NYSE','eua','Petróleo e gás','Oil and gas',[r'Exxon', r'\bXOM\b'],
  'A ExxonMobil é a maior petrolífera dos EUA: produz petróleo e gás, refina combustíveis e faz produtos químicos. Os lucros acompanham o preço do petróleo.',
  'ExxonMobil is the largest US oil company: it produces oil and gas, refines fuel and makes chemicals. Its profits follow the oil price.'),
 ('WMT','walmart','Walmart','NYSE','eua','Distribuição','Retail',[r'Walmart', r'\bWMT\b'],
  'A Walmart é a maior cadeia de supermercados do mundo e a maior empregadora privada dos EUA. As vendas são um bom indicador da saúde do consumidor americano.',
  'Walmart is the world’s largest supermarket chain and the biggest private employer in the US. Its sales are a good indicator of the health of the American consumer.'),
]



def empresas_info(dias):
    """Histórico do mapa do mercado e notícias que falam de cada empresa."""
    info = {x[0]: {'hist': {}, 'news': []} for x in EMPRESAS}
    pats = {x[0]: [re.compile(p) for p in x[7]] for x in EMPRESAS}
    for d in sorted(dias, key=lambda d: d['data']):
        m = d.get('mapa') or {}
        ses = m.get('sessao') or d['data']
        for g in m.get('grupos') or []:
            for it in g.get('itens') or []:
                s = it.get('s')
                if s in info and it.get('v') is not None:
                    info[s]['hist'][ses] = float(it['v'])
        for i, p in enumerate(d.get('posts') or []):
            txt = (p.get('titulo') or '') + ' ' + (p.get('texto') or '')
            tks = {str(t.get('s', '')).upper() for t in p.get('tickers') or []}
            for sym, ps in pats.items():
                if sym in tks or any(r.search(txt) for r in ps):
                    info[sym]['news'].append((d['data'], i, p, d))
    for v in info.values():
        v['news'].sort(key=lambda x: x[0], reverse=True)
    return info


EMP_JS = r'''
(function(){var el=document.getElementById("live");if(!el)return;var s=el.dataset.s,mic=el.dataset.mic;
var inp={symbol:s};if(mic)inp.mic_code=mic;
fetch("/api/market?server=td&tool=get_quote&input="+encodeURIComponent(JSON.stringify(inp))).then(r=>r.json()).then(j=>{var q=JSON.parse(j.result||"[]")[0];if(!q||!q.close)return;
var c=+q.percent_change,p=+q.close,en=document.documentElement.lang==="en",f=n=>n.toLocaleString(en?"en-GB":"pt-PT",{minimumFractionDigits:2,maximumFractionDigits:2});
el.innerHTML='<span class="lv-p">'+f(p)+' '+(q.currency||"")+'</span><span class="lv-c '+(c>0?"up":c<0?"dn":"")+'">'+(c>0?"▲ +":c<0?"▼ −":"")+f(Math.abs(c))+'%</span><span class="lv-t">'+el.dataset.lab+' · '+(q.datetime||"")+'</span>';el.hidden=false}).catch(()=>{})})();
'''

EMP_CHART_JS = r'''
(function(){var box=document.getElementById("echart");if(!box)return;var s=box.dataset.s,mic=box.dataset.mic,en=document.documentElement.lang==="en";
function api(tool,o){var inp={symbol:s};if(mic)inp.mic_code=mic;for(var k in o)inp[k]=o[k];var q={};Object.keys(inp).sort().forEach(function(k){q[k]=inp[k]});
 return fetch("/api/market?server=td&tool="+tool+"&input="+encodeURIComponent(JSON.stringify(q))).then(function(r){return r.json()}).then(function(j){return JSON.parse(j.result||"null")})}
function f(n,d){return (+n).toLocaleString(en?"en-GB":"pt-PT",{minimumFractionDigits:d==null?2:d,maximumFractionDigits:d==null?2:d})}
var R={"1M":22,"6M":130,"1A":260,"5A":1300},cur="",all=null,sel="1A";
function draw(){var n=R[sel],pts=all.slice(0,n).reverse();if(pts.length<2){box.querySelector(".ec-svg").innerHTML="";return}
 var W=640,H=220,P=6,ys=pts.map(function(p){return +p.close}),mn=Math.min.apply(null,ys),mx=Math.max.apply(null,ys),rg=mx-mn||1;
 var X=function(i){return P+i*(W-2*P)/(pts.length-1)},Y=function(v){return P+(H-2*P)*(1-(v-mn)/rg)};
 var d=pts.map(function(p,i){return (i?"L":"M")+X(i).toFixed(1)+" "+Y(+p.close).toFixed(1)}).join(" ");
 var ch=ys[ys.length-1]/ys[0]-1,col=ch>=0?"var(--up,#16a34a)":"var(--dn,#dc2626)";
 box.querySelector(".ec-svg").innerHTML='<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none" role="img" aria-label="'+(en?"Price chart":"Gráfico do preço")+'"><defs><linearGradient id="egr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="'+col+'" stop-opacity=".28"/><stop offset="1" stop-color="'+col+'" stop-opacity="0"/></linearGradient></defs><path d="'+d+" L"+X(pts.length-1).toFixed(1)+" "+(H-P)+" L"+P+" "+(H-P)+' Z" fill="url(#egr)"/><path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="2.4" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>';
 box.querySelector(".ec-ch").innerHTML='<b class="'+(ch>=0?"up":"dn")+'">'+(ch>=0?"▲ +":"▼ −")+f(Math.abs(ch*100))+'%</b> '+(en?"in ":"em ")+({"1M":en?"1 month":"1 mês","6M":en?"6 months":"6 meses","1A":en?"1 year":"1 ano","5A":en?"5 years":"5 anos"})[sel];
 box.querySelector(".ec-ax").innerHTML="<span>"+pts[0].datetime.split("-").reverse().join("/")+"</span><span>"+f(mn)+" – "+f(mx)+" "+cur+"</span><span>"+pts[pts.length-1].datetime.split("-").reverse().join("/")+"</span>";
 box.querySelectorAll("[data-r]").forEach(function(b){b.setAttribute("aria-pressed",String(b.dataset.r===sel))})}
box.addEventListener("click",function(e){var b=e.target.closest("[data-r]");if(!b||!all)return;sel=b.dataset.r;draw()});
Promise.all([api("get_quote",{}).catch(function(){return null}),api("get_time_series",{interval:"1day",outputsize:1300}).catch(function(){return null}),api("get_dividends",{}).catch(function(){return null})]).then(function(x){
 var q=x[0]&&x[0][0]||null,ts=Array.isArray(x[1])?x[1]:(x[1]&&x[1].values)||null,dv=x[2]&&x[2].dividends||[];cur=q&&q.currency||"";
 if(!ts||ts.length<2){box.hidden=true;return}all=ts;box.hidden=false;draw();
 var yr=ts.slice(0,260).map(function(p){return +p.close}).filter(function(v){return v>0}),k=[];
 if(yr.length){k.push([en?"52-week low":"Mínimo de 52 semanas",f(Math.min.apply(null,yr))+" "+cur]);k.push([en?"52-week high":"Máximo de 52 semanas",f(Math.max.apply(null,yr))+" "+cur])}
 var y=new Date();y.setFullYear(y.getFullYear()-1);var y0=y.toISOString().slice(0,10),sum=dv.filter(function(d){return d.ex_date>y0}).reduce(function(a,d){return a+(+d.amount||0)},0);
 if(sum>0&&q&&+q.close>0)k.push([en?"Dividends (12 months)":"Dividendos (12 meses)",f(sum,sum<1?3:2)+" "+cur+" · "+f(sum/+q.close*100)+"%"]);
 else if(q)k.push([en?"Dividends (12 months)":"Dividendos (12 meses)",en?"None":"Nenhum"]);
 box.querySelector(".ec-k").innerHTML=k.map(function(a){return "<div><span>"+a[0]+"</span><b>"+a[1]+"</b></div>"}).join("")})})();
'''


def pagina_empresa(L, emp, inf, existe_dia, en_days, alt):
    sym, sl, nome, bolsa, grp, set_pt, set_en, _, d_pt, d_en = emp
    setor = set_en if L.en else set_pt
    desc = d_en if L.en else d_pt
    canon = f'{SITE}{L.root}{L.t("acoes", "stocks")}/{sl}/'
    hist = sorted(inf['hist'].items())[-30:]
    ult = hist[-1] if hist else None
    titulo = L.t(f'Ações {nome} ({sym}) hoje: notícias, fecho e análise | Daily Alpha', f'{nome} ({sym}) stock today: news, latest close and analysis | Daily Alpha')
    metad = L.t(f'Acompanha as ações da {nome}: como fecharam, as notícias que as mexem e ferramentas para analisar, explicado para principiantes.',
                f'Follow {nome} stock: how it closed, the news moving it and tools to analyse it, explained for beginners.')
    mic = 'XLIS' if bolsa == 'Euronext Lisbon' else ''
    fecho = ''
    if ult:
        v = ult[1]
        fecho = (f'<div class="emp-k"><span>{L.t("Último fecho", "Latest close")}</span><b class="chg {cls(v)}">{"▲" if v > 0 else "▼" if v < 0 else "•"} {L.pct(v)}</b>'
                 f'<small>{L.dia_semana(ult[0]).capitalize()}, {L.dia_mes(ult[0])}</small></div>')
    live = f'<div class="emp-k emp-live" id="live" hidden data-s="{e(sym)}" data-mic="{mic}" data-lab="{L.t("Último fecho", "Last close")}"></div>'
    hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<a href="../">{L.t("Ações", "Stocks")}</a>›<span>{e(nome)}</span></nav>'
            f'<span class="kicker">{e(sym)} · {e(bolsa)} · {e(setor)}</span><h1>{L.t("Ações", "")} {e(nome)}{L.t("", " stock")}</h1><p class="lead">{e(desc)}</p>'
            f'<div class="emp-ks">{fecho}{live}</div><div style="height:30px"></div></div></section>')
    bars = ''
    if len(hist) > 1:
        mx = max(abs(v) for _, v in hist) or 1
        bars = ''.join(f'<span class="eb" title="{L.dia_mes(d)}: {L.pct(v)}"><span class="tp">{f"<i style=\"height:{abs(v)/mx*100:.0f}%\"></i>" if v > 0 else ""}</span>'
                       f'<span class="bt">{f"<i style=\"height:{abs(v)/mx*100:.0f}%\"></i>" if v < 0 else ""}</span></span>' for d, v in hist)
        up = sum(1 for _, v in hist if v > 0)
        bars = (f'<section class="sec"><h2>{L.t("Últimas sessões", "Recent sessions")}</h2><div class="emp-card"><p class="note">'
                + L.t(f'Variação diária nas últimas {len(hist)} sessões: subiu em {up} e desceu em {len(hist) - up}.', f'Daily change over the last {len(hist)} sessions: up on {up} and down on {len(hist) - up}.')
                + f'</p><div class="ebars" role="img" aria-label="{L.t("Variação diária", "Daily change")}">{bars}</div><div class="eb-axis"><span>{L.dia_mes(hist[0][0])}</span><span>{L.dia_mes(hist[-1][0])}</span></div></div></section>')
    chart = (f'<section class="sec" id="echart" hidden data-s="{e(sym)}" data-mic="{mic}"><div class="ec-h"><h2>{L.t("Preço", "Price")}</h2>'
             f'<div class="ec-r" role="group" aria-label="{L.t("Período", "Period")}">' + ''.join(f'<button type="button" data-r="{r}" aria-pressed="{str(r == "1A").lower()}">{L.t(r, r.replace("A", "Y"))}</button>' for r in ('1M', '6M', '1A', '5A')) + '</div></div>'
             f'<div class="emp-card"><p class="ec-ch"></p><div class="ec-svg"></div><div class="ec-ax"></div><div class="ec-k"></div></div></section>')
    news = ''
    if inf['news']:
        items = ''
        for d, i, p, day in inf['news'][:8]:
            if L.en:
                if d not in en_days: continue
                x = ((day.get('en') or {}).get('posts') or [{}] * 50)
                t = (x[i] if i < len(x) else {}).get('titulo') or p['titulo']
                href = f'/en/news/{d}/#n{i + 1}'
            else:
                t = p['titulo']; href = f'/noticias/{d}/#n{i + 1}'
            items += f'<a class="en-i" href="{href}"><span class="en-d">{L.dia_mes(d)}</span><b>{e(t)}</b><span class="en-c">{e(L.cat(p.get("cat", "")))}</span></a>'
        if items:
            news = f'<section class="sec"><h2>{L.t("Nas notícias do Daily Alpha", "In the Daily Alpha news")}</h2><div class="en-list">{items}</div></section>'
    tools = (f'<section class="sec"><h2>{L.t("Analisa esta ação", "Analyse this stock")}</h2><div class="emp-tools">'
             f'<a class="emp-t" href="{L.app}#pesquisa"><b>{L.t("Gráfico e indicadores", "Chart and indicators")}</b><span>{L.t("Preço, moving averages, golden cross e dividendos na app.", "Price, moving averages, golden cross and dividends in the app.")}</span></a>'
             f'<a class="emp-t" href="{L.app}#simuladores"><b>Intrinsic value</b><span>{L.t("Calcula quanto a ação pode valer com seis métodos.", "Work out what the share could be worth with six methods.")}</span></a>'
             f'<a class="emp-t" href="{L.app}#portfolio"><b>{L.t("Juntar ao portfólio", "Add to portfolio")}</b><span>{L.t("Regista a compra e cria um alerta de preço.", "Log the purchase and set a price alert.")}</span></a></div></section>')
    outros = [x for x in EMPRESAS if x[4] == grp and x[0] != sym]
    rel = (f'<section class="sec"><h2>{L.t("Outras empresas", "Other companies")}</h2><div class="chips">' + ''.join(f'<a href="../{x[1]}/">{e(x[2])}</a>' for x in outros)
           + f'<a href="../">{L.t("Ver todas →", "See all →")}</a></div></section>')
    body = hero + f'<main class="wrap">{chart}{bars}{news}{tools}{rel}{cta(L)}</main><script>{EMP_JS}{EMP_CHART_JS}</script>'
    ld = [{'@context': 'https://schema.org', '@type': 'Corporation', 'name': nome, 'tickerSymbol': sym, 'description': desc, 'url': canon},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': L.t('Início', 'Home'), 'item': L.app},
              {'@type': 'ListItem', 'position': 2, 'name': L.t('Ações', 'Stocks'), 'item': f'{SITE}{L.root}{L.t("acoes", "stocks")}/'},
              {'@type': 'ListItem', 'position': 3, 'name': nome, 'item': canon}]}]
    return titulo, metad, canon, body, ld


def gerar_empresas(L, dados, escrever, assets, en_days, hoje_iso):
    if not EMPRESAS: return []
    dias = dados.get('dias') or [dados['hoje']]
    info = empresas_info(dias)
    pasta = L.t('acoes', 'stocks')
    pags = []
    for emp in EMPRESAS:
        a = {'pt-PT': f'{SITE}/acoes/{emp[1]}/', 'en': f'{SITE}/en/stocks/{emp[1]}/'}
        t, d, c, b, ld = pagina_empresa(L, emp, info[emp[0]], None, en_days, a)
        escrever(f'{L.root}{pasta}/{emp[1]}/index.html', base(L, t, d, c, b, ld, assets, '../../', a))
        pags.append((f'{L.root}{pasta}/{emp[1]}/', hoje_iso, 'daily', '0.7', a))
    def card(x):
        h = sorted(info[x[0]]['hist'].items())
        v = h[-1][1] if h else None
        ch = f'<span class="chg {cls(v)}">{"▲" if v > 0 else "▼" if v < 0 else "•"} {L.pct(v)}</span>' if v is not None else ''
        return f'<a class="card" href="{x[1]}/"><span class="emp-sym">{e(x[0])}</span><b>{e(x[2])}</b><span>{e(x[6] if L.en else x[5])}</span>{ch}</a>'
    grupos = ''
    for g, lab in (('psi', L.t('PSI · Bolsa de Lisboa', 'PSI · Lisbon Stock Exchange')), ('eua', L.t('Gigantes dos EUA', 'US giants'))):
        grupos += f'<h2 class="lt">{lab}</h2><div class="cards">' + ''.join(card(x) for x in EMPRESAS if x[4] == g) + '</div>'
    hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<span>{L.t("Ações", "Stocks")}</span></nav>'
            f'<span class="kicker">{len(EMPRESAS)} {L.t("empresas", "companies")}</span><h1>{L.t("Ações: as empresas que acompanhamos", "Stocks: the companies we follow")}</h1>'
            f'<p class="lead">{L.t("As maiores empresas portuguesas e americanas, com o último fecho e as notícias que as mexem.", "The biggest Portuguese and US companies, with their latest close and the news moving them.")}</p></div></section>')
    a = {'pt-PT': f'{SITE}/acoes/', 'en': f'{SITE}/en/stocks/'}
    escrever(f'{L.root}{pasta}/index.html', base(L, L.t('Ações portuguesas e americanas: notícias e fecho | Daily Alpha', 'Portuguese and US stocks: news and latest close | Daily Alpha'),
             L.t('As ações do PSI e as maiores empresas dos EUA, com o último fecho e as notícias que as mexem, explicadas para principiantes.', 'PSI stocks and the biggest US companies, with their latest close and the news moving them, explained for beginners.'),
             f'{SITE}{L.root}{pasta}/', hero + f'<main class="wrap">{grupos}{cta(L)}</main>', [], assets, '../', a))
    pags.append((f'{L.root}{pasta}/', hoje_iso, 'daily', '0.7', a))
    return pags

def gerar_lang(L, dados, out, assets, escrever=None):
    """Gera as páginas de uma língua. Devolve [(caminho, data, freq, prioridade, alternativa)]."""
    if escrever is None:
        escrever = lambda path, txt: (os.makedirs(os.path.dirname(path), exist_ok=True), open(path, 'w', encoding='utf8').write(txt))
    hoje_iso = max([dd['data'] for dd in (dados.get('dias') or [dados['hoje']])] + list(dados['resumos'].keys()))
    chave = lambda s: unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()
    pt_root = f'{SITE}/'; en_root = f'{SITE}/en/'
    dias_full = dados.get('dias') or [dados['hoje']]
    resumos = dict(dados['resumos'])
    for dd in dias_full: resumos.setdefault(dd['data'], dd['resumo'])
    datas = sorted(resumos.keys(), reverse=True)
    # dias completos e resumos na língua pedida
    if L.en:
        completos = {}
        for dd in dias_full:
            x = dia_en(dd)
            if x: completos[dd['data']] = x
        res_l = dict(dados.get('resumos_en') or {})
        for iso, x in completos.items(): res_l[iso] = x['resumo']
        datas = sorted(res_l.keys(), reverse=True)
    else:
        completos = {dd['data']: dd for dd in dias_full}
        res_l = resumos
    en_days = {dd['data'] for dd in dias_full if dia_en(dd)}
    existe = lambda d: d in completos
    # termos
    termos = []
    for t in dados['termos']:
        if L.en:
            n, df = termo_en(t['p'], t.get('pe'), t.get('de'))
            if not n or not df: continue
            termos.append({'p': n, 'def': df, 'd': t['d'], 'orig': t['p']})
        else:
            termos.append({'p': termo_pt(t['p']), 'def': t['def'], 'd': t['d'], 'orig': t['p']})
    termos.sort(key=lambda t: chave(t['p']))
    slugs = {t['orig']: slug(t['p']) for t in termos}
    slug_pt = {t['p']: slug(termo_pt(t['p'])) for t in dados['termos']}
    slug_en = {}
    for t in dados['termos']:
        n, df = termo_en(t['p'], t.get('pe'), t.get('de'))
        if n and df: slug_en[t['p']] = slug(n)
    paginas = []

    def alt_day(iso):
        a = {'pt-PT': f'{pt_root}noticias/{iso}/'}
        if iso in en_days: a['en'] = f'{en_root}news/{iso}/'
        return a

    def alt_term(orig):
        a = {'pt-PT': f'{pt_root}glossario/{slug_pt[orig]}/'}
        if orig in slug_en: a['en'] = f'{en_root}glossary/{slug_en[orig]}/'
        return a

    rel_day = '../../' if not L.en else '../../'
    for iso, dia in completos.items():
        i = datas.index(iso)
        prev_d = datas[i + 1] if i + 1 < len(datas) else None
        next_d = datas[i - 1] if i > 0 else None
        orig_t = None
        for dd in dias_full:
            if dd['data'] == iso: orig_t = (dd.get('termo') or {}).get('palavra')
        ts = slugs.get(orig_t, '')
        if not ts and orig_t:
            # termo do dia que ainda não está na lista do glossário
            ts = slug(termo_pt(orig_t)) if not L.en else ''
        t, d, c, b, ld = pagina_dia(L, dia, prev_d, next_d, existe, ts, alt_day(iso))
        escrever(f'{out}{L.root}{L.news}/{iso}/index.html', base(L, t, d, c, b, ld, assets, rel_day, alt_day(iso)))
        paginas.append((f'{L.root}{L.news}/{iso}/', iso, 'daily', '0.8', alt_day(iso)))

    # arquivo
    meses = {}
    for iso in datas: meses.setdefault(iso[:7], []).append(iso)
    blocos = ''
    for ym, isos in meses.items():
        y, m = ym.split('-')
        blocos += f'<h2 class="month">{L.mes(int(m)).capitalize()} {L.t("de ", "")}{y}</h2><div class="arch">'
        for iso in isos:
            dd = datetime.date.fromisoformat(iso)
            r = frases(res_l[iso]); r = r[0] if r else res_l[iso]
            inner = (f'<div class="dd"><b>{dd.day}</b><span>{L.dia_semana(iso)}</span></div><p>{e(r)}</p>'
                     + (f'<span class="more">{L.t("Ler as notícias →", "Read the news →")}</span>' if existe(iso) else f'<span class="more">{L.t("Resumo do dia", "Summary only")}</span>'))
            blocos += f'<a class="day hot" href="{iso}/">{inner}</a>' if existe(iso) else f'<div class="day soon">{inner}</div>'
        blocos += '</div>'
    if not datas:
        blocos = f'<p class="lead" style="padding:20px 0">{L.t("Ainda não há dias neste arquivo.", "The English news archive starts with the next daily update. Until then, the news is available in Portuguese.")}</p>'
    hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<span>{L.t("Notícias", "News")}</span></nav>'
            f'<span class="kicker">{L.t("Arquivo", "Archive")} · {len(datas)} {L.t("dias", "days")}</span><h1>{L.t("Notícias da bolsa, dia a dia", "Stock market news, day by day")}</h1><p class="lead">{L.t("O resumo de cada dia nos mercados, explicado para quem está a começar.", "A summary of each day in the markets, explained for beginners.")}</p></div></section>')
    a_news = {'pt-PT': f'{pt_root}noticias/', 'en': f'{en_root}news/'}
    escrever(f'{out}{L.root}{L.news}/index.html', base(L, L.t('Notícias da bolsa, dia a dia | Daily Alpha', 'Stock market news, day by day | Daily Alpha'),
             L.t('Arquivo diário das notícias dos mercados de ações, explicadas em português para quem está a começar a investir.', 'A daily archive of stock market news, explained in plain English for people starting to invest.'),
             f'{SITE}{L.root}{L.news}/', hero + f'<main class="wrap" style="padding-top:34px">{blocos}{cta(L)}</main>', [], assets, '../', a_news))
    paginas.append((f'{L.root}{L.news}/', datas[0] if datas else hoje_iso, 'daily', '0.7', a_news))

    # glossário
    letras = {}
    for t in termos: letras.setdefault(chave(t['p'])[0].upper(), []).append(t)
    pal = ['#2563eb', '#0f8a5f', '#7c3aed', '#c2410c', '#0e7490', '#be185d', '#a16207']
    grupos = ''
    for n, (Lt, ts) in enumerate(letras.items()):
        grupos += f'<section class="grp" id="l-{Lt}"><h2 class="lt">{Lt}</h2><div class="cards">' + ''.join(
            f'<a class="card" href="{slugs[t["orig"]]}/" data-q="{e(chave(t["p"] + " " + t["def"]))}"><span class="av" style="background:{pal[n % len(pal)]}">{e(t["p"][0])}</span>'
            f'<b>{e(t["p"])}</b><span>{e((frases(t["def"]) or [t["def"]])[0])}</span></a>' for t in ts) + '</div></section>'
    hoje_t = max(termos, key=lambda t: t['d'])
    lupa = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>'
    hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<span>{L.t("Glossário", "Glossary")}</span></nav>'
            f'<span class="kicker">{len(termos)} {L.t("termos · um novo todos os dias", "terms · a new one every day")}</span><h1>{L.t("Glossário da bolsa", "Stock market glossary")}</h1><p class="lead">{L.t("As palavras da bolsa e da economia, explicadas sem complicações.", "The words of markets and economics, explained without the jargon.")}</p>'
            f'<div class="search">{lupa}<input id="q" type="search" placeholder="{L.t("Procura um termo, ex.: bear market", "Search for a term, e.g. bear market")}" aria-label="{L.t("Procurar no glossário", "Search the glossary")}" autocomplete="off"></div>'
            f'<nav class="letters" aria-label="{L.t("Letras", "Letters")}">' + ''.join(f'<a href="#l-{x}">{x}</a>' for x in letras) + '</nav><div style="height:34px"></div></div></section>')
    today = (f'<a class="today" href="{slugs[hoje_t["orig"]]}/"><span class="ic">Aa</span><div><small>{L.t("Termo de hoje", "Today’s term")}</small><b>{e(hoje_t["p"])}</b><p>{e((frases(hoje_t["def"]) or [hoje_t["def"]])[0])}</p></div>'
             f'<span class="btn pri">{L.t("Ler →", "Read →")}</span></a>')
    body = (hero + f'<main class="wrap">{today}{grupos}<p class="empty" id="none">{L.t("Ainda não temos esse termo. Volta amanhã: todos os dias há um novo.", "We don’t have that term yet. Come back tomorrow: there’s a new one every day.")}</p>{cta(L)}</main>'
            '<script>{const q=document.getElementById("q"),none=document.getElementById("none"),n=s=>s.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"");'
            'q.addEventListener("input",()=>{const v=n(q.value.trim());let k=0;document.querySelectorAll(".card").forEach(a=>{const ok=!v||a.dataset.q.includes(v);a.hidden=!ok;if(ok)k++});'
            'document.querySelectorAll(".grp").forEach(g=>{g.hidden=!g.querySelector(".card:not([hidden])")});none.style.display=k?"none":"block"})}</script>')
    ld = [{'@context': 'https://schema.org', '@type': 'DefinedTermSet', 'name': L.t('Glossário da bolsa Daily Alpha', 'Daily Alpha stock market glossary'), 'url': f'{SITE}{L.root}{L.glos}/', 'inLanguage': L.html_lang,
           'hasDefinedTerm': [{'@type': 'DefinedTerm', 'name': t['p'], 'url': f'{SITE}{L.root}{L.glos}/{slugs[t["orig"]]}/'} for t in termos]}]
    a_glos = {'pt-PT': f'{pt_root}glossario/', 'en': f'{en_root}glossary/'}
    escrever(f'{out}{L.root}{L.glos}/index.html', base(L, L.t('Glossário da bolsa: termos de investimento explicados | Daily Alpha', 'Stock market glossary: investing terms explained | Daily Alpha'),
             L.t('Os termos da bolsa e da economia explicados de forma simples, em português de Portugal, para quem está a começar a investir.', 'Stock market and economics terms explained simply, for people starting to invest.'),
             f'{SITE}{L.root}{L.glos}/', body, ld, assets, '../', a_glos))
    paginas.append((f'{L.root}{L.glos}/', datas[0] if datas else hoje_iso, 'weekly', '0.8', a_glos))

    bulb = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/></svg>'
    alvo = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8" fill="currentColor"/></svg>'
    for k, t in enumerate(termos):
        s = slugs[t['orig']]; nome = t['p']
        if L.en:
            q = nome if re.match(r'^[A-Z]{2}', nome) else nome[0].lower() + nome[1:]
            titulo = f'What is {"an" if q[:1].lower() in "aeiou" and not re.match(r"^[A-Z]{2}", q) else "a" if not re.match(r"^[A-Z]{2}", q) else "the"} {q}? Simple explanation | Daily Alpha'
            h1 = f'What is {"an " if q[:1].lower() in "aeiou" and not re.match(r"^[A-Z]{2}", q) else "a " if not re.match(r"^[A-Z]{2}", q) else ""}{q}?'
            if re.search(r's$', q) and not re.match(r'^[A-Z]{2}', q):
                titulo = f'What are {q}? Simple explanation | Daily Alpha'; h1 = f'What are {q}?'
        else:
            q = nome
            titulo = f'O que é {q}? Explicação simples | Daily Alpha'; h1 = f'O que é {q}?'
        desc = t['def'][:155].rsplit(' ', 1)[0] + '…' if len(t['def']) > 158 else t['def']
        canon = f'{SITE}{L.root}{L.glos}/{s}/'
        fr = frases(t['def']); f1 = fr[0] if fr else t['def']; f2 = ' '.join(fr[1:])
        iso = t['d']; dd = datetime.date.fromisoformat(iso)
        hero = (f'<section class="hero"><div class="wrap"><nav class="crumbs" aria-label="{L.t("Caminho", "Breadcrumb")}"><a href="{L.app}">{L.t("Início", "Home")}</a>›<a href="../">{L.t("Glossário", "Glossary")}</a>›<span>{e(nome)}</span></nav>'
                f'<span class="kicker">{L.t("Glossário da bolsa", "Stock market glossary")}</span><h1>{e(h1)}</h1><div style="height:36px"></div></div></section>')
        facts = (f'<div class="facts"><div class="fact"><span class="ic" style="background:var(--accent)">{bulb}</span><div><h2>{L.t("Em poucas palavras", "In a nutshell")}</h2><p>{e(f1)}</p></div></div>'
                 + (f'<div class="fact"><span class="ic" style="background:#0f8a5f">{alvo}</span><div><h2>{L.t("Porque importa", "Why it matters")}</h2><p>{e(f2)}</p></div></div>' if f2 else '') + '</div>')
        r = frases(res_l.get(iso, '')); r = r[0] if r else ''
        news = ''
        if r:
            news = (f'<section class="sec"><h2>{L.t("Apareceu nas notícias", "In the news")}</h2><div class="news"><div class="cal" aria-hidden="true"><span>{L.mes(dd.month)[:3]}</span><b>{dd.day}</b></div>'
                    f'<div><p>{e(r)}</p>' + (f'<a href="../../{L.news}/{iso}/">{L.t("Ler as notícias de", "Read the news from")} {L.dia_mes(iso)} →</a>' if existe(iso) else '') + '</div></div></section>')
        outros = [termos[(k + j) % len(termos)] for j in (1, 2, 3, 4, -1, -2, -3, -4)]
        rel = f'<section class="sec"><h2>{L.t("Continua a aprender", "Keep learning")}</h2><div class="chips">' + ''.join(f'<a href="../{slugs[o["orig"]]}/">{e(o["p"])}</a>' for o in outros) + f'<a href="../">{L.t("Ver todos →", "See all →")}</a></div></section>'
        ld = [{'@context': 'https://schema.org', '@type': 'DefinedTerm', 'name': nome, 'description': t['def'], 'url': canon, 'inLanguage': L.html_lang, 'inDefinedTermSet': f'{SITE}{L.root}{L.glos}/'},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
                  {'@type': 'ListItem', 'position': 1, 'name': L.t('Início', 'Home'), 'item': L.app},
                  {'@type': 'ListItem', 'position': 2, 'name': L.t('Glossário', 'Glossary'), 'item': f'{SITE}{L.root}{L.glos}/'},
                  {'@type': 'ListItem', 'position': 3, 'name': nome, 'item': canon}]}]
        a = alt_term(t['orig'])
        escrever(f'{out}{L.root}{L.glos}/{s}/index.html', base(L, titulo, desc, canon, hero + f'<main class="wrap">{facts}{news}{rel}{cta(L)}</main>', ld, assets, '../../', a))
        paginas.append((f'{L.root}{L.glos}/{s}/', iso, 'monthly', '0.6', a))
    paginas += gerar_empresas(L, dados, lambda path, txt: escrever(f'{out}{path}', txt), assets, en_days, hoje_iso)
    return paginas


def sitemap(paginas, out, hoje):
    urls = [('/', hoje, 'daily', '1.0', {'pt-PT': f'{SITE}/', 'en': f'{SITE}/?lang=en'})] + paginas
    x = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, d, f, p, alt in urls:
        x.append(f'<url><loc>{SITE}{path}</loc><lastmod>{d}</lastmod><changefreq>{f}</changefreq><priority>{p}</priority>'
                 + ''.join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{html.escape(u)}"/>' for h, u in (alt or {}).items()) + '</url>')
    x.append('</urlset>')
    open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf8').write('\n'.join(x) + '\n')


def gerar(dados, out, assets):
    pags = gerar_lang(Lang('pt'), dados, out, assets) + gerar_lang(Lang('en'), dados, out, assets)
    sitemap(pags, out, max(dados['resumos'].keys()))
    return pags




# ---------------------------------------------------------------------------
# Função da Vercel: gera as páginas a partir das notícias guardadas no Supabase.
# Lê SUPABASE_URL e SUPABASE_ANON_KEY das Environment Variables (já existem no projeto).
# ---------------------------------------------------------------------------
import time, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler

ASSETS = {"icon": "<link rel=\"icon\" type=\"image/png\" href=\"data:image/png;base64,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\"><link rel=\"apple-touch-icon\" href=\"/apple-touch-icon.png\">", "mark": "url(data:image/png;base64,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)"}
_CACHE = {'t': 0, 'pages': None, 'sitemap': None}


def _news():
    url = os.environ.get('SUPABASE_URL', '').rstrip('/')
    key = os.environ.get('SUPABASE_ANON_KEY', '')
    req = urllib.request.Request(f'{url}/rest/v1/site_content?key=eq.news&select=data', headers={'apikey': key, 'Authorization': f'Bearer {key}'})
    with urllib.request.urlopen(req, timeout=10) as r:
        rows = json.loads(r.read().decode('utf8'))
    return rows[0]['data'] if rows else {}


def _dados(n):
    dias = sorted([d for d in n.get('dias') or [] if d.get('data') and d.get('posts')], key=lambda d: d['data'], reverse=True)
    resumos = {d['data']: d.get('resumo', '') for d in dias}
    vistos, termos = set(), []
    ultimo = dias[-1]['data'] if dias else datetime.date.today().isoformat()
    for gl in n.get('glossario') or []:
        if not gl.get('palavra') or not gl.get('definicao'): continue
        k = _norm(gl['palavra'])
        if k in vistos: continue
        vistos.add(k)
        termos.append({'d': gl.get('data') or ultimo, 'p': gl['palavra'], 'def': gl['definicao'], 'pe': gl.get('palavra_en'), 'de': gl.get('definicao_en')})
    for d in dias:
        t = d.get('termo') or {}
        if t.get('palavra') and t.get('definicao') and _norm(t['palavra']) not in vistos:
            vistos.add(_norm(t['palavra']))
            en = (d.get('en') or {}).get('termo') or {}
            termos.append({'d': d['data'], 'p': t['palavra'], 'def': t['definicao'], 'pe': en.get('palavra'), 'de': en.get('definicao')})
    return {'dias': dias, 'hoje': dias[0] if dias else None, 'resumos': resumos, 'termos': termos}


def _absolutos(path, html_txt):
    def fix(m):
        h = m.group(2)
        if re.match(r'^(https?:|mailto:|#|/)', h): return m.group(0)
        return m.group(1) + urllib.parse.urljoin(path, h) + m.group(3)
    parts = re.split(r'(<script\b.*?</script>)', html_txt, flags=re.S)
    return ''.join(x if x.startswith('<script') else re.sub(r'(<a\b[^>]*?\shref=")([^"]*)(")', fix, x) for x in parts)


def construir(n):
    dados = _dados(n)
    pages = {}

    def escrever(path, txt):
        p = path[:-len('index.html')] if path.endswith('index.html') else path
        pages[p] = _absolutos(p, txt)
    pags = []
    if dados['dias']:
        pags = gerar_lang(Lang('pt'), dados, '', ASSETS, escrever) + gerar_lang(Lang('en'), dados, '', ASSETS, escrever)
    x = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, d, f, pr, alt in pags:
        x.append(f'<url><loc>{SITE}{path}</loc><lastmod>{d}</lastmod><changefreq>{f}</changefreq><priority>{pr}</priority>'
                 + ''.join(f'<xhtml:link rel="alternate" hreflang="{h}" href="{html.escape(u)}"/>' for h, u in (alt or {}).items()) + '</url>')
    x.append('</urlset>')
    return pages, '\n'.join(x) + '\n'


def _build():
    if _CACHE['pages'] is None or time.time() - _CACHE['t'] > 300:
        pages, sm = construir(_news())
        _CACHE.update(t=time.time(), pages=pages, sitemap=sm)
    return _CACHE


class handler(BaseHTTPRequestHandler):
    def _send(self, body_only):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        p = '/' + (q.get('p', [''])[0]).strip('/')
        try:
            c = _build()
        except Exception as ex:
            self.send_response(503); self.send_header('Content-Type', 'text/plain; charset=utf-8'); self.send_header('Cache-Control', 'no-store'); self.end_headers()
            if not body_only: self.wfile.write(('Erro ao gerar a página: ' + str(ex)).encode('utf8'))
            return
        if p == '/sitemap-noticias.xml':
            body, ctype = c['sitemap'], 'application/xml; charset=utf-8'
        else:
            body = c['pages'].get(p + '/') if p != '/' else None
            ctype = 'text/html; charset=utf-8'
        if body is None:
            self.send_response(404); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Cache-Control', 'public, s-maxage=300'); self.end_headers()
            if not body_only: self.wfile.write(f'<!doctype html><meta charset="utf-8"><title>Página não encontrada</title><p style="font-family:sans-serif;padding:40px">Esta página não existe. <a href="{SITE}/">Voltar ao Daily Alpha</a></p>'.encode('utf8'))
            return
        b = body.encode('utf8')
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'public, s-maxage=600, stale-while-revalidate=86400')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        if not body_only: self.wfile.write(b)

    def do_GET(self):
        self._send(False)

    def do_HEAD(self):
        self._send(True)
