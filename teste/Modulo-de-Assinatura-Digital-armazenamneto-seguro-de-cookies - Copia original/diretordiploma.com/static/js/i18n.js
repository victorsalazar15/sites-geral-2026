// static/js/i18n.js
(() => {
  'use strict';

  // =========================
  // DICIONÁRIOS INICIAIS SITE
  // =========================
  const dict = {
    'pt-BR': {
      nav: { home:'Início', about:'Sobre', services:'Serviços', contact:'Contato', admin:'Admin' },
      experts: { title:'Nossos Especialistas' },
      why: { title:'Diploma rápido, seguro e sem burocracia: conquiste o seu em até 7 dias.', body:'Obtenha seu diploma em até 7 dias com total segurança, sem enfrentar burocracia ou complicações. O que exigiria 4 ou 5 anos, aqui se torna rápido, simples e totalmente sigiloso.' },
      cta: { button:'Fale Conosco', heading:'Transforme sua vida em até 7 dias. Formação facilitada e sem burocracia.', tagline:'Receba toda a sua documentação acadêmica completa em poucos dias, com total segurança e sigilo. O que levaria anos vira um processo rápido, simples e definitivo — entre em contato e garanta o seu agora.' },
      modal: {
        title:'Adquira seu diploma agora com um dos nossos especialistas',
        course_label:'Curso de interesse:',
        course_ph:'Digite o curso ou serviço',
        email_label:'E-mail:',
        email_ph:'seu@email.com',
        email:'E-mail',
        send:'Enviar', close:'Fechar',
        alerts: {
          need_course:'Digite o nome do curso ou serviço antes de continuar.',
          contact_invalid:'Por favor, preencha os dados de contato corretamente.',
          saved:'Contato salvo com sucesso.',
          save_error:'Erro ao salvar contato.',
        },
        msg_template: 'Olá! Encontrei vocês pelo site https://diretordiploma.com e tenho interesse. Poderia me passar mais informações?'
      },
      socialproof: { title:'O que nossos clientes dizem' },
      footer: { rights:'Todos os direitos reservados.' }
    },
    'pt-PT': {
      nav: { home:'Início', about:'Sobre', services:'Serviços', contact:'Contacto', admin:'Admin' },
      experts: { title:'Os Nossos Especialistas' },
      why: { title:'Diploma rápido, seguro e sem complicações: receba o seu em apenas 7 dias.', body:'Receba o seu diploma em até 7 dias, com máxima segurança e sem a habitual burocracia. O que demoraria anos torna-se simples, rápido e confidencial.' },
      cta: { button:'Fale Connosco', heading:'Transforme a sua vida em apenas 7 dias. Formação facilitada e sem complicações.', tagline:'Receba toda a sua documentação académica completa em poucos dias, com total segurança e discrição. O que demoraria anos torna-se num processo rápido, simples e definitivo — contacte-nos e assegure o seu hoje mesmo.' },
      modal: {
        title:'Adquira seu diploma agora com um dos nossos especialistas',
        course_label:'Curso de interesse:',
        course_ph:'Escreva o curso ou serviço',
        email_label:'E-mail:',
        email_ph:'o.seu@email',
        email:'E-mail',
        send:'Enviar', close:'Fechar',
        alerts: {
          need_course:'Indique o curso/serviço antes de continuar.',
          contact_invalid:'Preencha corretamente os dados de contacto.',
          saved:'Contacto guardado com sucesso.',
          save_error:'Erro ao guardar o contacto.',
        },
        msg_template: 'Olá! Encontrei-vos através do site https://diretordiploma.com e fiquei interessado no curso "{curso}". Como funciona?'
      },
      socialproof: { title:'O que os nossos clientes dizem' },
      footer: { rights:'Todos os direitos reservados.' }
    },
    'es': {
      nav: { home:'Inicio', about:'Acerca', services:'Servicios', contact:'Contacto', admin:'Admin' },
      experts: { title:'Nuestros Especialistas' },
      why: { title:'Título rápido y seguro: obtén el tuyo en solo 7 días.', body:'Obtén tu título en 7 días, sin trámites interminables. Lo que tardaría años se vuelve rápido, sencillo y totalmente confidencial.' },
      cta: { button:'Hablar con nosotros', heading:'Transforma tu vida en solo 7 días. Formación rápida y sin trámites.', tagline:'Recibe toda tu documentación académica completa en pocos días, con total seguridad y discreción. Lo que tardaría años se convierte en un proceso rápido, sencillo y definitivo — contáctanos y obtén el tuyo hoy mismo.' },
      modal: {
        title:'Consigue ahora tu título de forma rápida con uno de nuestros especialistas',
        course_label:'Curso de interés:',
        course_ph:'Escribe el curso o servicio',
        email_label:'Correo electrónico:',
        email_ph:'tu@email',
        email:'Correo',
        send:'Enviar', close:'Cerrar',
        alerts: {
          need_course:'Escribe el curso/servicio antes de continuar.',
          contact_invalid:'Completa correctamente los datos de contacto.',
          saved:'Contacto guardado con éxito.',
          save_error:'Error al guardar el contacto.',
        },
        msg_template: 'Hola, encontré su sitio web https://diretordiploma.com y me interesó el curso "{curso}". ¿Cómo funciona?'
      },
      socialproof: { title:'Lo que dicen nuestros clientes' },
      footer: { rights:'Todos los derechos reservados.' }
    },
    'en': {
      nav: { home:'Home', about:'About', services:'Services', contact:'Contact', admin:'Admin' },
      experts: { title:'Our Specialists' },
      why: { title:'Fast, safe, and hassle-free: get your diploma in as little as 7 days.', body:'Receive your diploma in as little as 7 days. What usually takes years becomes fast, simple, and fully confidential.' },
      cta: { button:'Contact Us', heading:'Transform your life in just 7 days. Fast, simplified academic completion.', tagline:'Receive your full academic documentation in a few days, with complete safety and discretion. What normally takes years becomes a fast, simple, and definitive process — contact us today and secure yours.' },
      modal: {
        title:'Get your qualification now with one of our specialists',
        course_label:'Interested course:',
        course_ph:'Type the course or service',
        email_label:'Email:',
        email_ph:'you@email',
        email:'Email',
        send:'Send', close:'Close',
        alerts: {
          need_course:'Type the course/service before continuing.',
          contact_invalid:'Please fill in valid contact details.',
          saved:'Contact saved successfully.',
          save_error:'Error saving contact.',
        },
        msg_template: "Hello! I found your website https://diretordiploma.com and I'm interested in the course \"{curso}\". How does it work?"
      },
      socialproof: { title:'What our customers say' },
      footer: { rights:'All rights reserved.' }
    },
    'it': {
      nav: { home:'Home', about:'Chi siamo', services:'Servizi', contact:'Contatti', admin:'Admin' },
      experts: { title:'I nostri Specialisti' },
      why: { title:'Diploma rapido, sicuro e senza burocrazia: ottienilo in soli 7 giorni.', body:'Ottieni il tuo diploma in 7 giorni, con sicurezza totale e senza la solita burocrazia. Ciò che richiederebbe anni diventa rapido, semplice e riservato.' },
      cta: { button:'Contattaci', heading:'Trasforma la tua vita in soli 7 giorni. Formazione facilitata e senza burocrazia.', tagline:'Ricevi tutta la tua documentazione accademica completa in pochi giorni, con massima sicurezza e riservatezza. Ciò che richiederebbe anni diventa un processo rapido, semplice e definitivo — contattaci e ottieni il tuo oggi stesso.' },
      modal: {
        title:'Ottieni subito il tuo titolo di studio con uno dei nostri specialisti',
        course_label:'Corso di interesse:',
        course_ph:'Scrivi il corso o il servizio',
        email_label:'Email:',
        email_ph:'tu@email',
        email:'Email',
        send:'Invia', close:'Chiudi',
        alerts: {
          need_course:'Inserisci il corso/servizio prima di continuare.',
          contact_invalid:'Compila correttamente i dati di contatto.',
          saved:'Contatto salvato con successo.',
          save_error:'Errore nel salvataggio del contatto.',
        },
        msg_template: 'Ciao! Ho trovato il vostro sito https://diretordiploma.com e sono interessato al corso "{curso}". Come funziona?'
      },
      socialproof: { title:'Cosa dicono i nostri clienti' },
      footer: { rights:'Tutti i diritti riservati.' }
    }
  };

  const STORAGE_KEY = 'site.lang';

  // =========
  // HELPERS
  // =========
  const normalize = (tag) => {
    if (!tag) return '';
    const t = tag.toLowerCase();
    if (t.startsWith('pt-br')) return 'pt-BR';
    if (t.startsWith('pt-pt') || t === 'pt' || t.startsWith('pt_')) return 'pt-PT';
    if (t.startsWith('es')) return 'es';
    if (t.startsWith('en')) return 'en';
    if (t.startsWith('it')) return 'it';
    return 'pt-BR';
  };

  const pickFromNavigator = () => {
    const langs = (navigator.languages && navigator.languages.length ? navigator.languages : [navigator.language]).filter(Boolean);
    for (const l of langs) {
      const norm = normalize(l);
      if (dict[norm]) return norm;
    }
    return 'pt-BR';
  };

  const pickFromQuery = () => {
    try {
      const u = new URL(location.href);
      const v = u.searchParams.get('lang');
      if (!v) return '';
      const cand = normalize(v);
      return dict[cand] ? cand : '';
    } catch { return ''; }
  };

  const resolveLang = () => {
    const q = pickFromQuery();
    if (q) return q;
    const ls = localStorage.getItem(STORAGE_KEY);
    if (ls && dict[ls]) return ls;
    return pickFromNavigator();
  };

  // Busca chave com fallback (it -> es -> en)
  const deepGet = (obj, path) => {
    let ref = obj;
    for (const s of path.split('.')) {
      if (ref && Object.prototype.hasOwnProperty.call(ref, s)) ref = ref[s];
      else return undefined;
    }
    return ref;
  };

  const get = (lang, path) => {
    const chain = [lang, (lang === 'it' ? 'es' : ''), 'en'].filter(Boolean);
    for (const step of chain) {
      const v = deepGet(dict[step], path);
      if (typeof v === 'string') return v;
    }
    return path; // último recurso
  };

  const deepMerge = (target, src) => {
    for (const k of Object.keys(src)) {
      if (src[k] && typeof src[k] === 'object' && !Array.isArray(src[k])) {
        if (!target[k] || typeof target[k] !== 'object') target[k] = {};
        deepMerge(target[k], src[k]);
      } else {
        target[k] = src[k];
      }
    }
    return target;
  };

  // cria objetos aninhados a partir de "a.b.c"
  const setByPath = (obj, path, value) => {
    const segs = String(path).split('.');
    let cur = obj;
    for (let i = 0; i < segs.length - 1; i++) {
      const k = segs[i];
      if (!cur[k] || typeof cur[k] !== 'object') cur[k] = {};
      cur = cur[k];
    }
    cur[segs[segs.length - 1]] = value;
  };

  const applyI18n = (lang) => {
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.getAttribute('data-i18n');
      el.textContent = get(lang, key);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
      const key = el.getAttribute('data-i18n-placeholder');
      el.setAttribute('placeholder', get(lang, key));
    });
    // aria-label opcional (data-i18n-aria-label)
    document.querySelectorAll('[data-i18n-aria-label]').forEach(el => {
      const key = el.getAttribute('data-i18n-aria-label');
      el.setAttribute('aria-label', get(lang, key));
    });

    const current = document.getElementById('langCurrent');
    if (current) current.textContent = lang;
    document.documentElement.setAttribute('lang', lang.toLowerCase());
  };

  // ============
  // API GLOBAL
  // ============
  let currentLang = resolveLang();

  window.I18N = {
    getLang: () => currentLang,
    setLang: (lang) => {
      const norm = normalize(lang);
      if (!dict[norm]) return;
      currentLang = norm;
      localStorage.setItem(STORAGE_KEY, currentLang);
      applyI18n(currentLang);
      try {
        window.dispatchEvent(new CustomEvent('i18n:langchange', { detail: { lang: currentLang } }));
      } catch {}
    },
    t: (key, vars = {}) => {
      let s = get(currentLang, key);
      for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, v);
      return s;
    },
    add: (lang, partial) => {
      const norm = normalize(lang);
      if (!dict[norm]) dict[norm] = {};
      const p = partial || {};
      // suporta chaves com ponto e objetos aninhados
      for (const [k, v] of Object.entries(p)) {
        if (k.includes('.')) {
          setByPath(dict[norm], k, v);
        } else if (v && typeof v === 'object' && !Array.isArray(v)) {
          if (!dict[norm][k] || typeof dict[norm][k] !== 'object') dict[norm][k] = {};
          deepMerge(dict[norm][k], v);
        } else {
          dict[norm][k] = v;
        }
      }
      if (norm === currentLang) applyI18n(currentLang);
    }
  };

  // Inicializa textos
  applyI18n(currentLang);

  // ============
  // UI SELECTOR
  // ============
  const btn = document.getElementById('langBtn');
  const list = document.getElementById('langList');

  if (btn && list) {
    // Evita comportamento de submit se cair dentro de form
    btn.type = 'button';

    const open = () => { list.classList.remove('hidden'); btn.setAttribute('aria-expanded','true'); };
    const close = () => { list.classList.add('hidden');   btn.setAttribute('aria-expanded','false'); };
    const toggle = () => (list.classList.contains('hidden') ? open() : close());

    btn.addEventListener('click', (e) => { e.stopPropagation(); toggle(); });
    list.addEventListener('click', (e) => e.stopPropagation());

    // Seleção
    list.querySelectorAll('[data-lang]').forEach(li => {
      li.addEventListener('click', () => {
        const lang = li.getAttribute('data-lang');
        window.I18N.setLang(lang);
        close();
      });
    });

    // Fecha ao clicar fora / Esc
    document.addEventListener('click', close);
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  }

  // Gancho opcional futuro: geolocalização por IP pode chamar I18N.setLang('pt-PT'), etc.
})();

// ===============
// CHAVES DO BANNER (consent) — usando I18N.add() com chaves "achatadas"
// ===============
I18N.add('pt-BR', {
  'consent.title': 'Privacidade & Cookies',
  'consent.badge': 'LGPD / GDPR',
  'consent.body': 'Usamos cookies/tecnologias para melhorar sua experiência, medir métricas (GA4) e mensurar campanhas (Google Ads/GTM). Você pode aceitar tudo, recusar (quando aplicável) ou personalizar por categoria.',
  'consent.metrics.title': 'Métricas (GA4)',
  'consent.metrics.help': 'Ajuda a entender acessos e melhorar o site.',
  'consent.metrics.aria': 'Ativar métricas',
  'consent.ads.title': 'Anúncios (Google Ads / GTM)',
  'consent.ads.help': 'Mensuração de campanhas e conversões.',
  'consent.ads.aria': 'Ativar anúncios',
  'consent.actions.reject': 'Recusar tudo',
  'consent.actions.customize': 'Personalizar',
  'consent.actions.accept': 'Aceitar tudo'
});

I18N.add('pt-PT', {
  'consent.title': 'Privacidade e Cookies',
  'consent.badge': 'RGPD',
  'consent.body': 'Utilizamos cookies/tecnologias para melhorar a sua experiência, medir métricas (GA4) e avaliar campanhas (Google Ads/GTM). Pode aceitar tudo, recusar (quando aplicável) ou personalizar por categoria.',
  'consent.metrics.title': 'Métricas (GA4)',
  'consent.metrics.help': 'Ajuda a compreender acessos e melhorar o site.',
  'consent.metrics.aria': 'Ativar métricas',
  'consent.ads.title': 'Anúncios (Google Ads / GTM)',
  'consent.ads.help': 'Medição de campanhas e conversões.',
  'consent.ads.aria': 'Ativar anúncios',
  'consent.actions.reject': 'Recusar tudo',
  'consent.actions.customize': 'Personalizar',
  'consent.actions.accept': 'Aceitar tudo'
});

I18N.add('es', {
  'consent.title': 'Privacidad y Cookies',
  'consent.badge': 'RGPD',
  'consent.body': 'Usamos cookies/tecnologías para mejorar su experiencia, medir métricas (GA4) y medir campañas (Google Ads/GTM). Puede aceptar todo, rechazar (cuando aplique) o personalizar por categoría.',
  'consent.metrics.title': 'Métricas (GA4)',
  'consent.metrics.help': 'Ayuda a entender accesos y mejorar el sitio.',
  'consent.metrics.aria': 'Activar métricas',
  'consent.ads.title': 'Anuncios (Google Ads / GTM)',
  'consent.ads.help': 'Medición de campañas y conversiones.',
  'consent.ads.aria': 'Activar anuncios',
  'consent.actions.reject': 'Rechazar todo',
  'consent.actions.customize': 'Personalizar',
  'consent.actions.accept': 'Aceptar todo'
});

I18N.add('en', {
  'consent.title': 'Privacy & Cookies',
  'consent.badge': 'GDPR',
  'consent.body': 'We use cookies/technologies to improve your experience, measure metrics (GA4) and evaluate campaigns (Google Ads/GTM). You can accept all, reject (where applicable) or customize by category.',
  'consent.metrics.title': 'Metrics (GA4)',
  'consent.metrics.help': 'Helps understand traffic and improve the site.',
  'consent.metrics.aria': 'Enable metrics',
  'consent.ads.title': 'Ads (Google Ads / GTM)',
  'consent.ads.help': 'Campaign and conversion measurement.',
  'consent.ads.aria': 'Enable ads',
  'consent.actions.reject': 'Reject all',
  'consent.actions.customize': 'Customize',
  'consent.actions.accept': 'Accept all'
});

I18N.add('it', {
  'consent.title': 'Privacy e Cookie',
  'consent.badge': 'GDPR',
  'consent.body': 'Utilizziamo cookie/tecnologie per migliorare l’esperienza, misurare metriche (GA4) e valutare campagne (Google Ads/GTM). Puoi accettare tutto, rifiutare (se applicabile) o personalizzare per categoria.',
  'consent.metrics.title': 'Metriche (GA4)',
  'consent.metrics.help': 'Aiuta a comprendere gli accessi e migliorare il sito.',
  'consent.metrics.aria': 'Abilita metriche',
  'consent.ads.title': 'Annunci (Google Ads / GTM)',
  'consent.ads.help': 'Misurazione di campagne e conversioni.',
  'consent.ads.aria': 'Abilita annunci',
  'consent.actions.reject': 'Rifiuta tutto',
  'consent.actions.customize': 'Personalizza',
  'consent.actions.accept': 'Accetta tutto'
});
