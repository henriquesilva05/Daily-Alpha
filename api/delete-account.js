// Apagar a conta: só a própria pessoa, com sessão iniciada.
// Apaga a foto de perfil e depois o utilizador; o portfólio e o contador de IA
// apagam-se sozinhos (on delete cascade em supabase/schema.sql).

function adminHeaders(key, json) {
  // As chaves novas (sb_secret_...) vão só no cabeçalho apikey; as antigas (JWT) também no Authorization.
  const h = { apikey: key };
  if (!String(key).startsWith('sb_secret_')) h.Authorization = `Bearer ${key}`;
  if (json) h['Content-Type'] = 'application/json';
  return h;
}

async function userFromToken(url, anon, token) {
  const r = await fetch(`${url}/auth/v1/user`, { headers: { apikey: anon, Authorization: `Bearer ${token}` } });
  if (!r.ok) return null;
  return r.json();
}

async function deleteAvatars(url, key, uid) {
  // Lista os ficheiros da pasta da pessoa no bucket "avatars" e apaga-os.
  const r = await fetch(`${url}/storage/v1/object/list/avatars`, {
    method: 'POST',
    headers: adminHeaders(key, true),
    body: JSON.stringify({ prefix: uid, limit: 100, offset: 0 })
  });
  if (!r.ok) return;
  const items = await r.json().catch(() => []);
  const names = (Array.isArray(items) ? items : []).filter(i => i && i.name && i.id).map(i => `${uid}/${i.name}`);
  if (!names.length) return;
  await fetch(`${url}/storage/v1/object/avatars`, {
    method: 'DELETE',
    headers: adminHeaders(key, true),
    body: JSON.stringify({ prefixes: names })
  });
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') { res.status(405).json({ error: 'method' }); return; }
  const url = process.env.SUPABASE_URL, anon = process.env.SUPABASE_ANON_KEY, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !anon || !key) { res.status(503).json({ error: 'not_configured' }); return; }

  const token = String(req.headers.authorization || '').replace(/^Bearer\s+/i, '');
  if (!token) { res.status(401).json({ error: 'not_granted' }); return; }
  const user = await userFromToken(url, anon, token).catch(() => null);
  if (!user || !user.id) { res.status(401).json({ error: 'not_granted' }); return; }

  try {
    await deleteAvatars(url, key, user.id).catch(() => {});
    const r = await fetch(`${url}/auth/v1/admin/users/${encodeURIComponent(user.id)}`, {
      method: 'DELETE',
      headers: adminHeaders(key, false)
    });
    if (!r.ok && r.status !== 404) {
      const detail = (await r.text().catch(() => '')).slice(0, 200);
      console.error('delete-account falhou', r.status, detail);
      res.status(502).json({ error: 'upstream' });
      return;
    }
    res.status(200).json({ ok: true });
  } catch (e) {
    console.error('delete-account erro', e);
    res.status(502).json({ error: 'upstream' });
  }
}
