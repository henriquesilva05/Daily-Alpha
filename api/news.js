// /api/news -> as notícias do site ({dias, glossario, agenda}), servidas a partir do próprio domínio.
// Assim o telemóvel não precisa de abrir uma ligação nova ao Supabase para mostrar a página inicial,
// e a CDN da Vercel guarda a resposta durante 2 minutos (as notícias mudam uma vez por dia).
export default async function handler(req, res) {
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_ANON_KEY;
  if (!url || !key) { res.status(500).json({ error: 'config' }); return; }
  try {
    const r = await fetch(`${url}/rest/v1/site_content?key=eq.news&select=data`, { headers: { apikey: key, Authorization: `Bearer ${key}` } });
    if (!r.ok) { res.status(502).json({ error: 'upstream' }); return; }
    const rows = await r.json();
    const data = rows && rows[0] ? rows[0].data : null;
    if (!data) { res.status(404).json({ error: 'empty' }); return; }
    res.setHeader('Cache-Control', 'public, max-age=0, s-maxage=120, stale-while-revalidate=600');
    res.setHeader('Content-Type', 'application/json; charset=utf-8');
    res.status(200).send(JSON.stringify(data));
  } catch (e) {
    res.status(502).json({ error: 'upstream' });
  }
}
