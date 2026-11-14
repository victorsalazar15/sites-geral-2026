// Worker de manutencao do Diretor Diploma (Cloudflare Workers).
//
// O QUE ELE FAZ
// Deixa toda requisicao passar para a origem, sem tocar em nada. So entra em
// acao quando a origem esta fora: codigo de gateway (502/503/504), codigo da
// propria Cloudflare (520 a 527 e 530) ou falha de conexao. Nesse caso, e so
// para quem pediu uma PAGINA (navegador), devolve a tela de contato pelo
// WhatsApp com o Ray ID — assim o visitante continua conseguindo falar com
// um especialista mesmo com o site fora do ar. Para API, JSON e arquivo
// estatico, devolve o erro REAL da origem, sem disfarce.
//
// FAIL-OPEN, DE PROPOSITO
// Se qualquer coisa AQUI DENTRO quebrar, a requisicao segue para a origem como
// se o worker nao existisse. Um worker de manutencao nunca pode ser o motivo
// de o site cair.
//
// POR QUE 503 E NAO 200
// A pagina sai com status 503 e Retry-After. 200 faria o Google indexar a tela
// de contato no lugar do site; 503 diz "volte depois" e preserva o ranking.
//
// INSTALACAO (painel da Cloudflare)
//   1. Workers & Pages > o worker > Editar codigo: colar este arquivo inteiro.
//   2. Implantar.
//   3. Configuracoes > Dominios e rotas > Adicionar rota:
//        diretordiploma.com/*   e   www.diretordiploma.com/*
//
// SEM DEPENDENCIA EXTERNA
// A pagina nao carrega fonte, CSS nem imagem de fora. Quando ela aparece, e
// porque a origem esta com problema — nada pode depender de outro servidor
// estar no ar.

const CODIGOS_ORIGEM_FORA = new Set([502, 503, 504, 520, 521, 522, 523, 524, 525, 526, 527, 530]);
const RETRY_AFTER_SEGUNDOS = "120";
const WHATSAPP_NUMERO = "5561981935217";
const WHATSAPP_EXIBICAO = "+55 61 98193-5217";
const WHATSAPP_TEXTO = "Ol%C3%A1%21%20Gostaria%20de%20falar%20com%20um%20especialista%20do%20Diretor%20Diploma.";

const EXT_ARQUIVO = /\.(js|mjs|css|map|json|xml|txt|pdf|png|jpe?g|gif|svg|webp|avif|ico|woff2?|ttf|otf|mp4|webm|mp3|zip)$/i;

// Decide se quem pediu quer uma pagina. Navegador manda Accept com text/html;
// fetch de API, app e script normalmente nao. Sem Accept (curl, preview de
// link), vale a extensao do caminho: sem extensao de arquivo, e pagina.
function querPagina(request) {
  if (request.method !== "GET" && request.method !== "HEAD") return false;
  const accept = (request.headers.get("Accept") || "").toLowerCase();
  if (accept.includes("text/html")) return true;
  if (accept === "" || accept === "*/*") {
    const caminho = new URL(request.url).pathname;
    return !EXT_ARQUIVO.test(caminho);
  }
  return false;
}

function escapar(texto) {
  return String(texto).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function paginaContato(request, codigo) {
  // Ray ID: identificador da requisicao na Cloudflare. E o que o suporte pede.
  const rayBruto = request.headers.get("cf-ray") || "";
  const ray = rayBruto.split("-")[0].replace(/[^A-Za-z0-9]/g, "") || "-";
  const colo = (request.cf && request.cf.colo) ? String(request.cf.colo).replace(/[^A-Z]/g, "") : "";
  const refTec = ray + (colo ? " · " + colo : "") + (Number.isInteger(codigo) ? " · " + codigo : "");

  return `<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <meta name="theme-color" content="#0a1733">
  <title>Diretor Diploma - Atendimento direto no WhatsApp</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; }
    html { -webkit-text-size-adjust: 100%; }
    html, body { margin: 0; padding: 0; min-height: 100%; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: #e8edf7;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
      background:
        radial-gradient(1200px 600px at 10% -10%, rgba(56, 189, 248, 0.18), transparent 60%),
        radial-gradient(900px 500px at 110% 10%, rgba(234, 179, 8, 0.12), transparent 60%),
        linear-gradient(160deg, #060f24 0%, #0b1a3a 55%, #060f24 100%);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
    }

    .nav {
      padding: 22px 28px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      max-width: 1180px;
      width: 100%;
      margin: 0 auto;
    }
    .brand {
      display: inline-flex;
      align-items: center;
      gap: 12px;
      color: #ffffff;
      text-decoration: none;
      font-weight: 700;
      letter-spacing: 0.02em;
    }
    .brand-mark {
      width: 38px; height: 38px; border-radius: 10px;
      background: linear-gradient(135deg, #eab308 0%, #f59e0b 100%);
      display: inline-flex; align-items: center; justify-content: center;
      box-shadow: 0 10px 30px rgba(234, 179, 8, 0.25), inset 0 1px 0 rgba(255,255,255,0.4);
    }
    .brand-mark svg { width: 22px; height: 22px; color: #0b1a3a; }
    .brand-text { display: flex; flex-direction: column; line-height: 1.1; }
    .brand-name { font-size: 1.05rem; color: #ffffff; }
    .brand-sub { font-size: 0.72rem; color: #9fb0d3; font-weight: 500; letter-spacing: 0.1em; text-transform: uppercase; }

    .status-pill {
      display: inline-flex; align-items: center; gap: 8px;
      padding: 7px 14px;
      border-radius: 999px;
      background: rgba(34, 197, 94, 0.12);
      border: 1px solid rgba(34, 197, 94, 0.35);
      color: #86efac;
      font-size: 0.78rem;
      font-weight: 600;
      letter-spacing: 0.02em;
    }
    .pulse {
      width: 8px; height: 8px; border-radius: 50%;
      background: #22c55e;
      position: relative;
      box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.6);
      animation: pulse 2s infinite;
    }
    @keyframes pulse {
      0% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.6); }
      70% { box-shadow: 0 0 0 10px rgba(34, 197, 94, 0); }
      100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0); }
    }

    main {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px 24px 60px;
    }
    .shell {
      width: 100%;
      max-width: 1120px;
      display: grid;
      grid-template-columns: 1.1fr 0.9fr;
      gap: 48px;
      align-items: center;
    }

    .hero h1 {
      font-size: clamp(2rem, 4.4vw, 3.1rem);
      line-height: 1.1;
      letter-spacing: -0.02em;
      margin: 0 0 18px;
      color: #ffffff;
      font-weight: 800;
    }
    .hero h1 .accent {
      background: linear-gradient(135deg, #fde047 0%, #f59e0b 100%);
      -webkit-background-clip: text; background-clip: text;
      -webkit-text-fill-color: transparent; color: transparent;
    }
    .hero .lead {
      font-size: 1.08rem;
      color: #c3cde1;
      margin: 0 0 32px;
      max-width: 540px;
    }

    .benefits {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 14px;
      margin: 0 0 36px;
      padding: 0;
      list-style: none;
    }
    .benefits li {
      display: flex;
      align-items: flex-start;
      gap: 12px;
      padding: 14px 16px;
      background: rgba(255, 255, 255, 0.035);
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 12px;
      font-size: 0.92rem;
      color: #d6def0;
    }
    .benefits li .check {
      flex-shrink: 0;
      width: 22px; height: 22px;
      border-radius: 50%;
      background: rgba(34, 197, 94, 0.18);
      color: #4ade80;
      display: inline-flex; align-items: center; justify-content: center;
      margin-top: 1px;
    }
    .benefits li .check svg { width: 13px; height: 13px; }
    .benefits li strong { display: block; color: #ffffff; font-weight: 600; margin-bottom: 2px; }

    .cta-row {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      align-items: center;
    }
    .cta {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 12px;
      background: linear-gradient(135deg, #25d366 0%, #1ebe57 100%);
      color: #052e16;
      text-decoration: none;
      font-weight: 700;
      font-size: 1.08rem;
      padding: 18px 28px;
      border-radius: 14px;
      min-height: 58px;
      border: none;
      cursor: pointer;
      transition: transform 0.15s ease, box-shadow 0.2s ease, filter 0.15s ease;
      box-shadow: 0 16px 40px rgba(37, 211, 102, 0.35), inset 0 1px 0 rgba(255,255,255,0.3);
    }
    .cta:hover, .cta:focus-visible {
      transform: translateY(-2px);
      filter: brightness(1.05);
      box-shadow: 0 20px 48px rgba(37, 211, 102, 0.45), inset 0 1px 0 rgba(255,255,255,0.3);
      outline: none;
    }
    .cta svg { width: 24px; height: 24px; flex-shrink: 0; }
    .cta-note {
      font-size: 0.88rem;
      color: #9fb0d3;
    }
    .cta-note strong { color: #ffffff; }

    .trust {
      display: flex;
      gap: 28px;
      margin-top: 36px;
      flex-wrap: wrap;
      padding-top: 24px;
      border-top: 1px solid rgba(255,255,255,0.08);
    }
    .trust-item .n {
      font-size: 1.5rem;
      font-weight: 800;
      color: #ffffff;
      letter-spacing: -0.01em;
    }
    .trust-item .l {
      font-size: 0.78rem;
      color: #9fb0d3;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }

    .card {
      position: relative;
      background: linear-gradient(160deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0.025) 100%);
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 24px;
      padding: 36px 32px;
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      box-shadow: 0 30px 80px rgba(0,0,0,0.45);
    }
    .card::before {
      content: "";
      position: absolute; inset: 0;
      border-radius: 24px;
      padding: 1px;
      background: linear-gradient(135deg, rgba(234,179,8,0.5), transparent 40%, rgba(56,189,248,0.4));
      -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
      -webkit-mask-composite: xor; mask-composite: exclude;
      pointer-events: none;
    }
    .card h2 {
      margin: 0 0 6px;
      font-size: 1.25rem;
      color: #ffffff;
    }
    .card .sub {
      margin: 0 0 24px;
      color: #c3cde1;
      font-size: 0.92rem;
    }

    .wa-block {
      background: rgba(0,0,0,0.3);
      border: 1px solid rgba(255,255,255,0.08);
      border-radius: 14px;
      padding: 18px;
      display: flex;
      align-items: center;
      gap: 14px;
      margin-bottom: 14px;
    }
    .wa-icon {
      width: 46px; height: 46px; border-radius: 12px;
      background: #25d366;
      display: inline-flex; align-items: center; justify-content: center;
      color: #052e16;
      flex-shrink: 0;
    }
    .wa-icon svg { width: 26px; height: 26px; }
    .wa-info { display: flex; flex-direction: column; min-width: 0; }
    .wa-label { font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: #9fb0d3; font-weight: 600; }
    .wa-number { font-size: 1.15rem; color: #ffffff; font-weight: 700; letter-spacing: 0.01em; }

    .hours {
      display: flex;
      align-items: center;
      gap: 10px;
      color: #c3cde1;
      font-size: 0.9rem;
      padding: 12px 4px 0;
    }
    .hours svg { width: 18px; height: 18px; color: #86efac; flex-shrink: 0; }

    footer {
      padding: 20px 24px 28px;
      text-align: center;
      color: #6b7a99;
      font-size: 0.78rem;
    }
    footer .fline strong { color: #c3cde1; }
    footer .ref {
      margin-top: 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.68rem;
      color: #4b587a;
      opacity: 0.7;
    }

    @media (max-width: 960px) {
      .shell { grid-template-columns: 1fr; gap: 32px; max-width: 640px; }
      .benefits { grid-template-columns: 1fr 1fr; }
      .nav { padding: 18px 22px; }
    }

    @media (max-width: 560px) {
      main { padding: 10px 18px 40px; }
      .nav { padding: 16px 18px; flex-wrap: wrap; }
      .status-pill { font-size: 0.72rem; padding: 6px 11px; }
      .hero .lead { font-size: 1rem; }
      .benefits { grid-template-columns: 1fr; }
      .cta { width: 100%; font-size: 1rem; padding: 16px 20px; }
      .cta-row { gap: 10px; }
      .cta-note { width: 100%; text-align: center; }
      .trust { gap: 20px; justify-content: space-between; }
      .trust-item .n { font-size: 1.25rem; }
      .card { padding: 26px 22px; border-radius: 18px; }
      .wa-number { font-size: 1.05rem; }
      .brand-name { font-size: 1rem; }
      .brand-sub { font-size: 0.65rem; }
    }

    @media (prefers-reduced-motion: reduce) {
      .pulse { animation: none; }
      .cta { transition: none; }
      .cta:hover, .cta:focus-visible { transform: none; }
    }
  </style>
</head>
<body>
  <header class="nav">
    <a href="https://wa.me/${WHATSAPP_NUMERO}" class="brand" rel="noopener">
      <span class="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M22 10v6M2 10l10-5 10 5-10 5z"/>
          <path d="M6 12v5c3 3 9 3 12 0v-5"/>
        </svg>
      </span>
      <span class="brand-text">
        <span class="brand-name">Diretor Diploma</span>
        <span class="brand-sub">Atendimento Oficial</span>
      </span>
    </a>
    <span class="status-pill" role="status" aria-live="polite">
      <span class="pulse" aria-hidden="true"></span>
      Especialista online agora
    </span>
  </header>

  <main>
    <div class="shell">

      <section class="hero">
        <h1>Fale com um <span class="accent">especialista</span> agora pelo WhatsApp</h1>
        <p class="lead">
          O atendimento humano do Diretor Diploma está disponível pelo WhatsApp.
          Tire suas dúvidas, peça seu orçamento e receba todas as informações
          direto com quem entende do assunto - sem espera.
        </p>

        <ul class="benefits">
          <li>
            <span class="check" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </span>
            <span><strong>Atendimento humano</strong>Resposta direto com um especialista</span>
          </li>
          <li>
            <span class="check" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </span>
            <span><strong>Resposta rápida</strong>Em poucos minutos no WhatsApp</span>
          </li>
          <li>
            <span class="check" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </span>
            <span><strong>Sigilo total</strong>Suas informações ficam protegidas</span>
          </li>
          <li>
            <span class="check" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            </span>
            <span><strong>Orçamento sem compromisso</strong>Você decide com todas as informações</span>
          </li>
        </ul>

        <div class="cta-row">
          <a
            class="cta"
            href="https://wa.me/${WHATSAPP_NUMERO}?text=${WHATSAPP_TEXTO}"
            rel="noopener"
            aria-label="Falar com especialista no WhatsApp"
          >
            <svg viewBox="0 0 32 32" aria-hidden="true" fill="currentColor">
              <path d="M16 .5C7.44.5.5 7.44.5 16c0 2.82.74 5.57 2.14 7.99L.5 31.5l7.72-2.02A15.44 15.44 0 0 0 16 31.5C24.56 31.5 31.5 24.56 31.5 16S24.56.5 16 .5zm0 28.1c-2.47 0-4.9-.66-7.03-1.91l-.5-.3-4.58 1.2 1.22-4.46-.33-.52A12.6 12.6 0 0 1 3.4 16C3.4 9.04 9.04 3.4 16 3.4S28.6 9.04 28.6 16 22.96 28.6 16 28.6zm7.26-9.44c-.4-.2-2.35-1.16-2.72-1.3-.36-.13-.63-.2-.9.2-.26.4-1.03 1.3-1.27 1.56-.23.27-.47.3-.86.1-.4-.2-1.68-.62-3.2-1.98a12 12 0 0 1-2.22-2.75c-.23-.4-.03-.6.17-.8.18-.18.4-.47.6-.7.2-.23.26-.4.4-.67.13-.27.07-.5-.03-.7-.1-.2-.9-2.16-1.23-2.96-.33-.78-.66-.67-.9-.68l-.76-.02c-.26 0-.7.1-1.07.5-.37.4-1.4 1.37-1.4 3.34 0 1.97 1.43 3.87 1.63 4.14.2.27 2.82 4.3 6.83 6.03.95.4 1.7.64 2.28.83.96.3 1.83.26 2.52.16.77-.12 2.35-.96 2.68-1.88.33-.93.33-1.72.23-1.88-.1-.17-.37-.27-.77-.47z"/>
            </svg>
            Falar no WhatsApp
          </a>
          <span class="cta-note">
            ou chame no número <strong>${WHATSAPP_EXIBICAO}</strong>
          </span>
        </div>

        <div class="trust">
          <div class="trust-item">
            <div class="n">+10 anos</div>
            <div class="l">de experiência</div>
          </div>
          <div class="trust-item">
            <div class="n">+50 mil</div>
            <div class="l">atendimentos</div>
          </div>
          <div class="trust-item">
            <div class="n">24/7</div>
            <div class="l">suporte humano</div>
          </div>
        </div>
      </section>

      <aside class="card" aria-label="Contato direto">
        <h2>Contato direto</h2>
        <p class="sub">Toque no botão abaixo ou salve o número na sua agenda.</p>

        <a class="wa-block" href="https://wa.me/${WHATSAPP_NUMERO}" rel="noopener" style="text-decoration:none;color:inherit;">
          <span class="wa-icon" aria-hidden="true">
            <svg viewBox="0 0 32 32" fill="currentColor">
              <path d="M16 .5C7.44.5.5 7.44.5 16c0 2.82.74 5.57 2.14 7.99L.5 31.5l7.72-2.02A15.44 15.44 0 0 0 16 31.5C24.56 31.5 31.5 24.56 31.5 16S24.56.5 16 .5zm0 28.1c-2.47 0-4.9-.66-7.03-1.91l-.5-.3-4.58 1.2 1.22-4.46-.33-.52A12.6 12.6 0 0 1 3.4 16C3.4 9.04 9.04 3.4 16 3.4S28.6 9.04 28.6 16 22.96 28.6 16 28.6zm7.26-9.44c-.4-.2-2.35-1.16-2.72-1.3-.36-.13-.63-.2-.9.2-.26.4-1.03 1.3-1.27 1.56-.23.27-.47.3-.86.1-.4-.2-1.68-.62-3.2-1.98a12 12 0 0 1-2.22-2.75c-.23-.4-.03-.6.17-.8.18-.18.4-.47.6-.7.2-.23.26-.4.4-.67.13-.27.07-.5-.03-.7-.1-.2-.9-2.16-1.23-2.96-.33-.78-.66-.67-.9-.68l-.76-.02c-.26 0-.7.1-1.07.5-.37.4-1.4 1.37-1.4 3.34 0 1.97 1.43 3.87 1.63 4.14.2.27 2.82 4.3 6.83 6.03.95.4 1.7.64 2.28.83.96.3 1.83.26 2.52.16.77-.12 2.35-.96 2.68-1.88.33-.93.33-1.72.23-1.88-.1-.17-.37-.27-.77-.47z"/>
            </svg>
          </span>
          <span class="wa-info">
            <span class="wa-label">WhatsApp Oficial</span>
            <span class="wa-number">${WHATSAPP_EXIBICAO}</span>
          </span>
        </a>

        <div class="hours">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="9"/>
            <polyline points="12 7 12 12 15 14"/>
          </svg>
          <span>Atendimento todos os dias, inclusive finais de semana</span>
        </div>
      </aside>

    </div>
  </main>

  <footer>
    <div class="fline"><strong>Diretor Diploma</strong> &middot; Todos os direitos reservados</div>
    <div class="ref">Ref: ${escapar(refTec)}</div>
  </footer>
</body>
</html>`;
}

function respostaContato(request, codigo) {
  return new Response(paginaContato(request, codigo), {
    status: 503,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Retry-After": RETRY_AFTER_SEGUNDOS,
      "Cache-Control": "no-store, no-cache, must-revalidate",
      "X-Robots-Tag": "noindex, nofollow",
      // O codigo real da origem, para quem depurar pelo cabecalho.
      "X-Origem-Status": Number.isInteger(codigo) ? String(codigo) : "sem-conexao",
    },
  });
}

export default {
  async fetch(request) {
    let resposta;
    try {
      resposta = await fetch(request);
    } catch (_) {
      // Nem conectou. Para pagina, tela de contato; para o resto, 503 seco.
      try {
        if (querPagina(request)) return respostaContato(request, null);
      } catch (_e) { /* cai no 503 simples abaixo */ }
      return new Response("Servidor de origem indisponivel.", {
        status: 503,
        headers: {
          "Content-Type": "text/plain; charset=utf-8",
          "Retry-After": RETRY_AFTER_SEGUNDOS,
          "Cache-Control": "no-store",
        },
      });
    }

    // Origem respondeu. Se nao e erro de infraestrutura, passa intacto.
    if (!CODIGOS_ORIGEM_FORA.has(resposta.status)) return resposta;

    // Erro de infraestrutura em requisicao que NAO e pagina: devolve o erro
    // real. Disfarcar 524 de JSON em HTML quebraria o cliente que fez o fetch.
    try {
      if (!querPagina(request)) return resposta;
      return respostaContato(request, resposta.status);
    } catch (_) {
      // Fail-open: se a pagina de contato quebrar, entrega a resposta
      // original da origem. Nunca piorar o que ja esta ruim.
      return resposta;
    }
  },
};
