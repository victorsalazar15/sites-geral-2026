/* ===== main.js (refeito com i18n, sem mudar funcionalidades) ===== */

let especialistaAtual = null;
let contatosCache = [];
let contatosUsados = [];
let listaEspecialistas = [];

/* ---- i18n helper (usa I18N.t se existir; fallback PT-BR) ---- */
const __i18nFallback = {
  'modal.alerts.need_course': 'Digite o nome do curso.',
  'modal.alerts.contact_invalid': 'Preencha corretamente seu meio de contato.',
  'modal.alerts.save_error': 'Erro ao salvar seu contato. Tente novamente.',
  'modal.title': 'Fale com um Especialista',
  'modal.msg_template': 'Olá! Vim pelo site https://diretordiploma.com e estou interessado no curso "{curso}". Pode me dar mais informações?',

  'errors.no_experts': 'Nenhum especialista disponível.',
  'errors.no_whatsapp': 'Este especialista não tem WhatsApp.',
  'errors.no_telegram': 'Este especialista não tem Telegram.',
  'errors.no_email': 'Este especialista não tem e-mail.',
  'errors.send_failed': 'Erro ao enviar. Tente novamente.',
  'errors.unexpected': 'Erro inesperado. Tente novamente.',
  'errors.no_contacts': 'Nenhum contato disponível.',

  'services.none': 'Nenhum vídeo encontrado.',
  'services.notsupported': 'Seu navegador não suporta vídeo.',
  'services.load_error': 'Erro ao carregar os vídeos.',
  'services.untitled': 'Sem título',

  'cta.button': 'Fale agora'
};

function t(key, vars = {}) {
  let base = (window.I18N && typeof window.I18N.t === 'function')
    ? window.I18N.t(key, vars)
    : (__i18nFallback[key] || key);

  for (const k in vars) {
    base = String(base).replaceAll(`{${k}}`, vars[k]);
  }
  return base;
}

/* ---- Ano no rodapé ---- */
const elAno = document.getElementById('ano-atual');
if (elAno) elAno.textContent = new Date().getFullYear();

/* ---- Menu Responsivo ---- */
function abrirMenu() {
  document.getElementById('menu-lateral')?.classList.add('ativo');
  document.getElementById('overlay')?.classList.add('ativo');
}
function fecharMenu() {
  document.getElementById('menu-lateral')?.classList.remove('ativo');
  document.getElementById('overlay')?.classList.remove('ativo');
}
window.abrirMenu = abrirMenu;
window.fecharMenu = fecharMenu;

// Fecha no ESC (opcional, mas útil)
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') fecharMenu();
});

/* ---- Modal ---- */
const btnCta = document.getElementById('cta-button');
const popupOverlay = document.getElementById('popup-overlay');
const popupForm = document.getElementById('popup-form');
const btnFecharPopup = document.getElementById('fechar-popup');

function abrirPopup() {
  popupOverlay?.classList.add('active');
  popupForm?.classList.add('active');
}
function fecharPopup() {
  popupOverlay?.classList.remove('active');
  popupForm?.classList.remove('active');
}
window.abrirPopup = abrirPopup;

btnCta?.addEventListener('click', abrirPopup);
popupOverlay?.addEventListener('click', fecharPopup);
btnFecharPopup?.addEventListener('click', fecharPopup);

/* ---- Alternância de meios de contato ---- */
document.querySelectorAll('input[name="meio-contato"]').forEach(radio => {
  radio.addEventListener('change', () => {
    // Esconde/mostra apenas WhatsApp/Telegram; e-mail fica SEMPRE visível
    const campoWhats = document.getElementById('campo-whatsapp');
    const campoTg    = document.getElementById('campo-telegram');
    const tipo = radio.value;

    if (campoWhats)  campoWhats.style.display = (tipo === 'whatsapp') ? 'block' : 'none';
    if (campoTg)     campoTg.style.display    = (tipo === 'telegram') ? 'block' : 'none';

    // Garante e-mail sempre visível
    const campoMail = document.getElementById('campo-email');
    if (campoMail) campoMail.style.display = 'block';
  });
});

/* ---- Abrir popup pelos botões dos especialistas do carrossel ---- */
document.addEventListener('click', (event) => {
  if (event.target.classList.contains('btn-contato')) {
    abrirPopup();
  }
});

/* ================================================================
   ENVIO DO FORMULÁRIO (iOS-safe p/ WhatsApp + normalização)
================================================================ */
const btnEnviarContato = document.getElementById('enviar-contato');

function isIOS(){
  return /iPad|iPhone|iPod/.test(navigator.userAgent);
}

// tenta deduzir o DDI pelo idioma/país do navegador (fallback BR=55)
function guessDDI(){
  try {
    const l = (navigator.language || '').toLowerCase(); // ex: pt-br, es-ar, en-us
    const cc = (l.split('-')[1] || '').toUpperCase();   // BR, AR, US...
    const MAP = {
      BR:'55', PT:'351', ES:'34', MX:'52', AR:'54', CO:'57', CL:'56', PE:'51',
      US:'1',  CA:'1',   GB:'44', IE:'353', AU:'61', NZ:'64', IT:'39'
    };
    if (MAP[cc]) return MAP[cc];

    // fallback por idioma sem região
    if (l.startsWith('pt')) return '55';
    if (l.startsWith('es')) return '34';
    if (l.startsWith('en')) return '1';
    if (l.startsWith('it')) return '39';
  } catch(_) {}
  return '55';
}

// só dígitos; se não tiver DDI, usa guessDDI()
function normalizePhone(raw, defaultCountry){
  if(!raw) return '';
  let n = String(raw).replace(/\D+/g,'');
  const ddi = (defaultCountry || guessDDI());
  if (n.length <= 11) n = ddi + n;
  return n;
}

function buildWhatsappE164() {
  const raw = document.getElementById('whatsapp')?.value.trim() || '';
  return normalizePhone(raw, guessDDI());
}

// 🔒 evita múltiplos disparos por clique duplo

btnEnviarContato?.addEventListener('click', async function (e) {
  e.preventDefault();
  let conversionSent = false;

  // 🔹 Dados do formulário
  const curso    = document.getElementById('curso')?.value.trim() || '';
  const meio     = document.querySelector('input[name="meio-contato"]:checked')?.value;
  const whatsapp = document.getElementById('whatsapp')?.value.trim() || '';
  const telegram = document.getElementById('telegram')?.value.trim() || '';
  const email    = document.getElementById('email')?.value.trim() || '';

  if (!curso) {
    alert(t('modal.alerts.need_course'));
    return;
  }

  // 🔹 Payload
  const dados = {
    curso,
    whatsapp: meio === 'whatsapp' ? buildWhatsappE164() : '',
    telegram: meio === 'telegram' ? telegram : '',
    email: email || ''
  };

  if (!dados[meio]) {
    alert(t('modal.alerts.contact_invalid'));
    return;
  }

  // 🔹 Dados extras (não críticos)
  try {
    dados.lead_lang_client = (navigator.language || '').toLowerCase();
    dados.tz_client = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  } catch (_) {}

  // 🔹 Busca especialista (com tracking vindo do banco)
  let especialista = window.__ESPECIALISTA_ASSIGN__ || null;

  if (!especialista || !especialista.id) {
    try {
      const r = await fetch('/especialista_rr', { cache: 'no-store' });
      if (r.ok) especialista = await r.json();
    } catch (_) {}
  }

  if (!especialista || !especialista.id) {
    alert(t('errors.no_experts'));
    return;
  }

  dados.especialista_id = especialista.id;

  // 🔹 Salva lead
  try {
    const salvar = await fetch('/salvar_contato', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(dados)
    });

    if (!salvar.ok) {
      alert(t('modal.alerts.save_error'));
      return;
    }

  } catch (err) {
    console.error('Erro ao salvar:', err);
    alert(t('errors.unexpected'));
    return;
  }

  // 🔥 MENSAGEM
  const msg = encodeURIComponent(t('modal.msg_template', { curso }));

  // 🔥 CONVERSÃO (100% vindo do banco)
  function dispararConversao() {
    if (conversionSent) return;
    conversionSent = true;

    try {
      if (typeof gtag !== "function") {
        console.warn("gtag não carregado");
        return;
      }

      if (!especialista.google_ads_id || !especialista.google_ads_label) {
        console.warn("⚠️ Tracking não veio do banco");
        return; // ok, mas você sabe que falhou
      }

      gtag('event', 'conversion', {
        send_to: `${especialista.google_ads_id}/${especialista.google_ads_label}`,
        value: meio === 'whatsapp' ? 2 : 1, // exemplo: WhatsApp vale mais que Telegram/E-mail
        currency: 'BRL'
      });

    } catch (err) {
      console.error("Erro ao disparar conversão:", err);
    }
  }

  // 🔹 Ação por canal
  if (meio === 'whatsapp') {
    const numero = normalizePhone(especialista.whatsapp || '');

    if (!numero) {
      alert(t('errors.no_whatsapp'));
      return;
    }

    dispararConversao();

    const link = `https://wa.me/${numero}?text=${msg}`;

    setTimeout(() => {
      isIOS()
        ? (location.href = link)
        : window.open(link, '_blank', 'noopener');
    }, 300);

  } else if (meio === 'telegram') {
    const tg = (especialista.telegram || '').trim();

    if (!tg) {
      alert(t('errors.no_telegram'));
      return;
    }

    dispararConversao();

    const link = `https://t.me/${tg}`;

    setTimeout(() => {
      isIOS()
        ? (location.href = link)
        : window.open(link, '_blank', 'noopener');
    }, 300);

  } else if (meio === 'email') {
    const mail = (especialista.email || '').trim();

    if (!mail) {
      alert(t('errors.no_email'));
      return;
    }

    dispararConversao();

    const subject = encodeURIComponent(t('modal.title'));
    const link = `mailto:${mail}?subject=${subject}&body=${msg}`;

    isIOS()
      ? (location.href = link)
      : window.open(link, '_self');
  }

  fecharPopup();
});

/* =================================================================
   CARREGAMENTO DE ESPECIALISTAS + CARROSSEL
================================================================= */
(async () => {
  // 1) Monta o carrossel com TODOS (visual)
  try {
    const res = await fetch('/especialistas');
    const data = await res.json();
    listaEspecialistas = Array.isArray(data) ? data : []; // <-- atualiza a global
    const containerPai = document.getElementById('especialistas-container');
    if (containerPai) {
      containerPai.innerHTML = '';

      const faixa = document.createElement('div');
      faixa.className = 'carrossel-especialistas';

      for (let i = 0; i < 2; i++) {
        listaEspecialistas.forEach(e => {
          const div = document.createElement('div');
          div.className = 'especialista';
          div.innerHTML = `
            <img class="foto-especialista" src="${e.foto || ''}" alt="${(e.nome || '').replace(/"/g, '&quot;')}">
            <h3>${e.nome || ''}</h3>
          `;
          faixa.appendChild(div);
        });
      }

      containerPai.appendChild(faixa);

      const linhaBotao = document.createElement('div');
      linhaBotao.className = 'botao-fale-container';
      linhaBotao.innerHTML = `<button class="btn-contato-unico">${typeof t === 'function' ? t('cta.button') : 'Falar agora'}</button>`;
      containerPai.appendChild(linhaBotao);

      let offset = 0;
      const velocidade = 0.4;
      function animarEspecialistas() {
        offset -= velocidade;
        if (Math.abs(offset) >= faixa.scrollWidth / 2) offset = 0;
        faixa.style.transform = `translateX(${offset}px)`;
        requestAnimationFrame(animarEspecialistas);
      }
      faixa.style.willChange = 'transform';
      faixa.style.transition = 'none';
      faixa.style.display = 'flex';
      faixa.style.gap = '20px';
      faixa.style.position = 'relative';
      requestAnimationFrame(animarEspecialistas);
    }
  } catch (_) {}

  // 2) Busca o vendedor atribuído via round-robin e guarda no localStorage
  const STORAGE_KEY = 'especialista_id';
  let assigned = null;

  async function getAssigned() {
    try {
      // opcional: se quiser evitar requisição se já tiver ID salvo
      const cachedId = localStorage.getItem(STORAGE_KEY);
      const r = await fetch('/especialista_rr', { cache: 'no-store' });
      const data = await r.json();
      if (data && data.id) {
        assigned = data;
        if (String(cachedId) !== String(data.id)) {
          localStorage.setItem(STORAGE_KEY, String(data.id));
        }
      }
    } catch (_e) {
      // ignora silenciosamente; seu CTA pode cair num fallback
    }
  }

  await getAssigned();

  // 3) Liga o CTA para falar com o vendedor atribuído
  //    Aqui você decide o que fazer: abrir WhatsApp/Telegram, preencher formulário, etc.
  function abrirComEspecialista() {
    if (!assigned) {
      // fallback: mantem comportamento antigo
      document.getElementById('cta-button')?.click();
      return;
    }
    // EXEMPLOS — descomente o que usar:
    // if (assigned.whatsapp) {
    //   const clean = assigned.whatsapp.replace(/\D/g, '');
    //   window.open(`https://wa.me/${clean}`, '_blank');
    //   return;
    // }
    // if (assigned.telegram) {
    //   window.open(assigned.telegram, '_blank');
    //   return;
    // }
    // Default: aciona CTA antigo
    document.getElementById('cta-button')?.click();
  }

  document.querySelector('.btn-contato-unico')?.addEventListener('click', abrirComEspecialista);

  // 4) (Opcional) Deixar o assigned disponível globalmente pra outras partes da página
  window.__ESPECIALISTA_ASSIGN__ = assigned;
})();

/* =================================================================
   VÍDEOS DE SERVIÇOS (agora pede ao backend com ?lang=...)
================================================================= */

// ===== idioma atual (usa i18n.js se disponível, senão <html lang> ou navigator) =====
function getCurrentLang() {
  if (window.I18N && typeof window.I18N.currentLang === 'string') return window.I18N.currentLang;
  const htmlLang = (document.documentElement.getAttribute('lang') || '').trim();
  if (htmlLang) return htmlLang;
  const nav = (navigator.language || navigator.userLanguage || '').trim();
  return nav || 'pt-BR';
}

// ===== normaliza lang para o backend =====
function normalizeLangForAPI() {
  const raw = getCurrentLang().toLowerCase();
  if (raw.startsWith('pt-pt')) return 'pt-PT';
  if (raw.startsWith('es'))    return 'es';
  if (raw.startsWith('en'))    return 'en';
  if (raw.startsWith('it'))    return 'it';
  return 'pt-BR';
}

/* =================================================================
   VÍDEOS DE SERVIÇOS (agora só consome o que o backend decidir)
   ================================================================ */
(() => {
  const langKey = normalizeLangForAPI();
  const url = (langKey && langKey !== 'pt-BR')
    ? `/servicos?lang=${encodeURIComponent(langKey)}`
    : `/servicos`;

  fetch(url)
    .then(res => res.json())
    .then(servicos => {
      const container = document.getElementById('servicos-container');
      if (!container) return;

      container.innerHTML = '';

      if (!Array.isArray(servicos) || servicos.length === 0) {
        container.innerHTML = `<p style="color:#ccc; text-align:center;">${t('services.none')}</p>`;
        return;
      }

      servicos.forEach((s, i) => {
        const titulo = s.titulo || t('services.untitled');
        const descricao = s.descricao || '';
        const arquivo = s.arquivo || '';

        if (!arquivo.endsWith('.mp4')) return;

        const bloco = document.createElement('div');
        bloco.className = 'servico-item';

        const idVideo = `video-servico-${i}`;

        bloco.innerHTML = `
          <h3>${escapeHTML(titulo)}</h3>
          <p>${escapeHTML(descricao)}</p>

          <div class="video-wrapper">
            <video id="${idVideo}" class="servico-video" autoplay muted playsinline loop>
              <source src="/uploads/videos/${encodeURIComponent(arquivo)}" type="video/mp4">
              ${t('services.notsupported')}
            </video>
            <div class="botao-play" onclick="ativarSom('${idVideo}', this)">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 9v6h4l5 5V4L7 9H3z"/>
              </svg>
            </div>
          </div>
        `;

        container.appendChild(bloco);
      });
    })
    .catch(err => {
      console.error('Erro ao carregar vídeos:', err);
      const container = document.getElementById('servicos-container');
      if (container) container.innerHTML = `<p style="color:red;">${t('services.load_error')}</p>`;
    });
})();

// ativa som do vídeo (e esconde o botão) =======================================
function ativarSom(id, botao) {
  const video = document.getElementById(id);
  if (video) {
    video.muted = false;
    video.currentTime = 0;
    video.play().catch(() => {});
    if (botao) botao.style.display = 'none';
  }
}

function escapeHTML(str) {
  return String(str).replace(/[&<>"']/g, match => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;',
    '"': '&quot;', "'": '&#039;'
  })[match] || match);
}

/* =================================================================
   PROVAS SOCIAIS (carrossel)
================================================================= */
fetch('/carrossel_provas')
  .then(res => res.json())
  .then(provas => {
    const carrossel = document.getElementById('carrossel-provas');
    if (!carrossel || !Array.isArray(provas) || provas.length === 0) return;

    const faixa = document.createElement('div');
    faixa.className = 'carrossel-faixa';
    faixa.style.display = 'flex';
    faixa.style.gap = '30px';
    faixa.style.willChange = 'transform';
    faixa.style.transition = 'none';
    faixa.style.position = 'relative';

    for (let i = 0; i < 2; i++) {
      provas.forEach(p => {
        const div = document.createElement('div');
        div.className = 'carrossel-item';
        div.innerHTML = `
          <img src="/uploads/provas/${encodeURIComponent(p.imagem)}" alt="Prova">
          <div class="comentario">“${(p.comentario || '').replace(/"/g, '&quot;')}”</div>
        `;
        faixa.appendChild(div);
      });
    }

    carrossel.innerHTML = '';
    carrossel.appendChild(faixa);

    let offset = 0;
    const velocidade = 0.3;
    function animar() {
      offset -= velocidade;
      if (Math.abs(offset) >= faixa.scrollWidth / 2) offset = 0;
      faixa.style.transform = `translateX(${offset}px)`;
      requestAnimationFrame(animar);
    }
    requestAnimationFrame(animar);
  })
  .catch(err => {
    console.error('Erro ao carregar carrossel:', err);
  });

/* =================================================================
   CONTATOS (cache + sorteio)
================================================================= */
function buscarContatos() {
  return fetch('/contatos')
    .then(res => res.json())
    .then(data => {
      contatosCache = Array.isArray(data) ? data : [];
      contatosUsados = [];
    })
    .catch(() => { contatosCache = []; contatosUsados = []; });
}

function getContatoAleatorio() {
  if (contatosCache.length === 0) return null;

  if (contatosUsados.length === contatosCache.length) {
    contatosUsados = [];
  }

  let contato;
  do {
    contato = contatosCache[Math.floor(Math.random() * contatosCache.length)];
  } while (contatosUsados.includes(contato.id) && contatosUsados.length < contatosCache.length);

  if (contato && !contatosUsados.includes(contato.id)) contatosUsados.push(contato.id);
  return contato || null;
}

// Abre popup e preenche com um contato (mantido)
function abrirPopupComContato() {
  const c = getContatoAleatorio();
  if (!c) {
    alert(t('errors.no_contacts'));
    return;
  }

  const elCurso = document.getElementById('curso');
  const elWhats = document.getElementById('whatsapp');
  const elTg = document.getElementById('telegram');
  const elMail = document.getElementById('email');

  if (elCurso) elCurso.value = '';
  if (elWhats) elWhats.value = c.whatsapp || '';
  if (elTg) elTg.value = c.telegram || '';
  if (elMail) elMail.value = c.email || '';

  const radioWhats = document.querySelector('input[value="whatsapp"]');
  if (radioWhats) radioWhats.checked = true;
  const campoWhats = document.getElementById('campo-whatsapp');
  const campoTg = document.getElementById('campo-telegram');
  const campoMail = document.getElementById('campo-email');
  if (campoWhats) campoWhats.style.display = 'block';
  if (campoTg) campoTg.style.display = 'none';
  if (campoMail) campoMail.style.display = 'none';

  abrirPopup();
}

/* ---- Mantém alternância de campos após DOM pronto (já existia) ---- */
document.addEventListener('DOMContentLoaded', () => {
  // Força e-mail visível no carregamento
  const campoMail = document.getElementById('campo-email');
  if (campoMail) campoMail.style.display = 'block';

  document.querySelectorAll('input[name="meio-contato"]').forEach(radio => {
    radio.addEventListener('change', () => {
      const campoWhats = document.getElementById('campo-whatsapp');
      const campoTg    = document.getElementById('campo-telegram');
      const tipo = radio.value;

      if (campoWhats) campoWhats.style.display = (tipo === 'whatsapp') ? 'block' : 'none';
      if (campoTg)    campoTg.style.display    = (tipo === 'telegram') ? 'block' : 'none';

      if (campoMail)  campoMail.style.display  = 'block';
    });
  });
});
