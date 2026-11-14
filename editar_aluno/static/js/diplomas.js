(() => {
  'use strict';

  /* ===================== Helpers ===================== */
  const $  = (sel, ctx=document) => ctx.querySelector(sel);
  const $$ = (sel, ctx=document) => Array.from(ctx.querySelectorAll(sel));
  const getQS = (k) => new URLSearchParams(location.search).get(k);
  const S = (v) => (v == null ? '' : String(v).trim());

  // Necessário para setSafePx (mantido) — base 297mm × 210mm em "10px por mm"
  const BASE_W = 2970;
  const BASE_H = 2100;

  // Flag de PDF/headless (usada em initScaling) + classe no <html>
  const PDF_MODE = getQS('pdf') === '1' || /HeadlessChrome/i.test(navigator.userAgent);
  if (PDF_MODE) document.documentElement.classList.add('pdf-mode');

  const setText = (id, val, fb='—') => {
    const el = document.getElementById(id);
    if (el) el.textContent = S(val) || fb;
  };
  const setSrc  = (id, val) => {
    const el = document.getElementById(id);
    if (el && S(val)) el.src = val;
  };

  // Datas
  const fmtDate = (s) => {
    if (!s) return '';
    const t = String(s).split('T')[0];
    const [y,m,d] = t.split('-').map(n => parseInt(n,10));
    if (!y || !m || !d) return s;
    return `${String(d).padStart(2,'0')}/${String(m).padStart(2,'0')}/${y}`;
  };
  const fmtExtenso = (s) => {
    if (!s) return '';
    const t = String(s).split('T')[0];
    const [y,m,d] = t.split('-').map(n => parseInt(n,10));
    if (!y || !m || !d) return s;
    const meses = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
    return `${d} de ${meses[m-1]} de ${y}`;
  };

  // Fetch com timeout + preload de imagens (usados em outras partes do arquivo)
  const fetchWithTimeout = (url, opts={}, ms=15000) => {
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), ms);
    return fetch(url, { ...opts, signal: ctrl.signal }).finally(() => clearTimeout(to));
  };
  const preloadImage = (src) => new Promise((resolve) => {
    if (!src) return resolve();
    const img = new Image();
    img.onload = img.onerror = () => resolve();
    img.src = src;
  });

  // Guarda último payload para pré-carregar no beforeprint
  let LAST_DATA = null;

  /* ===================== Proporção travada ===================== */
  function setSafePx(section, topPct, rightPct, bottomPct, leftPct) {
    if (!section) return;
    const canvas = $('.canvas', section);
    if (!canvas) return;

    const t = (Number(topPct)||0)    * BASE_H / 100;
    const r = (Number(rightPct)||0)  * BASE_W / 100;
    const b = (Number(bottomPct)||0) * BASE_H / 100;
    const l = (Number(leftPct)||0)   * BASE_W / 100;

    canvas.style.setProperty('--safe-top',    `${t}px`);
    canvas.style.setProperty('--safe-right',  `${r}px`);
    canvas.style.setProperty('--safe-bottom', `${b}px`);
    canvas.style.setProperty('--safe-left',   `${l}px`);

    canvas.style.setProperty('--safe-top-pct',    topPct);
    canvas.style.setProperty('--safe-right-pct',  rightPct);
    canvas.style.setProperty('--safe-bottom-pct', bottomPct);
    canvas.style.setProperty('--safe-left-pct',   leftPct);
  }

  /* ===================== Prévia responsiva (sem tocar em mm) ===================== */
  function fitScale(sheetEl) {
    const canvas = $('.canvas', sheetEl);
    if (!canvas) return;
    const cs = getComputedStyle(canvas);
    const cw = parseFloat(cs.width);
    const ch = parseFloat(cs.height);
    if (!cw || !ch) return;
    const s = Math.min(sheetEl.clientWidth / cw, sheetEl.clientHeight / ch);
    canvas.style.setProperty('--scale', String(s));
  }
  function initScaling() {
    if (PDF_MODE) {
      $$('.canvas').forEach(c => c.style.setProperty('--scale', '1'));
      return;
    }
    $$('.sheet.a4.landscape').forEach(sheet => {
      const reflow = () => fitScale(sheet);
      reflow();
      const ro = new ResizeObserver(reflow);
      ro.observe(sheet);
      sheet._ro = ro;
    });
  }

  /* ===================== Molduras (opcionalmente dinâmicas) ===================== */
  function applyFrame(section, url) {
    if (!section || !S(url)) return;
    const varName = section.classList.contains('face--front') ? '--frame-front' : '--frame-back';
    section.style.setProperty(varName, `url("${url}")`);
  }

  /* ===================== Boot de cada face (NÃO toca em safe-area) ===================== */
  function bootFace(section, ds) {
    if (!section) return;
    if (section.classList.contains('face--front')) {
      applyFrame(section, ds.frameUrlFront);
    } else {
      applyFrame(section, ds.frameUrlVerso);
    }
  }

  /* ===================== Helpers específicos (Reconhecimento/Autorização) ===================== */
  function _pairReconMEC(text) {
    if (!text) return [];
    const lines = String(text).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
    const out = [];
    for (let i = 0; i < lines.length; i++) {
      if (/^d\.?o\.?u\.?\s*:?/i.test(lines[i])) {
        const desc = lines[i - 1] || "";
        const douDate = (lines[i].match(/(\d{2}\/\d{2}\/\d{4})/) || [])[1] || "";
        const tipo = /autoriz/i.test(desc) ? 'autorizacao'
                    : /reconhec/i.test(desc) ? 'reconhecimento'
                    : /credenc/i.test(desc) ? 'credenciamento'
                    : '';
        const num = (desc.match(/(?:\bn\s*[º°o\.]*\s*[:\-]?\s*)(\d[\d./-]*)/i) || [])[1] || "";
        const data_ato = (desc.match(/(\d{2}\/\d{2}\/\d{4})/i) || [])[1] || "";
        out.push({ desc, dou: douDate, tipo, num, data_ato });
      }
    }
    return out;
  }
  function _pickLast(items, tipo) {
    for (let i = items.length - 1; i >= 0; i--) {
      if (items[i].tipo === tipo) return items[i];
      if (tipo === 'reconhecimento' && /renova/i.test(items[i].desc) && /reconhec/i.test(items[i].desc)) return items[i];
    }
    return null;
  }

  /* ===================== Helpers para artigo "da/do" e campus ===================== */
  const _rmAccents = (s) => String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  function artigoDaInstituicao(nome) {
    const s = _rmAccents(nome).trim().toLowerCase();
    if (s.startsWith("centro universitario")) return "do";
    if (s.startsWith("universidade"))         return "da";
    if (s.startsWith("instituto"))            return "do";
    if (s.startsWith("faculdade"))            return "da";
    return "da";
  }
  function aplicarArtigoReitor(artigo) {
    const span = document.getElementById("instituicao_extenso");
    if (!span || !span.parentNode) return;
    const parent = span.parentNode;
    let alvo = null;
    for (const n of parent.childNodes) {
      if (n === span) break;
      if (n.nodeType === Node.TEXT_NODE) alvo = n;
    }
    if (!alvo) return;
    let txt = alvo.nodeValue || "";
    txt = txt.replace(/O\s*Reitor\s+(?:da|do|de)\s*$/i, "O Reitor ");
    if (!/\s$/.test(txt)) txt += " ";
    alvo.nodeValue = `${txt}${artigo} `;
  }
  function campusComPrefixo(camp) {
    const c = String(camp||"").trim();
    if (!c) return "";
    return c.startsWith("-") ? ` ${c}` : ` - ${c}`;
  }

  /* ===== Órgão Expedidor (user_details.orgao_expedidor — robusto) ===== */
  const DEBUG_ORGAO = false;
  const _norm = (s) => String(s||"")
    .normalize("NFD").replace(/[\u0300-\u036f]/g,"")
    .toLowerCase().replace(/[^a-z0-9]/g,"");

  const _TARGET_KEYS = [
    "orgao_expedidor","orgão_expedidor","org_expedidor","orgexpedidor",
    "orgaoExpedidor","orgao_emissor","orgaoEmissor",
    "rg_orgao","rgOrgao","rgorgao","orgaoexpedidorrg"
  ].map(_norm);

  function _findKeyDeep(obj, maxDepth=6, path="") {
    if (!obj || maxDepth < 0) return null;
    if (Array.isArray(obj)) {
      for (let i=0;i<obj.length;i++){
        const r = _findKeyDeep(obj[i], maxDepth-1, `${path}[${i}]`);
        if (r) return r;
      }
      return null;
    }
    if (typeof obj === "object") {
      for (const k of Object.keys(obj)) {
        const v = obj[k];
        if (_TARGET_KEYS.includes(_norm(k)) && v != null && String(v).trim() !== "") {
          return { value: String(v), path: path ? `${path}.${k}` : k };
        }
        const r = _findKeyDeep(v, maxDepth-1, path ? `${path}.${k}` : k);
        if (r) return r;
      }
      return null;
    }
    return null;
  }

  function getOrgaoExpedidor(d){
    let det = d?.user_details ?? d?.usersDetails ?? d?.details ?? null;

    if (typeof det === "string") {
      try { det = JSON.parse(det); } catch {}
    }
    if (Array.isArray(det)) {
      det = det.find(x => x && typeof x === "object") ?? det[0];
    }

    let cand =
      det?.orgao_expedidor ??
      det?.orgao_emissor ??
      det?.orgao_expedidor_rg ??
      det?.rg_orgao ??
      d?.orgao_expedidor ??
      d?.orgao_emissor ??
      d?.rg_orgao ??
      "";

    cand = S(cand);

    if (!cand) {
      const hit = _findKeyDeep(d);
      if (hit && hit.value) {
        cand = S(hit.value);
        if (DEBUG_ORGAO) console.debug("[Órgão Expedidor] encontrado em:", hit.path, "=>", cand);
      } else {
        if (DEBUG_ORGAO) console.warn("[Órgão Expedidor] não encontrado no payload.", d);
      }
    } else if (DEBUG_ORGAO) {
      console.debug("[Órgão Expedidor] encontrado (chaves diretas).");
    }

    return cand;
  }


// === helper para separar GRAU do NOME do curso (robusto) ===
function splitCourse(raw) {
  let s = S(raw);
  if (!s) return { grau: "", nome: "" };

  // remove rótulos genéricos
  s = s.replace(/^curso\s+superior\s+de\s+/i, "")
       .replace(/^curso\s+de\s+/i, "");

  // trabalha também com hífen e "em"
  // exemplos aceitos: "Bacharelado - Engenharia Civil", "Bacharelado em Direito",
  // "Tecnólogo em Gestão X", "Licenciatura - Pedagogia"
  const casos = [
    { re: /^(bacharelado)\s*(?:-|em)\s*/i, grau: "BACHARELADO" },
    { re: /^(licenciatura)\s*(?:-|em)\s*/i, grau: "LICENCIATURA" },
    { re: /^(tecn[oó]logo|tecnologia)\s*(?:-|em)\s*/i, grau: "TECNÓLOGO" },
  ];

  let grau = "";
  let nome = s;
  for (const c of casos) {
    if (c.re.test(s)) {
      grau = c.grau;
      nome = s.replace(c.re, "");
      break;
    }
  }

  // limpa duplos espaços e restos de hífens/“em” acidentais
  nome = nome.replace(/^\s*-\s*/, "").replace(/\s{2,}/g, " ").trim();
  return { grau, nome };
}

// ==== Data de conclusão: pega PRIORITARIAMENTE de user_details.data_conclusao_superior ====

// normaliza chaves pra comparar sem acentuação/caixa/pontuação
const _normKey = s => String(s||"")
  .normalize("NFD").replace(/[\u0300-\u036f]/g,"")
  .toLowerCase().replace(/[^a-z0-9]/g,"");

// chaves candidatas pra data de conclusão no user_details
const _DATE_KEYS = [
  "data_conclusao_superior",
  "dataConclusaoCurso",
  "conclusao_curso",
  "dt_conclusao_curso"
].map(_normKey);

// percorre objeto/array/JSON-string procurando a primeira chave candidata
function _findDateInDetails(any){
  if (!any) return "";
  let det = any;

  // se vier como JSON string, tenta parsear
  if (typeof det === "string") {
    try { det = JSON.parse(det); } catch { return ""; }
  }
  // se vier array, pega o primeiro objeto útil
  if (Array.isArray(det)) {
    det = det.find(x => x && typeof x === "object") ?? det[0];
  }
  if (!det || typeof det !== "object") return "";

  // busca superficial
  for (const k of Object.keys(det)) {
    if (_DATE_KEYS.includes(_normKey(k))) {
      const v = S(det[k]);
      if (v) return v;
    }
  }
  // busca recursiva limitada (até 5 níveis)
  const stack = [[det, 0]];
  while (stack.length) {
    const [obj, depth] = stack.pop();
    if (!obj || depth > 5) continue;
    for (const [k, v] of Object.entries(obj)) {
      if (_DATE_KEYS.includes(_normKey(k))) {
        const vv = S(v);
        if (vv) return vv;
      }
      if (v && typeof v === "object") stack.push([v, depth+1]);
      if (typeof v === "string") {
        // tenta JSON dentro de string
        try {
          const j = JSON.parse(v);
          if (j && typeof j === "object") stack.push([j, depth+1]);
        } catch {}
      }
    }
  }
  return "";
}

// função final: devolve a melhor data de conclusão pra frente
function getDataConclusaoFront(d){
  // 1) prioriza user_details.data_conclusao_superior (em qualquer formato/nível)
  const fromDetails = _findDateInDetails(d?.user_details ?? d?.usersDetails ?? d?.details);
  if (S(fromDetails)) return fromDetails;

  // 2) fallback antigos
  return d.data_conclusao_superior || d.data_conclusao || d.data_colacao || "";
}


// === Cidade de conclusão (robusto) — ignora ano/data indevidos ===
function _sanitizeCidade(v){
  const s = S(v);
  if (!s) return '';
  if (/^\d{4}$/.test(s)) return '';                           // ex.: "2024"
  if (/^\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}$/.test(s)) return ''; // ex.: "28/02/2025"
  return s;
}
function pickCidadeConclusao(d){
  const candidates = [
    d.cidade_conclusao_superior,
    d.cidade_conclusao,
    d.cidade_formacao,
    d.campus_cidade,
    d.cidade,                // outras bases
  ];
  for (const c of candidates){
    const val = _sanitizeCidade(c);
    if (val) return val;
  }
  // último recurso: naturalidade (se não for ano/data)
  return _sanitizeCidade(d.naturalidade);
}


/* ===================== Data binding (FRENTE) ===================== */
function fillFront(d) {
  setText('instituicao', (d.instituicao || '').toUpperCase());
  setText('instituicao_extenso', (d.instituicao || '').toUpperCase());
  aplicarArtigoReitor(artigoDaInstituicao(d.instituicao || ''));
  setText('campus', campusComPrefixo(d.campus || d.campus_nome));

  // 1) Nome do curso sem prefixo/“grau”
  const { grau: grauInf, nome: cursoNome } = splitCourse(d.curso_superior || '');
  setText('curso_superior_front', (cursoNome || '').toUpperCase());

  // 2) Data de CONCLUSÃO: prioriza user_details.data_conclusao_superior
  const dataConclusao =
    d.data_conclusao_superior || d.data_conclusao_superior || d.data_conclusao || ''; // sem fallback para colação aqui
  setText('data_conclusao_front', fmtDate(dataConclusao || d.data_colacao)); // só usa colação se não houver nenhuma data de conclusão

  // 3) Grau isolado (preferindo o que vier do BD; senão, inferido)
  setText(
    'grau_conferido_front',
    (d.grau_conferido || d.tipo_curso || grauInf || '').toUpperCase()
  );

  setText('nome_diplomado_front', d.nome);
  setText('rg_front', d.rg);
  setText('orgao_expedidor_front', getOrgaoExpedidor(d).toUpperCase() || '—');

  setText('data_nascimento_front', fmtDate(d.data_nascimento));
  setText(
    'naturalidade_front',
    [S(d.naturalidade || d.cidade_conclusao_superior)]
      .filter(Boolean).join(' - ')
  );

  const cidadeOK = pickCidadeConclusao(d);
  setText('cidade_front', [cidadeOK, S(d.estado_sigla)].filter(Boolean).join(' - '));

  // (mantido) data por extenso ligada ao registro/colação — pedido é só na frente “conclusão”
  setText('data_extenso_front', fmtExtenso(d.data_registro_diploma));

  setText('assin_diplomado_nome', d.nome);
  setText('assin_reitor_nome', d.reitor || d.reitor_nome || 'Reitor(a)');

  // assinatura do diplomado (mantido)
  (() => {
    const img = document.getElementById('assin_diplomado_img');
    const url = S(d.assin_diplomado_img);
    if (!img) return;
    if (url) { img.hidden = false; img.src = url; }
    else { img.hidden = true; img.removeAttribute('src'); }
  })();

  setSrc('assin_reitor_img', d.assin_reitor_img);
  setSrc('front_watermark_src', d.front_watermark_src);
}

  // Autoridades  ==============================================================
  function fillBack(d) {
    setText('reitor_nome_verso', d.reitor || '—');
    setText('secretario_nome_verso', d.responsavel_nome || '—');

    setText('curso_verso', (d.curso_superior || '').toUpperCase());

    const recDiv = document.getElementById('reconhecimento_mec');
    if (recDiv) {
      const rec = S(d.reconhecimento_mec);
      recDiv.replaceChildren(); // limpa
      if (rec) {
        const fr = document.createDocumentFragment();
        rec.split(/\r?\n/).forEach((line, idx, arr) => {
          fr.append(document.createTextNode(line));
          if (idx < arr.length - 1) fr.append(document.createElement('br'));
        });
        recDiv.append(fr);
      }
    }

    setText('habilitacao_verso', (d.curso_superior || '').toUpperCase());
    const cidadeOK2 = pickCidadeConclusao(d); setText('cidade_verso', [cidadeOK2, S(d.estado_sigla)].filter(Boolean).join(' - '));
    setText('data_verso', fmtExtenso(d.data_registro_diploma));

    // Painel central (registro)
    setText('reg_num', d.sequencia_diploma || d.registro_numero || d.numero_registro);
    setText('reg_folha', d.folha_diploma);
    setText('reg_livro', d.livro_registro);
    setText('reg_data', fmtDate(d.data_registro_diploma));
    setText('reg_processo', d.processo_diploma);
    setText('reg_data2', fmtDate(d.data_registro_diploma));

    // Painel habilitação (direita)
    setText('hab_reg_num', d.sequencia_diploma);
    setText('hab_reg_data', fmtDate(d.data_registro_diploma));
    setText('hab_curso', (d.curso_superior || '').toUpperCase());
    setText('hab_srd_data', fmtDate(d.data_registro_diploma));
    setSrc('assin_sec_mini', d.assin_secretaria_mini_img || d.assin_secretario_img);

    // ===== QR (URL final enviada pelo backend; com cache-buster) =====
    const bust    = Date.now();
    const qrLocal = S(d.url_validacao_qr_img_local);
    const qrProxy = S(d.url_validacao_qr_proxy);
    let qrSrc = '';

    if (qrLocal) {
      qrSrc = qrLocal + (qrLocal.includes('?') ? '&' : '?') + 'v=' + bust;
    } else if (qrProxy) {
      qrSrc = qrProxy + (qrProxy.includes('?') ? '&' : '?') + 'v=' + bust;
    } // sem /qr_db — rota antiga removida

    setSrc('qr_img', qrSrc);
    setSrc('qr_img_p3', qrSrc);

    const iesNum  = S(d.ies_codigo_mec);
    const iesNome = S(d.instituicao);
    setText('ies_nome_codigo', (iesNum && iesNome) ? `(${iesNum}) ${iesNome}` : (iesNome || (iesNum ? `(${iesNum})` : '—')));

    const codEmec = S(d.codigo_curso_emec) || '—';
    const cursoNome = (d.curso_superior || '').toUpperCase();
    setText('grau_codigo', `(${codEmec}) ${cursoNome}`);

    setText('carga_horaria', d.carga_horaria || d.carga_horaria_minima || '—');
    const artigoTxt = d.artigo_ref || 'Art. 35 Decreto 5.773/06 (Redação dada pelo Art. 2 Decreto 6.303/07)';
    setText('artigo_ref', artigoTxt);
    setText('artigo_ref_dup', artigoTxt);

    // Rodapé validação (somente código de autenticidade)
    const p = document.querySelector('.vdpl-validate-footer .vdpl-text p');
    if (p) {
      p.innerHTML = `Código de Autenticidade: <span id="codigo_autenticidade">—</span>`;
    }
    setText('codigo_autenticidade', d.codigo_consulta || '—');

    setText('selo_numero', S(d.codigo_curso_emec) ? '000' + S(d.codigo_curso_emec) : '—');
    const seloNumP3 = document.getElementById('selo_numero_p3');
    if (seloNumP3) seloNumP3.textContent = S(d.codigo_curso_emec) ? '000' + S(d.codigo_curso_emec) : '—';

    setText('numero_vermelho', d.sequencia_diploma || d.numero_vermelho || '—');
    setText('numero_vermelho_p3', d.sequencia_diploma || d.numero_vermelho_p3 || '—');

    setSrc('back_watermark_src', d.back_watermark_src);

    aplicarCarimboCentro(d.reconhecimento_mec || "");
  }

  /* ===================== Carga de dados (API) ===================== */
  async function loadData(userId) {
    if (!userId) {
      console.error('user_id ausente.');
      return;
    }
    const api = `/aluno/diplomas/api/data?user_id=${encodeURIComponent(userId)}`;

    let payload;
    try {
      const res = await fetchWithTimeout(api, { credentials: 'include' }, 15000);
      if (!res.ok) {
        const txt = await res.text().catch(() => res.statusText);
        throw new Error(txt || `Erro HTTP ${res.status}`);
      }
      payload = await res.json();
    } catch (err) {
      console.error('Falha ao carregar dados:', err);
      alert('Erro ao carregar dados do diploma.');
      return;
    }

    if (!payload || payload.success === false) {
      console.error(payload?.message || 'Resposta inválida.');
      alert('Não foi possível carregar os dados do diploma.');
      return;
    }

    const d = payload.data || {};
    LAST_DATA = d; // guarda para beforeprint
    fillFront(d);
    fillBack(d);
  }

  /* ===================== Boot ===================== */
  document.addEventListener('DOMContentLoaded', async () => {
    const doc = document.getElementById('doc');
    const ds = {
      userId:        S(doc?.dataset?.userId),
      frameUrlFront: S(doc?.dataset?.frameUrlFront),
      frameUrlVerso: S(doc?.dataset?.frameUrlVerso),
    };

    bootFace($('.face--front'), ds);
    bootFace($('.face--back'),  ds);
    initScaling();

    const btnPrint = document.getElementById('btnImprimir');
    if (btnPrint) btnPrint.addEventListener('click', () => window.print());

    const btnBack = document.getElementById('btnVoltar');
    if (btnBack) btnBack.addEventListener('click', () => {
      if (history.length > 1) history.back();
      else location.href = '/';
    });

    // Antes de imprimir, garanta que molduras e QR estejam pré-carregados
    window.addEventListener('beforeprint', async () => {
      const promises = [preloadImage(ds.frameUrlFront), preloadImage(ds.frameUrlVerso)];
      const d = LAST_DATA || {};
      const bust = Date.now();
      const qrLocal = S(d.url_validacao_qr_img_local);
      const qrProxy = S(d.url_validacao_qr_proxy);
      const qr = qrLocal
        ? qrLocal + (qrLocal.includes('?') ? '&' : '?') + 'v=' + bust
        : (qrProxy ? qrProxy + (qrProxy.includes('?') ? '&' : '?') + 'v=' + bust : '');
      if (qr) promises.push(preloadImage(qr));
      await Promise.all(promises);
    });

    await loadData(ds.userId);
  });
})();


// Trecho de código para Manipulação de carimbo ================================
// === Helpers do carimbo (mantidos/atualizados) ===
function _pickAcronimoRecon(texto) {
  if (!texto) return null;
  const t = texto.toLowerCase();
  if (/(re)?credenciamento/.test(t)) return "CREDEN";
  if (/(renova(ç|c)ão\s+de\s+reconhecimento|reconhecimento)/.test(t)) return "REC";
  if (/(cria(ç|c)[aã]o|criado)/.test(t)) return "CR";
  return null;
}
function _labelPortaria(acr) { return acr ? `PORT. ${acr}:` : "PORT.:"; }
function _ultimoBlocoRecon(texto) {
  if (!texto) return { linha1: "", linha2: "" };
  const linhas = texto.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  for (let i = linhas.length - 1; i >= 0; i--) {
    const dou = /d\.?o\.?u\.?/i.test(linhas[i]);
    if (dou && i > 0) return { linha1: linhas[i - 1], linha2: linhas[i] };
  }
  return { linha1: linhas[linhas.length - 2] || "", linha2: linhas[linhas.length - 1] || "" };
}
function _compactaLinha(s) {
  return (s || "")
    .replace(/\s+/g, " ")
    .replace(/\s*°/g, "°")
    .replace(/\s*:\s*/g, ": ")
    .trim();
}
function _extrairNumeroAto(linha) {
  if (!linha) return "";
  const m = linha.match(/(?:\bn\s*[º°o\.]*\s*[:\-]?\s*)(\d[\d./-]*)/i);
  return m ? m[1] : "";
}
function _extrairDataDOU(linha) {
  if (!linha) return "";
  const m = linha.match(/(\d{2}\/\d{2}\/\d{4})/);
  return m ? m[1] : "";
}

function aplicarCarimboCentro(reconhecimento) {
  const ids = ['carimbo_centro', 'carimbo_centro_p3'];

  const acrBase = _pickAcronimoRecon(reconhecimento) || "";
  const label = _labelPortaria(acrBase);

  const { linha1, linha2 } = _ultimoBlocoRecon(reconhecimento);
  const l1 = _compactaLinha(linha1);
  const l2 = _compactaLinha(linha2);

  let numero = _extrairNumeroAto(l1);
  if (!numero) numero = _extrairNumeroAto(reconhecimento);
  const dataDou = _extrairDataDOU(l2);

  const parts = [];
  parts.push(`<div class="acr">${label}</div>`);
  if (numero)  parts.push(`<div class="num">nº ${numero}</div>`);
  if (dataDou) parts.push(`<div class="dou">D.O.U: ${dataDou}</div>`);
  const html = parts.join("") || `<div class="acr">${label}</div>`;

  ids.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = html;
    el.classList.toggle('seal-dense', parts.length >= 3);
  });
}


// diplomas.js — "Gerar agora" com barra de progresso que alarga conforme o texto
document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("btnUpload");
  if (!btn) return;

  // rótulo inicial
  btn.innerHTML = `<span class="btn-label">Gerar agora</span>`;

  const setP = (el, pct) => {
    const p = Math.max(0, Math.min(100, pct|0));
    el.style.setProperty("--p", String(p/100));
    const span = el.querySelector(".progress-text");
    if (span) span.textContent = `Gerando… ${p}%`;
    // como o texto está em fluxo normal, a largura cresce sozinha
  };

  const startProgress = (el) => {
    el.classList.add("progressing");
    el.dataset._orig = el.innerHTML;
    el.innerHTML = `<span class="progress-text">Gerando… 0%</span>`;
    setP(el, 0);
    el.disabled = true;

    // avanço “visual” até 90% enquanto espera
    let p = 0;
    const tick = () => {
      if (!el.classList.contains("progressing")) return;
      p = Math.min(p + 1, 90);
      setP(el, p);
      el._tick = setTimeout(tick, 60);
    };
    tick();
  };

  const bump = (el, to) => {
    // empurra para um marco (40, 70, 90…)
    let cur = Math.round((parseFloat(getComputedStyle(el).getPropertyValue("--p")) || 0) * 100);
    const target = Math.max(cur, Math.min(90, to|0));
    const step = () => {
      if (!el.classList.contains("progressing")) return;
      cur = Math.min(cur + 2, target);
      setP(el, cur);
      if (cur < target) el._bump = setTimeout(step, 30);
    };
    step();
  };

  const finishProgress = (el, ok=true) => {
    setP(el, 100);
    setTimeout(() => {
      el.classList.remove("progressing");
      el.disabled = false;
      el.innerHTML = `<span class="btn-label">${ok ? "Gerar novamente" : "Gerar agora"}</span>`;
      if (el._tick) clearTimeout(el._tick);
      if (el._bump) clearTimeout(el._bump);
    }, 200);
  };

  btn.addEventListener("click", async () => {
    const userId = document.querySelector("#doc")?.dataset?.userId || "";
    if (!userId) { alert("user_id não encontrado no documento."); return; }

    startProgress(btn);

    try {
      // 1) Sincroniza/garante a URL do QR (marco 40%)
      try {
        const baseAtual =
          (document.getElementById("site_estacio") && document.getElementById("site_estacio").value) ||
          (LAST_DATA && (LAST_DATA.site_estacio || LAST_DATA.site_estacio_default)) ||
          "";

        await fetch("/aluno/diplomas/api/qr/set_user_url", {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ user_id: userId, site_estacio: baseAtual }),
          credentials: "same-origin",
        });
        await fetch(`/aluno/diplomas/api/qr/url_info?user_id=${encodeURIComponent(userId)}`, {
          credentials: "same-origin",
        });
        bump(btn, 40);
      } catch { bump(btn, 30); }

      // 2) Gera o PDF (empurra suavemente até ~90%)
      const API_BASE = "/aluno/diplomas";
      const url = `${API_BASE}/api/pdf_static`;
      const body = new URLSearchParams({ user_id: userId });

      const softRise = setInterval(() => bump(btn, 90), 300);
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body,
        credentials: "same-origin",
      });
      clearInterval(softRise);

      if (!res.ok) {
        const txt = await res.text().catch(() => res.statusText);
        throw new Error(txt || `HTTP ${res.status}`);
      }

      bump(btn, 95);
      const data = await res.json();
      if (!data.success) throw new Error(data.message || "Falha inesperada ao gerar PDF.");

      finishProgress(btn, true);
      const pdfUrl = data.pdf || data.pdf_alt;
      alert("PDF gerado com sucesso.");
      if (pdfUrl) window.open(pdfUrl, "_blank");
    } catch (err) {
      console.error(err);
      alert("Erro ao gerar PDF: " + (err?.message || String(err)));
      finishProgress(btn, false);
    }
  });
});
