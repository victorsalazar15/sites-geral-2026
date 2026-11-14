const HTML_MANUTENCAO = `<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>Site em manutenção</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; min-height: 100%; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      background: linear-gradient(160deg, #0f172a 0%, #1e293b 100%);
      color: #e2e8f0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
      line-height: 1.6;
    }
    .card {
      max-width: 520px;
      width: 100%;
      text-align: center;
      padding: 48px 32px;
    }
    .icon {
      width: 64px;
      height: 64px;
      margin: 0 auto 24px;
      border-radius: 50%;
      background: rgba(234, 179, 8, 0.15);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      color: #fde047;
    }
    .icon svg { width: 32px; height: 32px; }
    h1 {
      font-size: 1.75rem;
      font-weight: 700;
      margin: 0 0 16px;
      color: #ffffff;
      letter-spacing: -0.01em;
    }
    p {
      font-size: 1rem;
      color: #cbd5e1;
      margin: 0 0 12px;
    }
    .ref {
      margin-top: 32px;
      padding-top: 20px;
      border-top: 1px solid rgba(255,255,255,0.08);
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.72rem;
      color: #64748b;
    }
    @media (max-width: 480px) {
      .card { padding: 32px 20px; }
      h1 { font-size: 1.4rem; }
      p { font-size: 0.95rem; }
    }
  </style>
</head>
<body>
  <main class="card">
    <div class="icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>
      </svg>
    </div>
    <h1>Site em manutenção</h1>
    <p>Estamos trabalhando para normalizar o acesso.</p>
    <p>Em breve estaremos de volta.</p>
    <div class="ref">Ref: <!--CF_RAY--></div>
  </main>
</body>
</html>`;

export default {
  async fetch(request, env, ctx) {
    try {
      const response = await fetch(request);
      if (response.status >= 500 && response.status < 600) {
        return servirManutencao(request, response.status);
      }
      return response;
    } catch (err) {
      return servirManutencao(request, 503);
    }
  }
};

function servirManutencao(request, status) {
  const rayId = request.headers.get('cf-ray') || '';
  const html = HTML_MANUTENCAO.replace('<!--CF_RAY-->', rayId);
  return new Response(html, {
    status: status,
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}
