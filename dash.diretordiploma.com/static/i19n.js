/* i19n.js — Internationalization engine (en, es, pt-BR, pt-PT)
   - Auto detect (localStorage/geo/IP → country → language)
   - Aplica em: data-i18n, data-i18n-* e data-i18n-attr (placeholder/title/aria-label…)
   - Traduz também o conteúdo DINÂMICO renderizado pelo painel.js (observer + reverse maps)
   - Troca de idioma instantânea via #langSelect ou #langSwitch (persistência em localStorage)
*/
(() => {
  const LS_LANG_KEY = 'i19n.lang';     // 'auto' | 'en' | 'es' | 'pt-BR' | 'pt-PT'
  const DEFAULT_LANG = 'en';

  // ---------------- Country → language mapping ----------------
  const ES_COUNTRIES = new Set(['AR','BO','CL','CO','CR','CU','DO','EC','SV','GQ','GT','HN','MX','NI','PA','PY','PE','PR','ES','UY','VE']);
  const PTBR_COUNTRIES = new Set(['BR']);
  const PTPT_COUNTRIES = new Set(['PT','AO','MZ','CV','GW','ST','TL']);
  function countryToLang(cc) {
    if (!cc) return DEFAULT_LANG;
    if (PTBR_COUNTRIES.has(cc)) return 'pt-BR';
    if (PTPT_COUNTRIES.has(cc)) return 'pt-PT';
    if (ES_COUNTRIES.has(cc))   return 'es';
    return DEFAULT_LANG;
  }

  // ---------------- Dicionários ----------------
  const DICT = {
    'en': {
      'title': 'Client Panel — Progress',
      'header.title': 'Progress Panel',
      'header.realtime': 'Live status',
      'header.lang_label': 'Language',
      'lang.auto': 'Auto',
      'lang.en': 'English',
      'lang.es': 'Español',
      'lang.pt_br': 'Português (Brasil)',
      'lang.pt_pt': 'Português (Portugal)',

      'login.label_email': 'Access with your email',
      'login.placeholder_email': 'your@email.com',
      'login.button': 'Sign in',
      'login.message_default': '',

      'list.title': 'Your Records / Courses',
      'list.empty': 'No process found for this email.',

      'rt.loading': 'Loading…',
      'rt.enter_valid_email': 'Enter a valid email.',
      'rt.error_login': 'Login failed.',
      'rt.connected': 'Connected.',
      'rt.lead_found_autocreate': 'Registration found. Initial process displayed.',
      'rt.no_leads': 'No registration for this email.',
      'rt.connection_error': 'Connection error.',
      'rt.course_or_record': 'Course / Record',
      'rt.progress': 'Progress',
      'rt.completed_at': 'Completed:',
      'rt.started_at': 'Started:',
      'rt.sla': 'SLA',
      'rt.pending': 'Pending',
      'rt.status.completed': 'Completed',
      'rt.status.running': 'In progress',
      'rt.status.pending': 'Pending',
      'rt.status.action_needed': 'Action required',

      'rt.tracking.title': 'Tracking (Correios)',
      'rt.copy': 'Copy',
      'rt.copied': 'Copied!',
      'rt.track': 'Track',
      'rt.expires_in_days': 'Expires in {{n}} day(s)',
      'rt.code_expired': 'Tracking code expired.',

      'rt.count.process_singular': '1 process',
      'rt.count.process_plural': '{{n}} processes',
      'rt.count.lead_singular': '1 registration found',
      'rt.count.lead_plural': '{{n}} registrations found',

      // Etapas
      'step.cadastro': 'Registration received',
      'step.pagamento': 'Guarantee/Counterpayment',
      'step.conf': 'Documentation under review',
      'step.homolog': 'Institutional validation',
      'step.registro': 'Awaiting registry at the competent body',
      'step.propag': 'Document propagation (waiting website release)',
      'step.emissao': 'Issuance in progress',
      'step.qa': 'Quality check',
      'step.disponivel': 'Result/Document available',
      'step.aguard_envio': 'Documentation pending shipment',
      'step.enviado': 'Documentation sent',
      'step.concluido': 'Delivered / Completed',
    },
    'es': {
      'title': 'Panel del Cliente — Progreso',
      'header.title': 'Panel de Progreso',
      'header.realtime': 'Estado en tiempo real',
      'header.lang_label': 'Idioma',
      'lang.auto': 'Automático',
      'lang.en': 'Inglés',
      'lang.es': 'Español',
      'lang.pt_br': 'Portugués (Brasil)',
      'lang.pt_pt': 'Portugués (Portugal)',

      'login.label_email': 'Accede con tu correo',
      'login.placeholder_email': 'tu@correo.com',
      'login.button': 'Entrar',
      'login.message_default': '',

      'list.title': 'Tus Registros / Cursos',
      'list.empty': 'No se encontró ningún proceso para este correo.',

      'rt.loading': 'Cargando…',
      'rt.enter_valid_email': 'Introduce un correo válido.',
      'rt.error_login': 'Fallo en el inicio de sesión.',
      'rt.connected': 'Conectado.',
      'rt.lead_found_autocreate': 'Registro encontrado. Se muestra el proceso inicial.',
      'rt.no_leads': 'No hay registro para este correo.',
      'rt.connection_error': 'Error de conexión.',
      'rt.course_or_record': 'Curso / Registro',
      'rt.progress': 'Progreso',
      'rt.completed_at': 'Completada:',
      'rt.started_at': 'Iniciada:',
      'rt.sla': 'SLA',
      'rt.pending': 'Pendiente',
      'rt.status.completed': 'Completado',
      'rt.status.running': 'En progreso',
      'rt.status.pending': 'Pendiente',
      'rt.status.action_needed': 'Acción necesaria',

      'rt.tracking.title': 'Rastreo (Correios)',
      'rt.copy': 'Copiar',
      'rt.copied': '¡Copiado!',
      'rt.track': 'Rastrear',
      'rt.expires_in_days': 'Expira en {{n}} día(s)',
      'rt.code_expired': 'Código de rastreo caducado.',

      'rt.count.process_singular': '1 proceso',
      'rt.count.process_plural': '{{n}} procesos',
      'rt.count.lead_singular': '1 registro encontrado',
      'rt.count.lead_plural': '{{n}} registros encontrados',

      'step.cadastro': 'Registro recibido',
      'step.pagamento': 'Garantía/Contraprestación',
      'step.conf': 'Documentación en revisión',
      'step.homolog': 'Validación institucional',
      'step.registro': 'En espera de registro en el organismo competente',
      'step.propag': 'Propagación de documentos (esperando liberación en el sitio)',
      'step.emissao': 'Emisión en curso',
      'step.qa': 'Verificación de calidad',
      'step.disponivel': 'Resultado/Documento disponible',
      'step.aguard_envio': 'Documentación pendiente de envío',
      'step.enviado': 'Documentación enviada',
      'step.concluido': 'Entregado / Concluido',
    },
    'pt-BR': {
      'title': 'Painel do Cliente — Progresso',
      'header.title': 'Painel de Progresso',
      'header.realtime': 'Status em tempo real',
      'header.lang_label': 'Idioma',
      'lang.auto': 'Automático',
      'lang.en': 'Inglês',
      'lang.es': 'Espanhol',
      'lang.pt_br': 'Português (Brasil)',
      'lang.pt_pt': 'Português (Portugal)',

      'login.label_email': 'Acesse com seu e-mail',
      'login.placeholder_email': 'seu@email.com',
      'login.button': 'Entrar',
      'login.message_default': '',

      'list.title': 'Seus Registros / Cursos',
      'list.empty': 'Nenhum processo encontrado para este e-mail.',

      'rt.loading': 'Carregando…',
      'rt.enter_valid_email': 'Informe um e-mail válido.',
      'rt.error_login': 'Falha no login.',
      'rt.connected': 'Conectado.',
      'rt.lead_found_autocreate': 'Cadastro encontrado. Processo inicial exibido.',
      'rt.no_leads': 'Nenhum cadastro para este e-mail.',
      'rt.connection_error': 'Erro de conexão.',
      'rt.course_or_record': 'Curso / Registro',
      'rt.progress': 'Progresso',
      'rt.completed_at': 'Concluída:',
      'rt.started_at': 'Iniciada:',
      'rt.sla': 'SLA',
      'rt.pending': 'Pendente',
      'rt.status.completed': 'Concluído',
      'rt.status.running': 'Em andamento',
      'rt.status.pending': 'Pendente',
      'rt.status.action_needed': 'Ação necessária',

      'rt.tracking.title': 'Rastreamento (Correios)',
      'rt.copy': 'Copiar',
      'rt.copied': 'Copiado!',
      'rt.track': 'Rastrear',
      'rt.expires_in_days': 'Expira em {{n}} dia(s)',
      'rt.code_expired': 'Código de rastreio expirado.',

      'rt.count.process_singular': '1 processo',
      'rt.count.process_plural': '{{n}} processo(s)',
      'rt.count.lead_singular': '1 cadastro encontrado',
      'rt.count.lead_plural': '{{n}} cadastros encontrados',

      'step.cadastro': 'Cadastro recebido',
      'step.pagamento': 'Pagamento de garantia/contrapartida',
      'step.conf': 'Documentação em fase de conferência',
      'step.homolog': 'Homologação/Validação institucional',
      'step.registro': 'Aguardando registro no órgão competente',
      'step.propag': 'Propagação de documentos (aguardando liberação no site)',
      'step.emissao': 'Emissão em andamento',
      'step.qa': 'Verificação de qualidade',
      'step.disponivel': 'Resultado/Documento disponível',
      'step.aguard_envio': 'Documentação aguardando envio',
      'step.enviado': 'Documentação Enviada',
      'step.concluido': 'Entregue / Concluído',
    },
    'pt-PT': {
      'title': 'Painel do Cliente — Progresso',
      'header.title': 'Painel de Progresso',
      'header.realtime': 'Estado em tempo real',
      'header.lang_label': 'Idioma',
      'lang.auto': 'Automático',
      'lang.en': 'Inglês',
      'lang.es': 'Espanhol',
      'lang.pt_br': 'Português (Brasil)',
      'lang.pt_pt': 'Português (Portugal)',

      'login.label_email': 'Aceda com o seu e-mail',
      'login.placeholder_email': 'o.seu@email.com',
      'login.button': 'Entrar',
      'login.message_default': '',

      'list.title': 'Os seus Registos / Cursos',
      'list.empty': 'Nenhum processo encontrado para este e-mail.',

      'rt.loading': 'A carregar…',
      'rt.enter_valid_email': 'Indique um e-mail válido.',
      'rt.error_login': 'Falha no início de sessão.',
      'rt.connected': 'Ligado.',
      'rt.lead_found_autocreate': 'Registo encontrado. Processo inicial exibido.',
      'rt.no_leads': 'Nenhum registo para este e-mail.',
      'rt.connection_error': 'Erro de ligação.',
      'rt.course_or_record': 'Curso / Registo',
      'rt.progress': 'Progresso',
      'rt.completed_at': 'Concluída:',
      'rt.started_at': 'Iniciada:',
      'rt.sla': 'SLA',
      'rt.pending': 'Pendente',
      'rt.status.completed': 'Concluído',
      'rt.status.running': 'Em curso',
      'rt.status.pending': 'Pendente',
      'rt.status.action_needed': 'Ação necessária',

      'rt.tracking.title': 'Rastreamento (Correios)',
      'rt.copy': 'Copiar',
      'rt.copied': 'Copiado!',
      'rt.track': 'Rastrear',
      'rt.expires_in_days': 'Expira em {{n}} dia(s)',
      'rt.code_expired': 'Código de rastreio expirado.',

      'rt.count.process_singular': '1 processo',
      'rt.count.process_plural': '{{n}} processos',
      'rt.count.lead_singular': '1 registo encontrado',
      'rt.count.lead_plural': '{{n}} registos encontrados',

      'step.cadastro': 'Registo recebido',
      'step.pagamento': 'Pagamento de garantia/contrapartida',
      'step.conf': 'Documentação em fase de conferência',
      'step.homolog': 'Homologação/Validação institucional',
      'step.registro': 'A aguardar registo no organismo competente',
      'step.propag': 'Propagação de documentos (a aguardar publicação no site)',
      'step.emissao': 'Emissão em curso',
      'step.qa': 'Verificação de qualidade',
      'step.disponivel': 'Resultado/Documento disponível',
      'step.aguard_envio': 'Documentação a aguardar envio',
      'step.enviado': 'Documentação Enviada',
      'step.concluido': 'Entregue / Concluído',
    },
  };

  // ========= Helpers e estado =========
  const state = { lang: DEFAULT_LANG, ready: false };

  function interpolate(str, vars = {}) {
    return String(str).replace(/\{\{\s*(\w+)\s*\}\}/g, (_, k) => (vars[k] ?? ''));
  }
  function t(key, vars) {
    const dict = DICT[state.lang] || DICT[DEFAULT_LANG];
    const base = dict[key] ?? DICT[DEFAULT_LANG][key] ?? key;
    return interpolate(base, vars);
  }
  window.tr = t; // expõe para painel.js se quiser

  // ========= Reverse maps (todas línguas → chave) =========
  // chaves exatas
  const KEYS_EXACT = [
    'rt.course_or_record','rt.progress',
    'rt.status.completed','rt.status.running','rt.status.pending','rt.status.action_needed',
    'rt.tracking.title','rt.copy','rt.copied','rt.track',
    'rt.loading','rt.enter_valid_email','rt.error_login','rt.connected',
    'rt.lead_found_autocreate','rt.no_leads','rt.connection_error',
    'list.empty',
    // todas as etapas:
    'step.cadastro','step.pagamento','step.conf','step.homolog','step.registro',
    'step.propag','step.emissao','step.qa','step.disponivel','step.aguard_envio',
    'step.enviado','step.concluido'
  ];
  // chaves prefixadas (ex.: "Concluída:" / "Completed:")
  const KEYS_PREFIX = ['rt.completed_at', 'rt.started_at'];

  const REVERSE_EXACT = new Map();     // texto localizado -> key
  const REVERSE_PREFIX = [];           // [{text, key}]
  const REVERSE_REGEX = [];            // [{regex, key, hasN}]

  // Constrói reverse de exatos/prefixos
  for (const [lang, dict] of Object.entries(DICT)) {
    for (const k of KEYS_EXACT) {
      const v = dict[k];
      if (v) REVERSE_EXACT.set(String(v), k);
    }
    for (const k of KEYS_PREFIX) {
      const v = dict[k];
      if (v) REVERSE_PREFIX.push({ text: String(v), key: k });
    }
  }

  // Constrói regex reversa para strings com {{n}}
  // Ex.: "Expira em {{n}} dia(s)" → padrão que casa em qualquer idioma e captura o número
  const KEYS_WITH_N = ['rt.count.process_plural','rt.count.lead_plural','rt.expires_in_days'];
  for (const [lang, dict] of Object.entries(DICT)) {
    for (const k of KEYS_WITH_N) {
      const tpl = dict[k];
      if (!tpl) continue;
      const esc = String(tpl).replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\\{\\{\\s*n\\s*\\}\\}/g, '(\\d+)');
      // bordas: início/fim, tolera espaços
      const rx = new RegExp('^\\s*' + esc + '\\s*$', 'i');
      REVERSE_REGEX.push({ regex: rx, key: k, hasN: true });
    }
  }

  // ========= Aplicadores de DOM =========
  function applyDataI18nAttr(el) {
    // Suporta data-i18n-attr="placeholder:rt.login.placeholder|title:rt.head.title"
    const raw = el.getAttribute('data-i18n-attr');
    if (!raw) return;
    raw.split('|').forEach(pair => {
      const [attr, key] = pair.split(':').map(s => s && s.trim());
      if (!attr || !key) return;
      const val = t(key);
      if (val != null) el.setAttribute(attr, val);
    });
  }

  function applyToDOM(root = document) {
    const dict = DICT[state.lang] || DICT[DEFAULT_LANG];

    // texto direto
    root.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.getAttribute('data-i18n');
      if (key && dict[key] != null) el.textContent = t(key);
    });

    // atributos dedicados
    root.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
      const key = el.getAttribute('data-i18n-placeholder');
      if (key && dict[key] != null) el.setAttribute('placeholder', t(key));
    });
    root.querySelectorAll('[data-i18n-title]').forEach(el => {
      const key = el.getAttribute('data-i18n-title');
      if (key && dict[key] != null) el.setAttribute('title', t(key));
    });
    root.querySelectorAll('[data-i18n-aria-label]').forEach(el => {
      const key = el.getAttribute('data-i18n-aria-label');
      if (key && dict[key] != null) el.setAttribute('aria-label', t(key));
    });
    // mapeamento genérico de múltiplos atributos
    root.querySelectorAll('[data-i18n-attr]').forEach(applyDataI18nAttr);

    // <title>
    const titleNodes = root.getElementsByTagName('title');
    if (titleNodes && titleNodes[0]) {
      const el = titleNodes[0];
      const keyAttr = el.getAttribute('data-i18n') || 'title';
      el.textContent = t(keyAttr);
    }

    // contadores (mantém número e troca legenda)
    const countHint = document.getElementById('countHint');
    if (countHint && countHint.textContent) {
      const m = countHint.textContent.match(/(\d+)/);
      if (m) {
        const n = parseInt(m[1], 10);
        countHint.textContent = n === 1 ? t('rt.count.process_singular') : t('rt.count.process_plural', { n });
      }
    }
    const leadHint = document.getElementById('leadHint');
    if (leadHint && leadHint.textContent) {
      const m = leadHint.textContent.match(/(\d+)/);
      if (m) {
        const n = parseInt(m[1], 10);
        leadHint.textContent = n === 1 ? t('rt.count.lead_singular') : t('rt.count.lead_plural', { n });
      }
    }
  }

  // ========= Tradução de nós de texto já renderizados =========
  const INLINE_PT_BASE = [
    { type:'exact',  src:'Curso / Registro',         key:'rt.course_or_record' },
    { type:'exact',  src:'Progresso',                key:'rt.progress' },
    { type:'exact',  src:'Concluído',                key:'rt.status.completed' },
    { type:'exact',  src:'Em andamento',             key:'rt.status.running' },
    { type:'exact',  src:'Pendente',                 key:'rt.status.pending' },
    { type:'exact',  src:'Ação necessária',          key:'rt.status.action_needed' },
    { type:'prefix', src:'Concluída:',               key:'rt.completed_at' },
    { type:'prefix', src:'Iniciada:',                key:'rt.started_at' },
    { type:'exact',  src:'SLA',                      key:'rt.sla' },
    { type:'exact',  src:'Rastreamento (Correios)',  key:'rt.tracking.title' },
    { type:'exact',  src:'Copiar',                   key:'rt.copy' },
    { type:'exact',  src:'Copiado!',                 key:'rt.copied' },
    { type:'exact',  src:'Rastrear',                 key:'rt.track' },
    { type:'regex',  src:/^Expira em\s+(\d+)\s+dia\(s\)$/, key:'rt.expires_in_days', vars:(m)=>({n:m[1]}) },
    { type:'exact',  src:'Código de rastreio expirado.', key:'rt.code_expired' },
    // Etapas base PT (fallback)
    { type:'exact', src:'Cadastro recebido', key:'step.cadastro' },
    { type:'exact', src:'Pagamento de garantia/contrapartida', key:'step.pagamento' },
    { type:'exact', src:'Documentação em fase de conferência', key:'step.conf' },
    { type:'exact', src:'Homologação/Validação institucional', key:'step.homolog' },
    { type:'exact', src:'Aguardando registro no órgão competente', key:'step.registro' },
    { type:'exact', src:'Propagação de documentos (aguardando liberação no site)', key:'step.propag' },
    { type:'exact', src:'Emissão em andamento', key:'step.emissao' },
    { type:'exact', src:'Verificação de qualidade', key:'step.qa' },
    { type:'exact', src:'Resultado/Documento disponível', key:'step.disponivel' },
    { type:'exact', src:'Documentação aguardando envio', key:'step.aguard_envio' },
    { type:'exact', src:'Documentação Enviada', key:'step.enviado' },
    { type:'exact', src:'Entregue / Concluído', key:'step.concluido' },
  ];

  function translateTextNode(node) {
    if (!node || node.nodeType !== Node.TEXT_NODE) return;
    const origRaw = node.nodeValue;
    const orig = origRaw.trim();
    if (!orig) return;

    // 1) Mapa reverso (qualquer idioma → chave)
    const keyExact = REVERSE_EXACT.get(orig);
    if (keyExact) { node.nodeValue = t(keyExact); return; }

    // 2) Prefixo reverso (ex.: "Completed:" / "Completada:" / "Concluída:")
    for (const { text, key } of REVERSE_PREFIX) {
      if (orig.startsWith(text)) {
        const rest = orig.slice(text.length).trim();
        node.nodeValue = `${t(key)} ${rest}`.trim();
        return;
      }
    }

    // 3) Regex reverso para frases com número ({{n}})
    for (const { regex, key, hasN } of REVERSE_REGEX) {
      const m = orig.match(regex);
      if (m) {
        node.nodeValue = hasN ? t(key, { n: m[1] }) : t(key);
        return;
      }
    }

    // 4) Fallback: regras PT baseline (mantém compatibilidade)
    for (const rule of INLINE_PT_BASE) {
      if (rule.type === 'exact') {
        if (orig === rule.src) { node.nodeValue = t(rule.key); return; }
      } else if (rule.type === 'prefix') {
        if (orig.startsWith(rule.src)) {
          const rest = orig.slice(rule.src.length).trim();
          node.nodeValue = `${t(rule.key)} ${rest}`.trim();
          return;
        }
      } else if (rule.type === 'regex') {
        const m = orig.match(rule.src);
        if (m) { node.nodeValue = t(rule.key, rule.vars ? rule.vars(m) : {}); return; }
      }
    }
  }

  function walkAndTranslate(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
    const nodes = [];
    let n;
    while ((n = walker.nextNode())) nodes.push(n);
    nodes.forEach(translateTextNode);
  }

  // ---------- Observer com pausa/retomada ----------
  let obs;
  function safeApply(fn) {
    if (!obs) { fn(); return; }
    obs.disconnect();
    try { fn(); } finally {
      setTimeout(() => {
        obs.observe(document.documentElement, { childList:true, subtree:true /* characterData off por performance */ });
      }, 0);
    }
  }

  // ========= Resolução de idioma + seletor =========
  async function detectCountry() {
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), 3500);
    try {
      const r = await fetch('/detect_ip', {
        method:'POST',
        headers:{ 'Content-Type':'application/json' },
        credentials:'same-origin',
        body:'{}',
        signal: ctrl.signal,
      });
      if (!r.ok) throw 0;
      const j = await r.json();
      const cc = (j.countryCode || j.country || j.country_code || j.cc || '').toString().toUpperCase();
      return cc || null;
    } catch { return null; }
    finally { clearTimeout(to); }
  }

  function browserLangToCode() {
    const nav = (navigator.language || navigator.userLanguage || '').toLowerCase();
    if (nav.startsWith('pt-br')) return 'pt-BR';
    if (nav.startsWith('pt'))    return 'pt-PT';
    if (nav.startsWith('es'))    return 'es';
    return 'en';
  }

  async function resolveInitialLang() {
    const chosen = localStorage.getItem(LS_LANG_KEY);
    if (chosen && chosen !== 'auto') return chosen;
    const cc = await detectCountry();
    if (cc) return countryToLang(cc);
    return browserLangToCode() || DEFAULT_LANG;
  }

  function getLangSelect() {
    return document.getElementById('langSelect') || document.getElementById('langSwitch') || null;
  }

  function setLang(lang) {
    state.lang = (DICT[lang] ? lang : DEFAULT_LANG);
    document.documentElement.setAttribute('lang', state.lang);

    const sel = getLangSelect();
    if (sel && sel.value !== lang && (lang === 'auto' || DICT[lang])) {
      if (lang !== 'auto') sel.value = lang;
    }

    safeApply(() => {
      applyToDOM(document);
      walkAndTranslate(document.body);
    });

    // Evento para quem quiser ouvir
    try { window.dispatchEvent(new CustomEvent('i18n:changed', { detail:{ lang: state.lang } })); } catch {}
  }

  function bindLangSelector() {
    const sel = getLangSelect();
    if (!sel) return;

    // Preenche labels do seletor (se usarem data-i18n nas <option>)
    sel.querySelectorAll('option').forEach(opt => {
      const key = opt.getAttribute('data-i18n');
      if (key) opt.textContent = t(key);
    });

    const saved = localStorage.getItem(LS_LANG_KEY) || 'auto';
    sel.value = saved;

    sel.addEventListener('change', async () => {
      const val = sel.value;
      localStorage.setItem(LS_LANG_KEY, val);
      if (val === 'auto') {
        const lang = await resolveInitialLang();
        setLang(lang);
      } else {
        setLang(val);
      }
    });
  }

  // ========= Boot =========
  (async function boot() {
    document.documentElement.setAttribute('lang', DEFAULT_LANG);

    // Observa inserções (cards/linhas/accordion etc.)
    obs = new MutationObserver((muts) => {
      let needs = false;
      for (const m of muts) {
        if (m.type === 'childList' && m.addedNodes && m.addedNodes.length) { needs = true; break; }
      }
      if (needs) {
        safeApply(() => {
          applyToDOM(document);
          walkAndTranslate(document.body);
        });
      }
    });
    obs.observe(document.documentElement, { childList:true, subtree:true });

    const saved = localStorage.getItem(LS_LANG_KEY);
    let initial;
    if (saved && saved !== 'auto') {
      initial = saved;
    } else {
      initial = await resolveInitialLang();
      if (!saved) localStorage.setItem(LS_LANG_KEY, 'auto');
    }

    state.ready = true;
    setLang(initial);
    bindLangSelector();

    // primeira passada
    safeApply(() => {
      applyToDOM(document);
      walkAndTranslate(document.body);
    });

    // Helper de debug opcional
    window.i18nApplyNow = function(root=document){
      safeApply(() => {
        applyToDOM(root);
        walkAndTranslate(root.body || root);
      });
    };
  })();
})();
