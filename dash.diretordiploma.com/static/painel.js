// ============================ Utils ============================
const $  = (sel, el=document) => el.querySelector(sel);
const $$ = (sel, el=document) => Array.from(el.querySelectorAll(sel));
const CE = (tag, cls) => { const e=document.createElement(tag); if(cls) e.className=cls; return e; };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const clamp = (n, a, b) => Math.max(a, Math.min(b, n));

const fmtDateTime = (s) => {
  if (!s) return '—';
  const d = new Date(String(s).replace(' ','T')+'Z');
  return isNaN(d) ? String(s) : d.toLocaleString();
};

// ======== i18n bridge (aceita texto de outro JS via chaves) ========
const __I18N_EXTERN__ = (typeof window !== 'undefined') ? (window.I18N || window.I18n || window.TEXTS || {}) : {};
function __tpl__(str, vars={}) {
  return String(str).replace(/\{\{\s*(\w+)\s*\}\}/g, (_, k) => (vars[k] ?? ''));
}
function TT(key, fallback, vars) {
  try {
    if (typeof window !== 'undefined' && typeof window.tr === 'function') {
      const v = window.tr(key, vars);
      if (v != null && v !== key) return __tpl__(v, vars);
    }
  } catch {}
  const ext = __I18N_EXTERN__[key];
  if (ext != null) return __tpl__(ext, vars || {});
  return __tpl__(fallback, vars || {});
}

const statusBadge = (s) => {
  const k = String(s||'').trim().toLowerCase();
  if (k==='concluido' || k==='concluida') return `<span class="badge badge-ok">${TT('rt.status.completed','Concluído')}</span>`;
  if (k==='andamento' || k==='andando')   return `<span class="badge badge-run">${TT('rt.status.running','Em andamento')}</span>`;
  if (k==='pendente')                      return `<span class="badge badge-pend">${TT('rt.status.pending','Pendente')}</span>`;
  if (k==='bloqueado' || k==='acao_necessaria')
    return `<span class="badge" style="border-color:#5d1a1a;background:#2a0d0d;color:#fecaca">${TT('rt.status.action_needed','Ação necessária')}</span>`;
  return `<span class="badge">${esc(s)}</span>`;
};

const ringStyle = (pct) => `--pct:${clamp(parseInt(pct||0,10),0,100)};`;

function timerBar(step){
  const raw = step.timer_started_at ? String(step.timer_started_at).replace(' ','T')+'Z' : null;
  const start = raw ? Date.parse(raw) : null;
  const slaH  = parseInt(step.timer_sla_hours||0,10);
  if(!start || !slaH) return '';
  const end = start + slaH*3600*1000;
  const now = Date.now();
  const pct = clamp(((now-start)/(end-start))*100, 0, 100);
  return `
    <div class="w-40 h-2 bg-[#0b1220] border border-[#1c2742] rounded-full overflow-hidden inline-block align-middle ml-2" aria-label="${TT('rt.sla','SLA')}">
      <div class="h-2 bg-gradient-to-r from-cyan-400 to-fuchsia-500" style="width:${pct}%"></div>
    </div>
  `;
}

// ============================ Fases ============================
const FASES = [
  { id: 1,  rotulo: TT('step.cadastro','Cadastro recebido'),                                     peso: 6 },
  { id: 2,  rotulo: TT('step.pagamento','Pagamento de garantia/contrapartida'),                  peso: 10 },
  { id: 3,  rotulo: TT('step.conf','Documentação em fase de conferência'),                       peso: 8 },
  { id: 4,  rotulo: TT('step.homolog','Homologação/Validação institucional'),                    peso: 12 },
  { id: 5,  rotulo: TT('step.registro','Aguardando registro no órgão competente'),               peso: 10 },
  { id: 6,  rotulo: TT('step.propag','Propagação de documentos (aguardando liberação no site)'), peso: 8 },
  { id: 7,  rotulo: TT('step.emissao','Emissão em andamento'),                                   peso: 12 },
  { id: 8,  rotulo: TT('step.qa','Verificação de qualidade'),                                    peso: 8 },
  { id: 9,  rotulo: TT('step.disponivel','Resultado/Documento disponível'),                      peso: 8 },
  { id:10,  rotulo: TT('step.aguard_envio','Documentação aguardando envio'),                     peso: 8 },
  { id:11,  rotulo: TT('step.enviado','Documentação Enviada'),                                   peso: 8 },
  { id:12,  rotulo: TT('step.concluido','Entregue / Concluído'),                                 peso: 6 },
];

// =============== Helper central: ler fase REAL do processo ===============
function getFaseAtual(item) {
  let raw = item?.processo_fases ?? 1;
  let fase = parseInt(raw, 10);
  if (!Number.isFinite(fase) || fase < 1) fase = 1;
  if (fase > 12) fase = 12;
  return fase;
}

// ===== Cálculo de % baseado na fase =====
function faseToPct(faseRaw){
  const fase = clamp(parseInt(faseRaw ?? 1, 10) || 1, 1, 12);
  let done = 0;
  let total = 0;

  for (const f of FASES) total += f.peso;
  for (const f of FASES) {
    done += f.peso;
    if (f.id === fase) break;
  }

  return Math.round((done * 100) / total);
}

// ===== Montar timeline SOMENTE do processo_fases =====
function buildEtapasFromPhase(item){
  const faseAtual = getFaseAtual(item);
  const etapas = [];

  for (const f of FASES) {
    let status = "pendente";
    if (f.id < faseAtual) status = "concluida";
    else if (f.id === faseAtual) status = "andamento";

    etapas.push({
      id: `${item.id}-fase-${f.id}`,
      ordem: f.id,
      nome: `fase_${f.id}`,
      rotulo: f.rotulo,
      status,
      peso: f.peso,
      criado_em: item.criado_em ?? null
    });
  }

  return etapas;
}

// ============================ Estado ============================
let leads = [];       
let selected = null;  
let correiosBase = "https://rastreamento.correios.com.br/app/index.php#/rastreamento";

// NUNCA MAIS EXISTE "processos" NO SISTEMA

// ============================ Boot ============================
window.addEventListener('DOMContentLoaded', () => {
  $('#btnLogin')?.addEventListener('click', () => onLogin());
  $('#email')?.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); onLogin(); } });
  if (window.lucide) lucide.createIcons();

  const qs = new URLSearchParams(location.search);
  const qsEmail = (qs.get('email') || '').trim().toLowerCase();
  const qsAutoCreate = qs.get('auto_create') === '1';

  let fromLS = '';
  try { fromLS = (localStorage.getItem('last_login_email') || '').toLowerCase(); } catch {}

  const autoEmail = qsEmail || fromLS;
  if (autoEmail && $('#email')) $('#email').value = autoEmail;
  if (qsEmail) setTimeout(()=> onLogin({ method: 'GET', autoCreate: qsAutoCreate }), 20);
});

// ============================ Login ============================
async function onLogin(opts={}) {
  const method = opts.method === 'GET' ? 'GET' : 'POST';
  const autoCreate = !!opts.autoCreate;
  const email = ($('#email')?.value || '').trim().toLowerCase();

  setLoading(true, TT('rt.loading','Carregando…'));
  if(!email){
    setLoading(false, TT('rt.enter_valid_email','Informe um e-mail válido.'));
    return;
  }

  const safeParse = async (r) => {
    const ct = (r.headers.get('content-type') || '').toLowerCase();
    if (ct.includes('application/json')) return await r.json();
    const txt = await r.text();
    try { return JSON.parse(txt); }
    catch { return { ok:false, error:'non_json', raw:txt, status:r.status }; }
  };

  try {
    let r;
    if (method === 'GET') {
      const url = `/painel/login?email=${encodeURIComponent(email)}`;
      r = await fetch(url, { headers: { 'Accept': 'application/json' } });
    } else {
      r = await fetch('/painel/login', {
        method:'POST',
        headers:{ 'Content-Type':'application/json', 'Accept':'application/json' },
        body: JSON.stringify({ email })
      });
    }

    const data = await safeParse(r);

    if (!data?.ok) {
      setLoading(false, data?.error || TT('rt.error_login','Falha no login.'));
      return;
    }

    try { localStorage.setItem('last_login_email', email); } catch {}

    // Agora só existem leads
    leads = Array.isArray(data.leads) ? data.leads : [];
    if (data.correios_base) correiosBase = data.correios_base;

    console.log('DEBUG leads:', leads);

    renderSummary();
    renderGridWithAccordions();

    const msg = leads.length
      ? TT('rt.connected','Conectado.')
      : TT('rt.no_leads','Nenhum cadastro para este e-mail.');

    setLoading(false, msg);

    try {
      const url = new URL(location.href);
      url.searchParams.set('email', email);
      history.replaceState({}, '', url.toString());
    } catch {}

  } catch (e) {
    console.error(e);
    setLoading(false, TT('rt.connection_error','Erro de conexão.'));
  }
}

function setLoading(on, msg=''){
  const btn = $('#btnLogin');
  const span = $('#loginMsg');
  if (btn){
    btn.disabled = !!on;
    btn.setAttribute('aria-busy', on ? 'true' : 'false');
  }
  if (span) span.textContent = msg || '';
}

// ============================ Normalização de processo_fases ============================

// ============================ Resumo ============================
function renderSummary(){
  $('#countHint') && ($('#countHint').textContent =
    leads.length ? `${leads.length} ${TT('rt.count.lead_plural','cadastro(s)', {n:leads.length})}` : ''
  );

  $('#leadHint') && ($('#leadHint').textContent =
    leads.length === 1 ? TT('rt.count.lead_singular','1 cadastro encontrado')
                       : (leads.length > 1 ? `${leads.length} cadastros` : '')
  );
}

// ===================== Processo sintético (fallback) =====================

// ============================ Grid + Accordions ============================
function renderGridWithAccordions() {
  const g = $('#grid');
  if (!g) return;

  const cardsData = leads.length > 0 ? leads : [];

  g.innerHTML = '';
  $('#empty')?.classList.toggle('hidden', cardsData.length > 0);

  for (const lead of cardsData) {
    const faseAtual = getFaseAtual(lead);
    const pct = faseToPct(faseAtual);

    const card = CE('div','glass rounded-2xl border border-[#1c2742] overflow-hidden');

    const head = CE('button','w-full text-left p-5 flex items-start gap-3 relative shine');
    head.style.background = 'transparent';
    head.type = 'button';
    head.dataset.clickLock = '0';
    head.setAttribute('aria-expanded','false');

    const ring = CE('div','ring');
    ring.style = ringStyle(pct);
    ring.innerHTML = `<span>${pct}%</span>`;

    const hTxt = CE('div','flex-1');
    hTxt.innerHTML = `
      <div class="text-sm text-slate-400">${TT('rt.course_or_record','Curso / Registro')}</div>
      <div class="font-semibold">${esc(lead.nome_curso || 'Processo')}</div>
      <div class="text-xs text-slate-400 mt-1">${esc(lead.nome_completo || '')}</div>
    `;

    const meta = CE('div','ml-auto text-xs text-slate-400 flex flex-col items-end gap-1');
    meta.innerHTML = `
      <div class="flex items-center gap-2"><i data-lucide="map-pin" class="w-4 h-4"></i><span>${esc((lead.pais||'BR').toUpperCase())}</span></div>
      <div class="flex items-center gap-2"><i data-lucide="calendar" class="w-4 h-4"></i><span>${fmtDateTime(lead.criado_em)}</span></div>
      <i data-lucide="chevron-down" class="w-5 h-5 mt-1 opacity-70"></i>
    `;

    head.append(ring, hTxt, meta);
    card.append(head);

    const body = CE('div','acc-body');
    body.hidden = true;
    body.dataset.expanded = 'false';
    body.style.height = '0px';
    body.innerHTML = `
      <div class="p-5 pt-0">
        <div class="text-sm text-slate-400 mb-2">${TT('rt.progress','Progresso')}</div>
        <div class="space-y-3" data-timeline></div>
      </div>
    `;
    card.append(body);

    head.addEventListener('click', async (ev) => {
      ev.preventDefault();
      ev.stopPropagation();

      if (head.dataset.clickLock === '1') return;
      head.dataset.clickLock = '1';
      setTimeout(()=> head.dataset.clickLock = '0', 250);

      const expanded = body.dataset.expanded === 'true';

      if (!expanded) {
        const tl = body.querySelector('[data-timeline]');
        if (tl && !tl.hasChildNodes()) {
          body.hidden = false;
          body.style.transition = 'none';
          body.style.overflow = 'hidden';
          body.style.height = 'auto';

          await fillTimeline(tl, lead);

          body.style.height = '0px';
          body.hidden = true;
          body.style.transition = '';
        }
      }

      toggleCollapse(body, !expanded);

      const chev = head.querySelector('[data-lucide="chevron-down"]');
      if (chev) chev.style.transform = !expanded ? 'rotate(180deg)' : 'rotate(0deg)';
      head.setAttribute('aria-expanded', !expanded ? 'true':'false');
    });

    g.append(card);
  }

  if (window.lucide) lucide.createIcons();
  animateRings();
}

// ============================ Timeline ============================
async function fillTimeline(container, procCard){
  container.innerHTML = '';

  const steps = buildEtapasFromPhase(procCard);

  selected = {
    rastreio_codigo: procCard.rastreio_codigo,
    rastreio_expires_at: procCard.rastreio_expires_at
  };

  renderTimeline(container, steps);
}

function renderTimeline(container, steps){
  const box = CE('div','space-y-3');

  steps.forEach(s=>{
    const line = CE('div','flex items-start gap-3 glass rounded-xl p-3 border border-[#1b2745]');
    const dot = CE('div','tl-dot ' + (s.status==='concluida'?'tl-ok':(s.status==='andamento'?'tl-run':'')));
    const body = CE('div','flex-1');

    const when = s.concluida_em
      ? `<span class="text-xs text-slate-400">${TT('rt.completed_at','Concluída:')} ${fmtDateTime(s.concluida_em)}</span>`
      : (s.timer_started_at
          ? `<span class="text-xs text-slate-400">${TT('rt.started_at','Iniciada:')} ${fmtDateTime(s.timer_started_at)} • ${TT('rt.sla','SLA')} ${s.timer_sla_hours||'-'}h ${timerBar(s)}</span>`
          : `<span class="text-xs text-slate-500">${TT('rt.pending','Pendente')}</span>`);

    let inner = `
      <div class="font-semibold">${esc(s.rotulo)}</div>
      <div class="mt-1">${when}</div>
    `;

    const rotuloLower = String(s.rotulo).trim().toLowerCase();
    const rotuloEnviado = String(TT('step.enviado','Documentação Enviada')).toLowerCase();

    if (rotuloLower === rotuloEnviado && selected?.rastreio_codigo) {
      const exp = selected.rastreio_expires_at ? new Date(selected.rastreio_expires_at) : null;
      const expired = exp ? (Date.now() > exp.getTime()) : false;
      let extra = '';
      if (expired) {
        extra = `<div class="text-xs text-rose-300 mt-2">${TT('rt.code_expired','Código de rastreio expirado.')}</div>`;
      } else {
        let daysLeft = 0;
        if (exp) {
          const diff = exp.getTime() - Date.now();
          daysLeft = Math.max(0, Math.floor(diff / (1000*60*60*24)));
        }
        extra = `
          <div class="mt-3 glass rounded-lg border border-[#1b2745] p-3" data-rastreio>
            <div class="text-sm text-slate-300 mb-2">${TT('rt.tracking.title','Rastreamento (Correios)')}</div>
            <div class="flex gap-2 items-center">
              <input class="track-code flex-1 bg-[#0b1220] border border-[#1c2742] rounded-md p-2 text-sm" value="${esc(selected.rastreio_codigo)}" readonly />
              <button class="btn-copy border border-[#1c2742] rounded-md px-3 py-2 text-sm">${TT('rt.copy','Copiar')}</button>
              <button class="btn-track border border-[#1c2742] rounded-md px-3 py-2 text-sm">${TT('rt.track','Rastrear')}</button>
            </div>
            <div class="text-xs text-slate-400 mt-2">${TT('rt.expires_in_days','Expira em {{n}} dia(s)', {n:daysLeft})}</div>
          </div>
        `;
      }
      inner += extra;
    }

    body.innerHTML = inner;

    const b = CE('div','ml-auto');
    b.innerHTML = statusBadge(s.status);

    line.append(dot, body, b);
    box.append(line);

    const rast = body.querySelector('[data-rastreio]');
    if (rast) {
      const input = rast.querySelector('.track-code');
      const btnCopy = rast.querySelector('.btn-copy');
      const btnTrack = rast.querySelector('.btn-track');

      btnCopy?.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(input.value);
          btnCopy.textContent = TT('rt.copied','Copiado!');
          setTimeout(()=> btnCopy.textContent = TT('rt.copy','Copiar'), 1200);
        } catch {
          input.select();
          document.execCommand('copy');
        }
      });

      btnTrack?.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(input.value); } catch {}
        window.open(correiosBase, '_blank', 'noopener');
      });
    }
  });

  container.append(box);
}

// ============================ Animações ============================
function animateRings(){
  $$('.ring').forEach(el=>{
    const target = parseInt(el.style.getPropertyValue('--pct')) || 0;
    let cur = 0;
    const step = () => {
      cur += Math.max(1, Math.round(target/24));
      if (cur>target) cur=target;
      el.style.setProperty('--pct', cur);
      const span = el.querySelector('span'); if (span) span.textContent = cur+'%';
      if (cur<target) requestAnimationFrame(step);
    };
    el.style.setProperty('--pct', 0);
    requestAnimationFrame(step);
  });
}

// ============================ Accordion ============================
function toggleCollapse(panel, open){
  if (!panel || panel._animating) return;
  panel._animating = true;

  const isOpen = panel.dataset.expanded === 'true';
  const willOpen = (open !== undefined) ? !!open : !isOpen;

  panel.style.overflow = 'hidden';
  panel.style.willChange = 'height';

  const finish = () => {
    panel.style.height = '';
    panel.style.overflow = '';
    panel.style.transition = '';
    panel.style.willChange = '';
    panel._animating = false;
  };

  if (willOpen) {
    panel.hidden = false;
    panel.style.height = 'auto';
    const target = panel.scrollHeight;
    panel.style.height = '0px';
    panel.getBoundingClientRect();
    panel.style.transition = 'height 260ms ease';
    panel.style.height = target + 'px';

    const onEnd = (ev) => {
      if (ev.propertyName !== 'height') return;
      panel.removeEventListener('transitionend', onEnd);
      panel.dataset.expanded = 'true';
      finish();
    };
    panel.addEventListener('transitionend', onEnd);

  } else {
    const h = panel.scrollHeight;
    panel.style.height = h + 'px';
    panel.getBoundingClientRect();
    panel.style.transition = 'height 260ms ease';
    panel.style.height = '0px';

    const onEnd = (ev) => {
      if (ev.propertyName !== 'height') return;
      panel.removeEventListener('transitionend', onEnd);
      panel.hidden = true;
      panel.dataset.expanded = 'false';
      finish();
    };
    panel.addEventListener('transitionend', onEnd);
  }
}
