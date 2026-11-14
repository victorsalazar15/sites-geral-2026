"use strict";

/* ======================================================================
   HELPERS BÁSICOS
   ====================================================================== */
const $  = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[m]));

/* ---------------------- Datas / horas para SLA ------------------------ */
function nowDbDateTime() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  const yyyy = d.getFullYear();
  const mm = pad(d.getMonth() + 1);
  const dd = pad(d.getDate());
  const hh = pad(d.getHours());
  const mi = pad(d.getMinutes());
  const ss = pad(d.getSeconds());
  return `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss}`;
}

function parseDbDateTime(str) {
  if (!str) return null;
  const s = String(str).trim();
  if (!s) return null;
  const iso = s.replace(" ", "T");
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return d;
}

function diffHours(startStr, endStr) {
  const d1 = parseDbDateTime(startStr);
  const d2 = parseDbDateTime(endStr);
  if (!d1 || !d2) return null;
  const ms = d2.getTime() - d1.getTime();
  const h = ms / 3_600_000;
  if (!Number.isFinite(h)) return null;
  return Math.round(h * 100) / 100;
}

// Função para formatar datas para DD/MM/AAAA
function formatBRDate(s) {
  if (!s) return '—';
  const str = String(s).trim().replace(' ', 'T');
  if (!str) return '—';

  const d = new Date(str);
  if (isNaN(d.getTime())) return s;  // Fallback se inválido

  const pad = n => String(n).padStart(2, '0');
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
}

// Função para data + hora: DD/MM/AAAA HH:MM
function formatBRDateTime(s) {
  if (!s) return '—';
  const d = new Date(String(s).trim().replace(' ', 'T'));
  if (isNaN(d.getTime())) return s;

  const pad = n => String(n).padStart(2, '0');
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/* ------------------------- Cookies / dd_token ------------------------- */
function getCookie(name) {
  return (
    document.cookie
      .split("; ")
      .find((r) => r.startsWith(name + "="))
      ?.split("=")[1] || ""
  );
}

const QS = new URLSearchParams(location.search);
const DD_TOKEN_QS = QS.get("dd_token") || "";
const DD_TOKEN_CK = getCookie("dd_token") || "";
const DD_TOKEN = DD_TOKEN_QS || DD_TOKEN_CK;

function withToken(url) {
  try {
    const u = new URL(url, location.origin);
    if (DD_TOKEN && !u.searchParams.has("dd_token")) {
      u.searchParams.set("dd_token", DD_TOKEN);
    }
    return u.pathname + (u.search || "");
  } catch {
    if (!DD_TOKEN || /(^|[?&])dd_token=/.test(url)) return url;
    return (
      url +
      (url.includes("?") ? "&" : "?") +
      "dd_token=" +
      encodeURIComponent(DD_TOKEN)
    );
  }
}

/* ----------------------- fetch JSON + auth guard ---------------------- */
async function fetchJSON(path, opts = {}) {
  const url = withToken(path);

  const init = {
    method: "GET",
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      "X-Requested-With": "XMLHttpRequest",
      ...(opts.headers || {}),
    },
    ...opts,
  };

  if (!init.method) init.method = "GET";

  let res;
  try {
    res = await fetch(url, init);
  } catch (e) {
    throw new Error("Falha de rede: " + (e?.message || e));
  }

  if (res.redirected && res.url.includes("/login")) {
    throw new Error("auth_required");
  }

  const ct = res.headers.get("content-type") || "";
  let data;
  let text = "";

  if (ct.includes("application/json")) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  } else {
    text = (await res.text().catch(() => "")) || "";
  }

  if (!res.ok) {
    if (res.status === 401) throw new Error("auth_required");
    const err = data?.error || (text ? text.slice(0, 300) : `HTTP ${res.status}`);
    throw new Error(err);
  }

  if (data && data.ok === false) {
    if (data.error === "auth_required") throw new Error("auth_required");
    throw new Error(data.error || "Operação recusada");
  }

  if (!data) data = { ok: true, text };
  return data;
}

/* ======================================================================
   ENDPOINTS DA API
   ====================================================================== */
const API = {
  list: (q = "", page = 1, per = 25) =>
    `/admin/records/list?q=${encodeURIComponent(q)}&page=${page}&per=${per}`,
  view: (id) => `/admin/records/view/${encodeURIComponent(id)}`,
  patch: (table, pk) =>
    `/admin/records/table/${encodeURIComponent(table)}/${encodeURIComponent(pk)}`,
  del: (table, pk) =>
    `/admin/records/table/${encodeURIComponent(table)}/${encodeURIComponent(pk)}`,
};

/* ======================================================================
   ESTADO GLOBAL DO PAINEL
   ====================================================================== */
const state = {
  page: 1,
  per: 25,
  total: 0,
  pages: 1,
  q: "",
  alunos: [],
  selecionado: null,
  pkmap: {},
  blocks: {},
};

/* ======================================================================
   CAMPOS PADRONIZADOS (ORGANIZAÇÃO VISUAL) — ATUALIZADO COM NOVAS COLUNAS
   ====================================================================== */
const GERAL_FIELDS = [
  "nome_completo",
  "email",
  "telefone_e164",
  "pais",
  "country_name",
  "nome_curso",
  "data_nascimento",
  "cidade_nascimento",
  "documento_tipo",
  "documento_valor",
  "orgao_emissor",
  "nome_pai",
  "nome_mae",
  "data_fim_curso_superior",
  "cidade_fim_curso",
  "instituto_secundaria",
  "data_fim_secundaria",

  // Novas colunas adicionadas
  "codigo_consulta",
  "sexo",
  "data_inicio",
  "data_colecao_grau",
  "data_expedicao",
  "reconhecimento_mec_curso",
  "status_diploma"
];

const META_FIELDS = [
  "status",
  "passo_atual",
  "origem_form",
  "notas",

  "gclid",
  "utm_source",
  "utm_medium",
  "utm_campaign",
  "utm_term",
  "utm_content",

  "ip_raw",
  "ip_detected_country",
  "ip_country_name",
  "ip_city",
  "ip_region",
  "ip_lat",
  "ip_lon",
  "ip_timezone",
  "ip_isp",
  "ip_organization",

  "ua_raw",
  "device_brand",
  "device_model",
  "os_name",
  "os_version",
  "browser_name",
  "browser_version",
  "is_mobile",
  "is_tablet",
  "is_pc",
  "is_bot",

  "consentimento",
  "consent_timestamp",
  "hash_email_sha256",
  "hash_phone_sha256",

  "adm_owner_id",
  "adm_owner_nome",
  "adm_owner_slug",

  "criado_em",
  "atualizado_em",
];

const DOC_TABLES = [
  "doc_br",
  "doc_co",
  "doc_ec",
  "doc_es",
  "doc_it",
  "doc_pe",
  "doc_pt",
  "doc_us",
];

const PROCESS_TABLE = "processos";
const ETAPAS_TABLE  = "processo_etapas";

const PROCESS_EDIT_FIELDS = [
  "status_global",
  "etapa_atual",
  "progresso_total",
  "rastreio_codigo",
  "rastreio_expires_at",
];

const ETAPA_STATUS_OPTIONS = [
  "pendente",
  "andamento",
  "concluida",
  "acao_necessaria",
];

/* ======================================================================
   FASES DO PROCESSO (1..12) — MESMO CONJUNTO DA TABELA processo_fases
   ====================================================================== */
const PROCESSO_FASES_OPTIONS = [
  { id: 1,  label: "1 — Cadastro recebido" },
  { id: 2,  label: "2 — Pagamento de garantia/contrapartida" },
  { id: 3,  label: "3 — Documentação em fase de conferência" },
  { id: 4,  label: "4 — Homologação/Validação institucional" },
  { id: 5,  label: "5 — Aguardando registro no órgão competente" },
  { id: 6,  label: "6 — Propagação de documentos (aguardando liberação no site)" },
  { id: 7,  label: "7 — Emissão em andamento" },
  { id: 8,  label: "8 — Verificação de qualidade" },
  { id: 9,  label: "9 — Resultado/Documento disponível" },
  { id: 10, label: "10 — Documentação aguardando envio" },
  { id: 11, label: "11 — Documentação Enviada" },
  { id: 12, label: "12 — Entregue / Concluído" },
];

/* ======================================================================
   MODAL DE CONFIRMAÇÃO (GENÉRICO)
   ====================================================================== */
function showConfirm(message, title = "Confirmar ação") {
  return new Promise((resolve) => {
    const dlg = $("#confirmDlg");
    if (!dlg) {
      const ok = window.confirm(message);
      return resolve(ok);
    }

    $("#confirmTitle").textContent = title;
    $("#confirmMessage").textContent = message;

    const onClose = () => {
      dlg.removeEventListener("close", onClose);
      const v = dlg.returnValue;
      resolve(v === "yes");
    };

    dlg.addEventListener("close", onClose);
    dlg.returnValue = "";
    dlg.showModal();
  });
}

/* ======================================================================
   SHARE BOX (LINK DE FORMULÁRIO /registration)
   ====================================================================== */
async function mountShareBox() {
  try {
    const box = $("#shareBox");
    const input = $("#shareUrl");
    const btn = $("#copyShare");
    const msg = $("#copyMsg");
    if (!box || !input || !btn || !msg) return;

    // Use withToken() para garantir dd_token na URL
    const shareUrl = withToken("/__ref/share?path=/registration");

    const res = await fetch(shareUrl, {
      credentials: "include",  // mantém cookies
    });

    if (!res.ok) {
      if (res.status === 401) {
        console.warn("401 no share box → redirecionando para login");
        location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search);
        return;
      }
      throw new Error(`HTTP ${res.status}`);
    }

    const j = await res.json().catch(() => null);
    if (!j || !j.ok || !j.url) {
      console.warn("Resposta inválida no share box:", j);
      return;
    }

    input.value = j.url;
    box.hidden = false;

    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(input.value);
        msg.hidden = false;
        setTimeout(() => msg.hidden = true, 2500);
      } catch (err) {
        console.warn("Clipboard error:", err);
        alert("Não foi possível copiar. Copie manualmente.");
      }
    });
  } catch (err) {
    console.error("Share box error:", err);
  }
}

/* ======================================================================
   BOOTSTRAP
   ====================================================================== */
window.addEventListener("DOMContentLoaded", async () => {
  bindUI();

  const btnReg = $("#btnGoRegistration");
  if (btnReg) btnReg.href = withToken("/registration");

  const btnPainel = $("#btnGoPainelUi");
  if (btnPainel) btnPainel.href = withToken("/painel/ui");

  await mountShareBox();

  try {
    await carregarLista();
    if (state.alunos.length) {
      await selecionar(state.alunos[0].id);
    } else {
      pintarSemSelecao();
    }
  } catch (e) {
    tratarErroGlobal(e);
  }
});

/* ======================================================================
   CARREGAR LISTA LADO ESQUERDO
   ====================================================================== */
async function carregarLista() {

  const j = await fetchJSON(API.list(state.q, state.page, state.per));

  state.alunos = j.rows || [];
  state.total  = j.total ?? 0;
  state.pages  = j.pages ?? 1;
  state.page   = j.page ?? 1;

  const box = $("#lista");
  box.innerHTML = "";

  if (!state.alunos.length) {

    box.innerHTML =
      '<div class="text-sm text-slate-500">Nenhum registro encontrado.</div>';

  } else {

    const frag = document.createDocumentFragment();

    for (const a of state.alunos) {

      const btn = document.createElement("button");

      btn.type = "button";

      btn.className =
        "w-full text-left p-3 rounded-xl border bg-white/80 dark:bg-slate-900/60 " +
        "hover:bg-emerald-50 dark:hover:bg-slate-800 border-slate-200 dark:border-slate-700 " +
        "transition-colors";

      btn.innerHTML = `
        <div class="font-semibold truncate">${esc(a.nome_completo || "—")}</div>
        <div class="text-xs text-slate-500 dark:text-slate-400 truncate">
          ${esc(a.email || "—")} • ${esc(a.pais || "—")} • ${esc(a.documento_valor || "—")}
        </div>
      `;

      btn.onclick = () => selecionar(a.id);

      frag.appendChild(btn);

    }

    box.appendChild(frag);

  }

  $("#metaLista").textContent = `${state.total} total`;
  $("#pgInfo").textContent    = `pág ${state.page}/${state.pages}`;
  $("#prev").disabled         = state.page <= 1;
  $("#next").disabled         = state.page >= state.pages;

}

/* ======================================================================
   CARREGAR DETALHE DO ALUNO
   ====================================================================== */
async function selecionar(dados_id) {
  const j = await fetchJSON(API.view(dados_id));
  state.blocks = j.blocks || {};
  state.pkmap  = j.pkmap  || {};
  const leadArr = state.blocks["dados_global"] || [];
  state.selecionado = leadArr.length ? leadArr[0] : null;

  const lead = state.selecionado || {};

  $("#alunoNome").textContent  = lead.nome_completo   || "—";
  $("#alunoEmail").textContent = lead.email           || "—";
  $("#alunoPais").textContent  = lead.pais            || "—";
  $("#alunoDoc").textContent   = lead.documento_valor || "—";

  renderGeral();
  renderContatoActions();
  renderEndereco();
  renderProcessos();
  renderEtapas();
  renderUploads();
  renderRastreio();
  renderMeta();
}

function pintarSemSelecao() {
  $("#alunoNome").textContent  = "—";
  $("#alunoEmail").textContent = "—";
  $("#alunoPais").textContent  = "—";
  $("#alunoDoc").textContent   = "—";
  const ids = [
    "geralForm",
    "contatoActions",
    "endBlock",
    "docsBlock",
    "procBlock",
    "etapasBlock",
    "uploadsBlock",
    "rastreioBlock",
    "metaBlock",
  ];
  for (const id of ids) {
    const el = $("#" + id);
    if (el) {
      el.innerHTML =
        '<div class="text-sm text-slate-500">Sem dados.</div>';
    }
  }
}

/* ======================================================================
   RENDER — GERAL  (AJUSTADO – DOCUMENTOS CONCENTRADOS AQUI)
   ====================================================================== */
function renderGeral() {
  const box = $("#geralForm");
  box.innerHTML = "";
  const lead = state.selecionado || {};

  // Seções existentes – removidos origem_form, status e documento_tipo
  const sections = [
    { title: "Dados Pessoais", fields: [
      "nome_completo", "email", "telefone_e164",
      "pais", "country_name", "data_nascimento", "cidade_nascimento", "sexo"
    ]},
    { title: "Curso Superior", fields: [
      "nome_curso", "data_inicio", "data_fim_curso_superior", "cidade_fim_curso",
      "data_colecao_grau", "data_expedicao", "reconhecimento_mec_curso", "status_diploma"
    ]},
    { title: "Instituição do Curso", fields: [
      "nome_instituicao", "endereco_instituicao", "reconhecimento_mec_instituicao"
    ]},
    { title: "Ensino Médio", fields: [
      "instituto_secundaria", "data_fim_secundaria"
    ]},
    { title: "Outros", fields: [
      "codigo_consulta"  // só isso sobrou aqui
    ]}
  ];

sections.forEach(section => {

  if (!section.fields.some(f => lead[f] !== undefined)) return;

  const sectionDiv = document.createElement("div");
  sectionDiv.className = "border-t border-slate-300 dark:border-slate-700 pt-4 mt-4";

  const title = document.createElement("h4");
  title.className = "text-sm font-semibold text-slate-700 dark:text-slate-300 mb-3";
  title.textContent = section.title;

  sectionDiv.appendChild(title);

  const grid = document.createElement("div");
  grid.className = "grid grid-cols-1 md:grid-cols-2 gap-4";

  section.fields.forEach(f => {

    if (lead[f] === undefined) return;

    const wrap = document.createElement("div");
    wrap.className = "space-y-1";

    let v = lead[f] ?? "";
    let inputHTML = `<input class="input" name="${esc(f)}" value="${esc(v)}" />`;


    /* ---------------- SEXO ---------------- */

    if (f === "sexo") {

      inputHTML = `
        <select class="input" name="sexo">
          <option value="">Selecione</option>
          <option value="Masculino" ${v === "Masculino" ? "selected" : ""}>Masculino</option>
          <option value="Feminino" ${v === "Feminino" ? "selected" : ""}>Feminino</option>
          <option value="Outro" ${v === "Outro" ? "selected" : ""}>Outro</option>
          <option value="Prefiro não informar" ${v === "Prefiro não informar" ? "selected" : ""}>Prefiro não informar</option>
        </select>
      `;

    }


    /* ---------------- STATUS DIPLOMA ---------------- */

    else if (f === "status_diploma") {

      inputHTML = `
        <select class="input" name="status_diploma">
          <option value="">Selecione</option>
          <option value="Ativo" ${v === "Ativo" ? "selected" : ""}>Ativo</option>
          <option value="Inativo" ${v === "Inativo" ? "selected" : ""}>Inativo</option>
          <option value="Congelado" ${v === "Congelado" ? "selected" : ""}>Congelado</option>
        </select>
      `;

    }


    /* ---------------- ENSINO MÉDIO (APENAS ANO) ---------------- */

    else if (f === "data_fim_secundaria") {

      let yearVal = "";

      if (v && v !== "0000-00-00") {
        const strV = String(v);
        yearVal = strV.split("-")[0];
      }

      inputHTML = `
        <input
          class="input"
          name="${esc(f)}"
          type="number"
          min="1900"
          max="2100"
          placeholder="Ano"
          value="${esc(yearVal)}"
        />
      `;

    }


    /* ---------------- OUTRAS DATAS ---------------- */

    else if (f.includes("data_")) {

      let dateVal = "";
      let strV = v != null ? String(v) : "";

      if (strV && strV !== "0000-00-00" && strV.trim()) {

        const d = new Date(strV);

        if (!isNaN(d.getTime())) {
          dateVal = d.toISOString().split("T")[0];
        }

      }

      inputHTML = `
        <input
          class="input"
          name="${esc(f)}"
          type="date"
          value="${dateVal}"
        />
      `;

    }


    /* ---------------- MONTAGEM FINAL ---------------- */

    wrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">${esc(f)}</label>
      ${inputHTML}
    `;

    grid.appendChild(wrap);

  });

  sectionDiv.appendChild(grid);
  box.appendChild(sectionDiv);

});
// NOVA SEÇÃO: Dados de Identificação e Filiação
const docSection = document.createElement("div");
docSection.className = "border-t border-slate-300 dark:border-slate-700 pt-6 mt-6 bg-slate-50 dark:bg-slate-800/30 p-5 rounded-xl shadow-sm";

const docTitle = document.createElement("h4");
docTitle.className = "text-lg font-bold text-slate-800 dark:text-slate-200 mb-4";
docTitle.textContent = "Dados de Identificação e Filiação";
docSection.appendChild(docTitle);

const docList = document.createElement("div");
docList.className = "space-y-4";  // uma abaixo da outra

// Puxa de doc_br ou lead
const docBr = (state.blocks["doc_br"] || [])[0] || {};
const allDocData = { ...lead, ...docBr };

const docFields = [
  { label: "CPF", key: "documento_valor" },
  { label: "RG", key: "rg" },
  { label: "Órgão Emissor", key: "orgao_emissor" },
  { label: "UF (RG)", key: "rg_uf" },
  { label: "Data de Emissão (RG)", key: "rg_data_emissao" },
  { label: "Nome do Pai", key: "nome_pai" },
  { label: "Nome da Mãe", key: "nome_mae" }
];

docFields.forEach(field => {
  const value = allDocData[field.key] ?? "";
  if (!value && field.key !== "documento_valor") return; // pula vazio, menos CPF

  const wrap = document.createElement("div");
  wrap.className = "space-y-1";

  let inputHTML = `<input class="input w-full" name="${esc(field.key)}" value="${esc(value)}" />`;

  if (field.key.includes("data_emissao")) {
    let dateVal = "";
    if (value && value !== "0000-00-00") {
      const d = new Date(value);
      if (!isNaN(d.getTime())) dateVal = d.toISOString().split("T")[0];
    }
    inputHTML = `<input class="input w-full" name="${esc(field.key)}" type="date" value="${dateVal}" />`;
  }

  wrap.innerHTML = `
    <label class="text-sm font-medium text-slate-600 dark:text-slate-300 block">${field.label}</label>
    ${inputHTML}
  `;
  docList.appendChild(wrap);
});

docSection.appendChild(docList);
box.appendChild(docSection);

// Caso não tenha nada
if (!docList.hasChildNodes()) {
  docSection.innerHTML += '<p class="text-sm text-slate-500 mt-4 italic">Nenhum dado de identificação ou filiação cadastrado.</p>';
}
}

/* ======================================================================
   RENDER — META / TÉCNICO (mantido, mas com formatação)
   ====================================================================== */
function renderMeta() {
  const block = $("#metaBlock");
  block.innerHTML = "";
  const lead = state.selecionado || {};
  const wrap = document.createElement("div");
  wrap.className = "kv";

  for (const f of META_FIELDS) {
    const d = document.createElement("div");
    let v = lead[f];
    if (v == null) v = "—";
    if (f.includes("criado_em") || f.includes("atualizado_em") || f.includes("timestamp")) {
      v = formatBRDateTime(v);
    }
    d.innerHTML = `
      <label>${esc(f)}</label>
      <div class="v break-all">${esc(String(v))}</div>
    `;
    wrap.appendChild(d);
  }

  block.appendChild(wrap);
}

/* ======================================================================
   RENDER — CONTATO (WhatsApp / Email) — mantido
   ====================================================================== */
function renderContatoActions() {
  const box = $("#contatoActions");
  if (!box) return;
  box.innerHTML = "";

  const lead  = state.selecionado || {};
  const phone = lead.telefone_e164 || "";
  const email = lead.email || "";

  if (phone) {
    const digits = String(phone).replace(/\D+/g, "");
    if (digits) {
      const wa = document.createElement("a");
      wa.href   = `https://wa.me/${digits}`;
      wa.target = "_blank";
      wa.rel    = "noopener";
      wa.className =
        "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs " +
        "bg-emerald-600 text-white hover:bg-emerald-700 transition-colors";
      wa.innerHTML = `
        <span class="inline-flex w-4 h-4 items-center justify-center rounded-full bg-white/10">
          <span class="text-[11px]">WA</span>
        </span>
        <span>${esc(phone)}</span>
      `;
      box.appendChild(wa);
    }
  }

  if (email) {
    const mail = document.createElement("a");
    mail.href = `mailto:${encodeURIComponent(email)}`;
    mail.className =
      "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs " +
      "bg-slate-900 text-white hover:bg-slate-800 dark:bg-slate-700 dark:hover:bg-slate-600 transition-colors";
    mail.innerHTML = `
      <span class="inline-flex w-4 h-4 items-center justify-center rounded-full bg-white/10">
        <span class="text-[11px]">@</span>
      </span>
      <span>${esc(email)}</span>
    `;
    box.appendChild(mail);
  }

  if (!box.children.length) {
    box.innerHTML =
      '<div class="text-xs text-slate-500">Sem telefone ou e-mail cadastrados.</div>';
  }
}

/* ======================================================================
   RENDER — ENDEREÇO (mantido)
   ====================================================================== */
function renderEndereco() {
  const block = $("#endBlock");
  block.innerHTML = "";
  const rows = state.blocks["dados_enderecos"] || [];

  if (!rows.length) {
    block.innerHTML =
      '<div class="text-sm text-slate-500">Sem endereços.</div>';
    return;
  }

  for (const r of rows) {
    const card = document.createElement("div");
    card.className =
      "rounded-xl border p-4 border-slate-200 dark:border-slate-700 bg-white/80 dark:bg-slate-900/70";

    const linha1 = [r.address_line1, r.address_number]
      .filter(Boolean)
      .join(", ");

    const linha2 = r.address_line2 || "";

    const cidadeEstado = [r.city, r.state_region]
      .filter(Boolean)
      .join(" - ");

    const pais = r.pais || "";

    const criadoEm = formatBRDateTime(r.criado_em || "—");

    card.innerHTML = `
      <div class="space-y-1">
        <div class="font-semibold text-base">
          ${esc(linha1 || "—")}
        </div>

        ${
          linha2
            ? `<div class="text-sm text-slate-500">${esc(linha2)}</div>`
            : ""
        }

        <div class="text-sm text-slate-600 dark:text-slate-300">
          ${esc(cidadeEstado || "—")}
        </div>

        <div class="text-sm text-slate-500">
          ${esc(r.postal_code || "")} ${esc(pais)}
        </div>
      </div>

      <div class="mt-3 text-xs text-slate-400">
        Criado em: ${esc(criadoEm)}
      </div>
    `;

    block.appendChild(card);
  }
}

/* ======================================================================
   RENDER — DOCS (mantido)
   ====================================================================== */
function renderDocs() {
  const block = $("#docsBlock");
  block.innerHTML = "";
  let count = 0;

  for (const t of DOC_TABLES) {
    const rows = state.blocks[t] || [];
    if (!rows.length) continue;
    count += rows.length;

    for (const r of rows) {
      block.appendChild(cardLinha(t, r));
    }
  }

  if (!count) {
    block.innerHTML =
      '<div class="text-sm text-slate-500">Sem registros de doc_*.</div>';
  }
}

/* ======================================================================
   RENDER — DOCUMENTOS (layout melhorado, profissional e bonito)
   ====================================================================== */
function renderProcessos() {
  const block = $("#procBlock");
  block.innerHTML = "";
  const lead = state.selecionado || {};

  if (!lead.id) {
    block.innerHTML = '<div class="text-center py-12 text-slate-500 dark:text-slate-400 text-lg">Selecione um aluno para gerenciar documentos.</div>';
    return;
  }

  // Padrão de nomeação que você pediu
  const codigo = lead.codigo_consulta || "sem-codigo";

  const docs = [
    { key: "arquivo_diploma",    label: "Diploma",         icon: "📜", color: "text-blue-600 dark:text-blue-400",   defaultName: `${codigo}_diploma` },
    { key: "arquivo_historico",  label: "Histórico",       icon: "📚", color: "text-emerald-600 dark:text-emerald-400", defaultName: `${codigo}_historico` },
    { key: "arquivo_declaracao", label: "Declaração",      icon: "📄", color: "text-purple-600 dark:text-purple-400",  defaultName: `${codigo}_declaracao` },
    { key: "arquivo_xml",        label: "XML de Validação", icon: "🗂️", color: "text-amber-600 dark:text-amber-400",   defaultName: `${codigo}_xml` }
  ];

  docs.forEach(doc => {
    const filePath = lead[doc.key];
    const fileName = filePath ? filePath.split('/').pop() : null;
    const hasFile = !!fileName && fileName !== "NULL" && fileName.trim() !== "";

    const card = document.createElement("div");
    card.className = `rounded-2xl border ${hasFile ? 'border-slate-300 dark:border-slate-600' : 'border-dashed border-slate-400 dark:border-slate-600'} 
                      bg-white dark:bg-slate-800 shadow-md hover:shadow-lg transition-all duration-200 overflow-hidden`;

    card.innerHTML = `
      <div class="p-5 border-b ${hasFile ? 'border-slate-200 dark:border-slate-700' : 'bg-slate-50 dark:bg-slate-700/30'}">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-4">
            <span class="text-4xl ${doc.color}">${doc.icon}</span>
            <div>
              <h4 class="font-bold text-lg text-slate-800 dark:text-slate-100">${doc.label}</h4>
              <p class="text-sm ${hasFile ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-500 dark:text-slate-400'}">
                ${hasFile ? 'Documento ativo' : 'Nenhum arquivo enviado'}
              </p>
            </div>
          </div>

          <div class="flex items-center gap-3">
            ${hasFile ? `
              <a href="/admin/upload/${lead.id}/${doc.key}" target="_blank"
                 class="btn bg-blue-600 hover:bg-blue-700 text-white text-sm px-4 py-2 rounded-lg transition-colors">
                Baixar
              </a>
            ` : ''}
            <button class="btn ${hasFile ? 'bg-red-600 hover:bg-red-700' : 'bg-emerald-600 hover:bg-emerald-700'} text-white text-sm px-4 py-2 rounded-lg transition-colors"
                    onclick="toggleDoc('${doc.key}', ${hasFile ? 'true' : 'false'})">
              ${hasFile ? 'Inativar' : 'Ativar'}
            </button>
          </div>
        </div>
      </div>

      <div class="p-5">
        ${hasFile ? `
          <div class="border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden bg-white dark:bg-slate-900">
            ${fileName.toLowerCase().endsWith('.pdf') ? `
              <iframe src="/admin/upload/${lead.id}/${doc.key}" class="w-full h-96 md:h-[500px]"></iframe>
            ` : fileName.toLowerCase().match(/\.(jpg|jpeg|png|gif)$/i) ? `
              <img src="/admin/upload/${lead.id}/${doc.key}" class="w-full h-auto max-h-[500px] object-contain mx-auto">
            ` : `
              <div class="text-center py-12 text-slate-500 dark:text-slate-400">
                Pré-visualização não disponível para este formato
              </div>
            `}
          </div>
          <p class="text-xs text-slate-500 dark:text-slate-400 mt-3 text-center">
            Arquivo: <strong>${fileName}</strong>
          </p>
        ` : `
          <div class="text-center py-8 border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-xl bg-slate-50 dark:bg-slate-800/50">
            <p class="text-lg font-medium text-slate-600 dark:text-slate-300 mb-4">
              Nenhum arquivo enviado ainda
            </p>
            <label class="cursor-pointer inline-flex items-center gap-2 bg-emerald-600 hover:bg-emerald-700 text-white text-sm px-5 py-2.5 rounded-lg transition-colors">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              Enviar novo arquivo
              <input type="file" accept=".pdf,image/*" class="hidden" onchange="uploadDoc('${doc.key}', this.files[0])" />
            </label>
            <p class="text-xs text-slate-500 dark:text-slate-400 mt-3">
              Formatos aceitos: PDF, JPG, PNG
            </p>
          </div>
        `}
      </div>
    `;

    block.appendChild(card);
  });
}

// Função para fazer upload do arquivo novo
async function uploadDoc(key, file) {
  if (!file) return;

  const lead = state.selecionado;
  if (!lead || !lead.id) return alert("Selecione um aluno primeiro.");

  const formData = new FormData();
  formData.append("file", file);
  formData.append("column", key);

  try {
    const res = await fetch(`/admin/upload/${lead.id}`, {
      method: "POST",
      body: formData,
      credentials: "include"
    });

    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const j = await res.json();
    if (!j.ok) throw new Error(j.error || "Falha no upload");

    await selecionar(lead.id);
    alert(`Upload de ${key.replace('arquivo_', '').toUpperCase()} concluído!`);
  } catch (e) {
    alert("Erro no upload: " + e.message);
    console.error(e);
  }
}

// Função para ativar/inativar (mantida, mas agora com padrão de nome)
async function toggleDoc(key, isActive) {
  const lead = state.selecionado;
  if (!lead || !lead.id) return alert("Selecione um aluno primeiro.");

  const confirmMsg = isActive 
    ? `Tem certeza que deseja INATIVAR? O campo será limpo (NULL).`
    : `Ativar novamente?`;

  if (!confirm(confirmMsg)) return;

  try {
    const payload = {};
    payload[key] = isActive ? null : lead[`old_${key}`] || lead[key]; // restaura se tinha antes

    const j = await fetchJSON(`/admin/records/table/dados_global/${lead.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    if (j.ok === false) throw new Error(j.error || "Falha ao atualizar");

    await selecionar(lead.id);
    alert(isActive ? "Documento inativado (campo limpo)." : "Documento ativado novamente.");
  } catch (e) {
    alert("Erro ao atualizar: " + e.message);
  }
}

/* ======================================================================
   RENDER — ETAPAS (mantido)
   ====================================================================== */
function renderEtapas() {
  const block = $("#etapasBlock");
  block.innerHTML = "";

  const lead = state.selecionado || {};
  const pkField = state.pkmap["dados_global"] || "id";
  const pkVal   = lead ? lead[pkField] : null;
  const faseAtual = Number(lead?.processo_fases || 1);

  const faseBox = document.createElement("div");
  faseBox.className =
    "mb-4 p-3 rounded-xl border border-slate-300 dark:border-slate-700 " +
    "bg-white/70 dark:bg-slate-900/60 space-y-2";

  const lbl = document.createElement("label");
  lbl.className = "text-xs font-medium text-slate-500";
  lbl.textContent = "Fase do processo (processo_fases)";

  const faseSelect = document.createElement("select");
  faseSelect.className = "input";
  faseSelect.name = "processo_fases";

  PROCESSO_FASES_OPTIONS.forEach((f) => {
    const opt = document.createElement("option");
    opt.value = String(f.id);
    opt.textContent = f.label;
    if (f.id === faseAtual) opt.selected = true;
    faseSelect.appendChild(opt);
  });

  const btnSalvarFase = document.createElement("button");
  btnSalvarFase.type = "button";
  btnSalvarFase.className = "btn mt-2";
  btnSalvarFase.textContent = "Salvar fase";

  btnSalvarFase.onclick = async () => {
    try {
      if (!pkVal) return;

      const ok = await showConfirm(
        "Confirmar alteração da fase do processo para " + faseSelect.value + "?",
        "Salvar fase"
      );
      if (!ok) return;

      const payload = { processo_fases: Number(faseSelect.value) };

      const j = await fetchJSON(API.patch("dados_global", pkVal), {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(payload),
      });
      if (j.ok === false) throw new Error(j.error || "Falha ao salvar fase.");

      await selecionar(pkVal);
      alert("Fase do processo atualizada com sucesso.");
    } catch (e) {
      tratarErroGlobal(e);
    }
  };

  faseBox.appendChild(lbl);
  faseBox.appendChild(faseSelect);
  faseBox.appendChild(btnSalvarFase);
  block.appendChild(faseBox);

  const rows = state.blocks[ETAPAS_TABLE] || [];

  if (!rows.length) {
    const msg = document.createElement("div");
    msg.className = "text-sm text-slate-500";
    msg.textContent = "Sem etapas.";
    block.appendChild(msg);
    return;
  }

  const ORDER = [
    "processo_id",
    "ordem",
    "nome",
    "rotulo",
    "status",
    "peso",
    "timer_started_at",
    "timer_sla_hours",
    "concluida_em",
  ];

  for (const r of rows) {
    r.timer_started_at = formatBRDateTime(r.timer_started_at);
    r.concluida_em = formatBRDateTime(r.concluida_em);
    block.appendChild(cardLinha(ETAPAS_TABLE, r, ORDER));
  }
}

/* ======================================================================
   RENDER — UPLOADS (mantido)
   ====================================================================== */
function renderUploads() {
  const block = $("#uploadsBlock");
  block.innerHTML = "";
  const rows = state.blocks["dados_uploads"] || [];

  if (!rows.length) {
    block.innerHTML =
      '<div class="text-sm text-slate-500">Sem uploads.</div>';
    return;
  }

  rows.forEach((r) => {
    const card = document.createElement("div");
    card.className =
      "rounded-xl border p-4 border-slate-200 dark:border-slate-700 bg-white/80 dark:bg-slate-900/70";

    let preview = "";

    if (r.mime && r.mime.includes("image")) {
      preview = `
        <img src="/admin/upload/${r.id}"
             class="mt-3 rounded-lg max-w-xs border border-slate-300 dark:border-slate-700">
      `;
    } else if (r.mime && r.mime.includes("pdf")) {
      preview = `
        <iframe src="/admin/upload/${r.id}"
                class="mt-3 w-full h-96 rounded-lg border border-slate-300 dark:border-slate-700"></iframe>
      `;
    }

    card.innerHTML = `
      <div class="flex justify-between items-center">
        <div>
          <div class="font-semibold">${esc(r.tipo || "Arquivo")}</div>
          <div class="text-xs text-slate-500">${esc(r.mime || "")}</div>
        </div>
        <div class="text-xs text-slate-400">
          ${(r.tamanho_bytes / 1024).toFixed(1)} KB
        </div>
      </div>

      ${preview}

      <div class="mt-3 flex gap-4 text-sm">
        <a href="/admin/upload/${r.id}" target="_blank"
           class="text-blue-500 hover:underline">Abrir</a>
        <a href="/admin/upload/${r.id}" download
           class="text-green-500 hover:underline">Baixar</a>
      </div>
    `;

    block.appendChild(card);
  });
}

/* ======================================================================
   RENDER — RASTREIO (mantido)
   ====================================================================== */
function renderRastreio() {
  const block = $("#rastreioBlock");
  block.innerHTML = "";
  const rows = state.blocks["rastreios"] || [];

  if (!rows.length) {
    block.innerHTML =
      '<div class="text-sm text-slate-500">Sem rastreio ativo.</div>';
    return;
  }

  const ORDER = ["codigo", "processo_id", "criado_em", "expires_at"];

  for (const r of rows) {
    r.criado_em = formatBRDateTime(r.criado_em);
    r.expires_at = formatBRDateTime(r.expires_at);
    block.appendChild(cardLinha("rastreios", r, ORDER));
  }
}

/* ======================================================================
   RENDER — META / TÉCNICO (mantido)
   ====================================================================== */
function renderMeta() {
  const block = $("#metaBlock");
  block.innerHTML = "";
  const lead = state.selecionado || {};
  const wrap = document.createElement("div");
  wrap.className = "kv";

  for (const f of META_FIELDS) {
    const d = document.createElement("div");
    let v = lead[f];
    if (v == null) v = "—";
    if (f.includes("criado_em") || f.includes("atualizado_em") || f.includes("timestamp")) {
      v = formatBRDateTime(v);
    }
    d.innerHTML = `
      <label>${esc(f)}</label>
      <div class="v break-all">${esc(String(v))}</div>
    `;
    wrap.appendChild(d);
  }

  block.appendChild(wrap);
}

/* ======================================================================
   RECÁLCULO AUTOMÁTICO DO PROGRESSO (processo_etapas) — mantido
   ====================================================================== */
async function recalcProcessProgress(processoId) {
  try {
    const allEtapas = state.blocks[ETAPAS_TABLE] || [];
    const rows = allEtapas.filter(
      (r) => String(r.processo_id) === String(processoId)
    );
    if (!rows.length) return;

    let totalPeso = 0;
    let donePeso  = 0;
    const norm = (s) => String(s || "").trim().toLowerCase();

    for (const r of rows) {
      const p = parseFloat(r.peso) || 0;
      totalPeso += p;
      if (norm(r.status) === "concluida") donePeso += p;
    }

    const pct =
      totalPeso > 0 ? Math.round((donePeso * 100) / totalPeso) : 0;

    let status_global = "pendente";
    if (pct >= 100) status_global = "concluido";
    else if (pct > 0) status_global = "andamento";

    let etapa_atual = null;
    const ordered = rows
      .slice()
      .sort((a, b) => (a.ordem || 0) - (b.ordem || 0));
    const firstNotDone = ordered.find(
      (r) => norm(r.status) !== "concluida"
    );
    if (firstNotDone) etapa_atual = firstNotDone.ordem;
    else if (ordered.length) etapa_atual = ordered[ordered.length - 1].ordem;

    const pkProc  = state.pkmap[PROCESS_TABLE] || "id";
    const procRows = state.blocks[PROCESS_TABLE] || [];
    const procRow  = procRows.find(
      (p) => String(p[pkProc]) === String(processoId)
    );
    const pkVal = procRow ? procRow[pkProc] : processoId;

    const payload = {
      progresso_total: pct,
      status_global,
    };
    if (etapa_atual != null) payload.etapa_atual = etapa_atual;

    await fetchJSON(API.patch(PROCESS_TABLE, pkVal), {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        "X-Requested-With": "XMLHttpRequest",
      },
      body: JSON.stringify(payload),
    });
  } catch (e) {
    console.warn("Erro recalcProcessProgress:", e);
  }
}

/* ======================================================================
   CARD GENÉRICO + FORM ESPECIAL PARA PROCESSOS / ETAPAS — mantido
   ====================================================================== */
function cardLinha(table, row, fields) {
  const pk = state.pkmap[table] || "id";
  const card = document.createElement("div");
  card.className =
    "rounded-xl border p-3 border-slate-200 dark:border-slate-700 bg-white/80 dark:bg-slate-900/70";

  const header = document.createElement("div");
  header.className = "flex items-center justify-between mb-2";

  header.innerHTML = `
    <div class="text-xs font-semibold text-slate-700 dark:text-slate-100">
      ${esc(table)}
      <span class="ml-2 badge">PK: ${esc(row[pk])}</span>
    </div>
    <div class="flex items-center gap-2">
      <button class="btn-ghost px-3 text-xs" data-act="edit">Editar</button>
      <button class="btn-ghost px-3 text-xs text-red-600" data-act="del">Excluir</button>
    </div>
  `;

  const body = document.createElement("div");
  body.className = "kv";

  const HIDE = new Set(["id", "dados_id"]);

  if (table === PROCESS_TABLE) {
    const info = document.createElement("div");
    info.className = "grid gap-2 md:grid-cols-2";

    const statusWrap = document.createElement("div");
    statusWrap.className = "space-y-1";
    const statusSelect = document.createElement("select");
    statusSelect.name = "status_global";
    statusSelect.className = "input";
    const statusOpts = ["pendente", "andamento", "concluido"];
    statusOpts.forEach((opt) => {
      const o = document.createElement("option");
      o.value = opt;
      o.textContent = opt;
      if (String(row.status_global || "").toLowerCase() === opt) {
        o.selected = true;
      }
      statusSelect.appendChild(o);
    });
    statusWrap.innerHTML =
      '<label class="text-xs font-medium text-slate-500">status_global</label>';
    statusWrap.appendChild(statusSelect);
    info.appendChild(statusWrap);

    const etapaWrap = document.createElement("div");
    etapaWrap.className = "space-y-1";
    etapaWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">etapa_atual</label>
      <input class="input" name="etapa_atual" value="${esc(
        row.etapa_atual ?? ""
      )}" />
    `;
    info.appendChild(etapaWrap);

    const progWrap = document.createElement("div");
    progWrap.className = "space-y-1";
    progWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">progresso_total (%)</label>
      <input class="input" name="progresso_total" value="${esc(
        row.progresso_total ?? ""
      )}" />
    `;
    info.appendChild(progWrap);

    const rastWrap = document.createElement("div");
    rastWrap.className = "space-y-1";
    rastWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">rastreio_codigo</label>
      <input class="input" name="rastreio_codigo" value="${esc(
        row.rastreio_codigo ?? ""
      )}" />
    `;
    info.appendChild(rastWrap);

    const rastExpWrap = document.createElement("div");
    rastExpWrap.className = "space-y-1";
    rastExpWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">rastreio_expires_at</label>
      <input class="input" name="rastreio_expires_at" value="${esc(
        formatBRDateTime(row.rastreio_expires_at ?? "")
      )}" />
    `;
    info.appendChild(rastExpWrap);

    const btnSave = document.createElement("button");
    btnSave.type = "button";
    btnSave.className = "btn mt-2";
    btnSave.textContent = "Salvar processo";

    btnSave.addEventListener("click", async () => {
      try {
        const ok = await showConfirm(
          "Salvar alterações deste processo (progresso / rastreio)?",
          "Salvar processo"
        );
        if (!ok) return;

        const payload = {};
        const inputs = info.querySelectorAll("input, select");
        inputs.forEach((i) => {
          payload[i.name] = i.value;
        });

        const j = await fetchJSON(API.patch(table, row[pk]), {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
            "X-Requested-With": "XMLHttpRequest",
          },
          body: JSON.stringify(payload),
        });
        if (j.ok === false) throw new Error(j.error || "Erro ao salvar processo");

        if (state.selecionado?.id) {
          await selecionar(state.selecionado.id);
        }
        alert("Processo salvo e progresso atualizado.");
      } catch (e) {
        tratarErroGlobal(e);
      }
    });

    body.appendChild(info);
    body.appendChild(btnSave);
  } else if (table === ETAPAS_TABLE) {
    const info = document.createElement("div");
    info.className = "grid gap-2 md:grid-cols-2";

    const ordemWrap = document.createElement("div");
    ordemWrap.className = "space-y-1";
    ordemWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">ordem</label>
      <div class="v break-all">${esc(row.ordem ?? "—")}</div>
    `;
    info.appendChild(ordemWrap);

    const rotuloWrap = document.createElement("div");
    rotuloWrap.className = "space-y-1";
    rotuloWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">rotulo</label>
      <input class="input" name="rotulo" value="${esc(
        row.rotulo ?? ""
      )}" />
    `;
    info.appendChild(rotuloWrap);

    const statusWrap = document.createElement("div");
    statusWrap.className = "space-y-1";
    const sSel = document.createElement("select");
    sSel.name = "status";
    sSel.className = "input";
    const curStatus = String(row.status || "").toLowerCase();
    ETAPA_STATUS_OPTIONS.forEach((opt) => {
      const o = document.createElement("option");
      o.value = opt;
      o.textContent = opt;
      if (curStatus === opt) o.selected = true;
      sSel.appendChild(o);
    });
    statusWrap.innerHTML =
      '<label class="text-xs font-medium text-slate-500">status</label>';
    statusWrap.appendChild(sSel);
    info.appendChild(statusWrap);

    const pesoWrap = document.createElement("div");
    pesoWrap.className = "space-y-1";
    pesoWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">peso</label>
      <input class="input" name="peso" value="${esc(row.peso ?? "")}" />
    `;
    info.appendChild(pesoWrap);

    const tStartWrap = document.createElement("div");
    tStartWrap.className = "space-y-1";
    tStartWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">timer_started_at</label>
      <input class="input" name="timer_started_at" value="${esc(
        formatBRDateTime(row.timer_started_at ?? "")
      )}" />
    `;
    info.appendChild(tStartWrap);

    const slaWrap = document.createElement("div");
    slaWrap.className = "space-y-1";
    slaWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">timer_sla_hours</label>
      <input class="input" name="timer_sla_hours" value="${esc(
        row.timer_sla_hours ?? ""
      )}" />
    `;
    info.appendChild(slaWrap);

    const conclWrap = document.createElement("div");
    conclWrap.className = "space-y-1";
    conclWrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">concluida_em</label>
      <input class="input" name="concluida_em" value="${esc(
        formatBRDateTime(row.concluida_em ?? "")
      )}" />
    `;
    info.appendChild(conclWrap);

    const btnSave = document.createElement("button");
    btnSave.type = "button";
    btnSave.className = "btn mt-2";
    btnSave.textContent = "Salvar etapa";

    btnSave.addEventListener("click", async () => {
      try {
        const ok = await showConfirm(
          "Salvar alterações desta etapa e recalcular o progresso?",
          "Salvar etapa"
        );
        if (!ok) return;

        const oldStatus = String(row.status || "").toLowerCase();
        const newStatus = String(sSel.value || "").toLowerCase();

        const inpStart = info.querySelector("input[name='timer_started_at']");
        const inpSla   = info.querySelector("input[name='timer_sla_hours']");
        const inpEnd   = info.querySelector("input[name='concluida_em']");

        let timer_started_at = inpStart ? inpStart.value.trim() : "";
        let timer_sla_hours  = inpSla   ? inpSla.value.trim()   : "";
        let concluida_em     = inpEnd   ? inpEnd.value.trim()   : "";

        const agora = nowDbDateTime();

        if (newStatus === "andamento" && !timer_started_at) {
          timer_started_at = agora;
          if (oldStatus === "concluida" && concluida_em) {
            concluida_em     = "";
            timer_sla_hours  = "";
          }
        }

        if (newStatus === "concluida") {
          if (!timer_started_at) {
            timer_started_at = row.timer_started_at || agora;
          }
          if (!concluida_em) {
            concluida_em = agora;
          }
          const h = diffHours(timer_started_at, concluida_em);
          if (h != null) {
            timer_sla_hours = String(h);
          }
        }

        if (inpStart) inpStart.value = timer_started_at;
        if (inpEnd)   inpEnd.value   = concluida_em;
        if (inpSla)   inpSla.value   = timer_sla_hours;

        const payload = {};
        const inputs = info.querySelectorAll("input, select");
        inputs.forEach((i) => {
          payload[i.name] = i.value;
        });

        const j = await fetchJSON(API.patch(table, row[pk]), {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            Accept: "application/json",
            "X-Requested-With": "XMLHttpRequest",
          },
          body: JSON.stringify(payload),
        });
        if (j.ok === false) throw new Error(j.error || "Erro ao salvar etapa");

        if (row.processo_id != null) {
          await recalcProcessProgress(row.processo_id);
        }

        if (state.selecionado?.id) {
          await selecionar(state.selecionado.id);
        }
        alert("Etapa salva e progresso do processo recalculado.");
      } catch (e) {
        tratarErroGlobal(e);
      }
    });

    body.appendChild(info);
    body.appendChild(btnSave);
  } else {
    let cols;
    if (!fields || !fields.length) {
      cols = Object.keys(row).filter((k) => !HIDE.has(k));
    } else {
      const explicit = fields.slice();
      const extras = Object.keys(row).filter(
        (k) => !explicit.includes(k) && !HIDE.has(k)
      );
      cols = [...explicit, ...extras];
    }

    for (const f of cols) {
      const d = document.createElement("div");
      let v = row[f];
      if (v == null) v = "—";
      if (typeof v === "string" && v.startsWith("b64:")) {
        v = `[binário:${v.length - 4}b64]`;
      }
      if (f.includes("data_") || f.includes("criado_em") || f.includes("atualizado_em") || f.includes("expires_at") || f.includes("timestamp")) {
        v = formatBRDateTime(v);
      }
      d.innerHTML = `
        <label>${esc(f)}</label>
        <div class="v break-all">${esc(String(v))}</div>
      `;
      body.appendChild(d);
    }
  }

  header
    .querySelector("[data-act='edit']")
    .addEventListener("click", () => openEdit(table, row));
  header
    .querySelector("[data-act='del']")
    .addEventListener("click", () => delRow(table, row[pk]));

  card.append(header, body);
  return card;
}

/* ----------------------------- Modal editar ---------------------------- */
function openEdit(table, row) {
  const pk  = state.pkmap[table] || "id";
  const dlg = $("#editDlg");
  $("#editTitle").textContent = `Editar • ${table} • ${row[pk]}`;
  const box = $("#editFields");
  box.innerHTML = "";

  const NEVER = new Set(["id", "criado_em", "atualizado_em"]);
  const cols = Object.keys(row).filter((k) => !NEVER.has(k));

  for (const c of cols) {
    const wrap = document.createElement("div");
    wrap.className = "space-y-1";
    wrap.innerHTML = `
      <label class="text-xs font-medium text-slate-500">${esc(c)}</label>
      <input class="input" name="${esc(c)}" value="${esc(row[c] ?? "")}" />
    `;
    box.appendChild(wrap);
  }

  dlg.returnValue = "";
  dlg.showModal();

  $("#editSave").onclick = async (ev) => {
    ev.preventDefault();
    try {
      const ok = await showConfirm(
        "Tem certeza que deseja salvar as alterações deste registro?",
        "Salvar registro"
      );
      if (!ok) return;

      const payload = {};
      $$("#editFields input").forEach((i) => (payload[i.name] = i.value));

      const j = await fetchJSON(API.patch(table, row[pk]), {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify(payload),
      });
      if (j.ok === false) throw new Error(j.error || "Erro ao salvar");

      if (table === ETAPAS_TABLE && row.processo_id != null) {
        await recalcProcessProgress(row.processo_id);
      }

      dlg.close();
      if (state.selecionado?.id) {
        await selecionar(state.selecionado.id);
      }
      alert("Registro salvo com sucesso.");
    } catch (e) {
      tratarErroGlobal(e);
    }
  };
}

/* ------------------------------ Excluir row ---------------------------- */
async function delRow(table, pkval) {
  try {
    const ok = await showConfirm(
      "Tem certeza que deseja excluir este registro? Esta ação não pode ser desfeita.",
      "Excluir registro"
    );
    if (!ok) return;

    const j = await fetchJSON(API.del(table, pkval), {
      method: "DELETE",
    });
    if (j.ok === false) throw new Error(j.error || "Erro ao excluir");

    if (state.selecionado?.id) {
      await selecionar(state.selecionado.id);
    }
    alert("Registro excluído.");
  } catch (e) {
    tratarErroGlobal(e);
  }
}

/* ======================================================================
   NAVEGAÇÃO / BUSCA
   ====================================================================== */
function bindUI() {
  $("#btnBuscar").onclick = async () => {
    try {
      state.q = $("#q").value.trim();
      state.page = 1;
      await carregarLista();
      if (state.alunos.length) await selecionar(state.alunos[0].id);
      else pintarSemSelecao();
    } catch (e) {
      tratarErroGlobal(e);
    }
  };

  $("#prev").onclick = async () => {
    if (state.page > 1) {
      try {
        state.page--;
        await carregarLista();
      } catch (e) {
        tratarErroGlobal(e);
      }
    }
  };

  $("#next").onclick = async () => {
    if (state.page < state.pages) {
      try {
        state.page++;
        await carregarLista();
      } catch (e) {
        tratarErroGlobal(e);
      }
    }
  };

  $("#btnReload").onclick = async () => {
    try {
      if (state.selecionado?.id) await selecionar(state.selecionado.id);
    } catch (e) {
      tratarErroGlobal(e);
    }
  };

  $$(".tab-btn").forEach((btn) => {
    btn.onclick = () => {
      $$(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      $$("#painel > div").forEach((p) => p.classList.add("hidden"));
      $("#tab-" + tab).classList.remove("hidden");
    };
  });

  // Salvar geral
$("#btnSalvarGeral").onclick = async () => {
  const lead = state.selecionado;
  if (!lead || !lead.id) {
    alert("Nenhum aluno selecionado ou ID inválido.");
    console.error("SALVAR GERAL: state.selecionado inválido", state.selecionado);
    return;
  }

  const pkField = state.pkmap["dados_global"] || "id";
  const pkVal   = lead[pkField] || lead.id;  // fallback pro .id direto

  if (!pkVal || pkVal === "undefined") {
    alert("ID do aluno inválido (undefined). Selecione novamente.");
    console.error("SALVAR GERAL: pkVal inválido", pkVal, lead);
    return;
  }

  const ok = await showConfirm(
    "Deseja salvar as alterações do bloco GERAL?",
    "Salvar alterações"
  );
  if (!ok) return;

  const payload = {};
  $$("#geralForm input, #geralForm select, #geralForm textarea").forEach((i) => {
    if (i.name) payload[i.name] = i.value;
  });

  try {
    const j = await fetchJSON(`/admin/records/table/dados_global/${pkVal}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        "X-Requested-With": "XMLHttpRequest",
      },
      body: JSON.stringify(payload),
    });

    if (j.ok === false) throw new Error(j.error || "Erro ao salvar geral.");

    await selecionar(pkVal);  // recarrega o aluno
    alert("Alterações gerais salvas com sucesso.");
  } catch (e) {
    console.error("ERRO AO SALVAR GERAL:", e);
    alert("Erro ao salvar: " + e.message);
  }
};
}

/* ======================================================================
   ERROS GLOBAIS
   ====================================================================== */
function tratarErroGlobal(e) {
  const msg = String(e?.message || e);
  if (msg === "auth_required" || msg.startsWith("auth_redirect")) {
    const next = encodeURIComponent(location.pathname + location.search);
    location.href = `/login?next=${next}`;
    return;
  }
  console.error(e);
  alert("Erro: " + msg);
}

// Observer para formatar datas dinamicamente
const dateObserver = new MutationObserver(() => {
  document.querySelectorAll('.date-field').forEach(el => {
    const original = el.dataset.original || el.textContent;
    if (original) {
      el.dataset.original = original;
      el.textContent = formatBRDate(original);
    }
  });
});

// dateObserver.observe(document.body, { childList: true, subtree: true });