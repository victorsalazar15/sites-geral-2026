/* =========================================================================
   Coletor Multipaís — app.js (i18n-first, phone fix, theme, prefill)
   - intl-tel-input (utils lazy + robust fallback)
   - Pré-seleção por país (server) e sincronização com i18n (locale por país)
   - País do formulário x país do telefone independentes (com sync opcional)
   - Fluxo: step0→1→2→3→4→5, uploads, confirmação, endereço e máscaras
   - Campos de DOCUMENTOS agora são 100% dinâmicos por país e tipo (JS)
   - Sem textos fixos: tudo via I18N (TT helper)
   - Exposição: window.Web.{prefill, setTheme, setLocaleByCountry, setLocale}
   - Observação: o front NÃO exibe IP do usuário.
   ========================================================================= */

(() => {
  "use strict";

  // ------------------------------ I18N helper ------------------------------
  function resolveFromDict(dict, key) {
    if (!dict) return null;
    const path = String(key).split(".");
    let cur = dict;
    for (const p of path) {
      if (cur && typeof cur === "object" && p in cur) cur = cur[p];
      else return null;
    }
    return typeof cur === "string" ? cur : null;
  }
  const TT = (k) => {
    try {
      if (window.I18N) {
        if (typeof window.I18N.t === "function") return window.I18N.t(k);
        const loc =
          (typeof window.I18N.currentLocale === "function" && window.I18N.currentLocale()) ||
          "en-US";
        const dict = window.I18N.dict ? window.I18N.dict[loc] : null;
        return resolveFromDict(dict, k) || k;
      }
      return k;
    } catch {
      return k;
    }
  };

window.TT = TT;

  // ----------------------------- Endpoints ---------------------------------
  const API = {
    detectIP: "/detect_ip",
    saveDraft: "/save_draft",
    step: (n) => `/step/${n}`,
    upload: "/upload",
    submit: "/submit",
    submitAddress: "/submit_address",
  };

  // ------------------------------ Helpers ----------------------------------
  const $  = (q, el = document) => el.querySelector(q);
  const $$ = (q, el = document) => Array.from(el.querySelectorAll(q));
  const clamp = (n, a, b) => Math.max(a, Math.min(b, n));

  function debounce(fn, ms = 200) {
    let t;
    return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
  }

  const toast = (msg, level = "") => {
    const t = $("#toast");
    if (!t) return;
    t.textContent = msg || "";
    t.className = "note " + (level || "");
  };

  const storage = {
    get id()       { return localStorage.getItem("lead_id") || ""; },
    set id(v)      { localStorage.setItem("lead_id", v || ""); },

    get pais()     { return localStorage.getItem("lead_pais") || ""; },
    set pais(v)    { localStorage.setItem("lead_pais", (v || "").toUpperCase()); },

    get syncDDI()  { return localStorage.getItem("lead_sync_ddi") === "1"; },
    set syncDDI(b) { localStorage.setItem("lead_sync_ddi", b ? "1" : "0"); },

    get telISO2()  { return localStorage.getItem("lead_tel_iso2") || ""; },
    set telISO2(v) { localStorage.setItem("lead_tel_iso2", (v || "").toLowerCase()); },

    get telDDI()   { return localStorage.getItem("lead_tel_ddi") || ""; },
    set telDDI(v)  { localStorage.setItem("lead_tel_ddi", v || ""); },

    // tema
    get theme()    { return localStorage.getItem("theme") || "theme-light"; },
    set theme(v)   { localStorage.setItem("theme", v); },
  };

  // UTM/GCLID
  const params = new URLSearchParams(location.search);
  function getCookie(name) {
    return (document.cookie.split(";").map(s => s.trim()).find(s => s.startsWith(name + "=")) || "")
      .split("=")[1] || "";
  }
  const UTM = {
    utm_source: params.get("utm_source") || "",
    utm_medium: params.get("utm_medium") || "",
    utm_campaign: params.get("utm_campaign") || "",
    utm_term: params.get("utm_term") || "",
    utm_content: params.get("utm_content") || "",
    gclid: params.get("gclid") || getCookie("gclid") || "",
  };

  // --------------------------- Redirecionamento -----------------------------
  function goToPainel(email) {
    const em = (email || '').trim().toLowerCase();
    if (!em) return; // não redireciona sem e-mail válido
    try { localStorage.setItem('last_login_email', em); } catch (e) {}
    window.location.assign(`/painel/ui?email=${encodeURIComponent(em)}`);
  }

  // ------------------------------ Tema -------------------------------------
  function applyTheme(cls) {
    const root = document.documentElement;
    root.classList.remove("theme-light","theme-dark","theme-auto");
    root.classList.add(cls);
    storage.theme = cls;
    const btn = $("#themeToggle");
    if (btn) btn.setAttribute("aria-pressed", cls === "theme-dark" ? "true" : "false");
  }
  function initTheme() {
    applyTheme(storage.theme || "theme-light");
    const btn = $("#themeToggle");
    if (btn) {
      btn.addEventListener("click", () => {
        const isDark = document.documentElement.classList.contains("theme-dark");
        applyTheme(isDark ? "theme-light" : "theme-dark");
      });
    }
  }

  // ----------------------- Barra de progresso / steps ----------------------
  const stepsOrder = ["step0", "step1", "step2", "step3", "step4", "step5"];
  function setProgress(pct) {
    const bar = $("#progressBar");
    if (!bar) return;
    const v = clamp(pct | 0, 0, 100);
    bar.style.width = v + "%";
    bar.setAttribute("aria-valuenow", String(v));
  }
  function showStep(id) {
    stepsOrder.forEach(sid => {
      const sec = $("#" + sid);
      if (!sec) return;
      sec.hidden = sid !== id;
      sec.classList.toggle("is-current", sid === id);
    });
    const idx = Math.max(0, stepsOrder.indexOf(id));
    const pct = Math.round((idx / (stepsOrder.length - 1)) * 100);
    setProgress(pct);
  }

  // ---------------------- Documentos por país (ESQUEMAS) -------------------
  const DOC_SCHEMAS = {
    BR: {
      order: ["cpf", "rg"],
      types: {
        cpf: {
          label: "docs.BR.cpf.label",
          placeholder: "docs.BR.cpf.placeholder",
          hint: "docs.BR.cpf.hint",
          primary: true,
          name: "documento_cpf",
          mask: (v) => {
            const d = v.replace(/\D/g, "").slice(0, 11);
            return d
              .replace(/^(\d{3})(\d)/, "$1.$2")
              .replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3")
              .replace(/^(\d{3})\.(\d{3})\.(\d{3})(\d{1,2})$/, "$1.$2.$3-$4");
          },
          validate: (v) => /^\d{3}\.\d{3}\.\d{3}-\d{2}$/.test(v) || /^\d{11}$/.test(v)
        },
        rg: {
          label: "docs.BR.rg.label",
          placeholder: "docs.BR.rg.placeholder",
          hint: "docs.BR.rg.hint",
          primary: false,
          name: "documento_rg",
          mask: (v) => {
            const d = v.replace(/\D/g, "").slice(0, 10);
            return d
              .replace(/^(\d{2})(\d)/, "$1.$2")
              .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
              .replace(/^(\d{2})\.(\d{3})\.(\d{3})([\dkKXx])?$/, (m,a,b,c,dv) => `${a}.${b}.${c}${dv?'-'+dv.toString().toUpperCase():''}`);
          },
          validate: (v) => /^[\d\.]{8,12}(\-[\dXK])?$/i.test(v)
        }
      }
    },

    PT: {
      order: ["nif", "cc"],
      types: {
        nif: {
          label: "docs.PT.nif.label",
          placeholder: "docs.PT.nif.placeholder",
          hint: "docs.PT.nif.hint",
          primary: true,
          name: "documento_nif",
          mask: (v) => v.replace(/\D/g, "").slice(0,9),
          validate: (v) => /^\d{9}$/.test(v)
        },
        cc: {
          label: "docs.PT.cc.label",
          placeholder: "docs.PT.cc.placeholder",
          hint: "docs.PT.cc.hint",
          primary: false,
          name: "documento_cc",
          mask: (v) => v.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0,12),
          validate: (v) => /^[A-Z0-9]{8,12}$/.test(v.toUpperCase())
        }
      }
    },

    ES: {
      order: ["dni", "nie"],
      types: {
        dni: {
          label: "docs.ES.dni.label",
          placeholder: "docs.ES.dni.placeholder",
          hint: "docs.ES.dni.hint",
          primary: true,
          name: "documento_dni",
          mask: (v) => v.toUpperCase().replace(/[^0-9A-Z]/g, "").slice(0,9),
          validate: (v) => /^(\d{8}[A-Z])$/.test(v.toUpperCase())
        },
        nie: {
          label: "docs.ES.nie.label",
          placeholder: "docs.ES.nie.placeholder",
          hint: "docs.ES.nie.hint",
          primary: false,
          name: "documento_nie",
          mask: (v) => v.toUpperCase().replace(/[^0-9A-Z]/g, "").slice(0,9),
          validate: (v) => /^([XYZ]\d{7}[A-Z])$/.test(v.toUpperCase())
        }
      }
    },

    PE: {
      order: ["dni"],
      types: {
        dni: {
          label: "docs.PE.dni.label",
          placeholder: "docs.PE.dni.placeholder",
          hint: "docs.PE.dni.hint",
          primary: true,
          name: "documento_dni",
          mask: (v) => v.replace(/\D/g, "").slice(0,8),
          validate: (v) => /^\d{8}$/.test(v)
        }
      }
    },

    EC: {
      order: ["cedula"],
      types: {
        cedula: {
          label: "docs.EC.cedula.label",
          placeholder: "docs.EC.cedula.placeholder",
          hint: "docs.EC.cedula.hint",
          primary: true,
          name: "documento_cedula",
          mask: (v) => v.replace(/\D/g, "").slice(0,10),
          validate: (v) => /^\d{10}$/.test(v)
        }
      }
    },

    CO: {
      order: ["cedula"],
      types: {
        cedula: {
          label: "docs.CO.cedula.label",
          placeholder: "docs.CO.cedula.placeholder",
          hint: "docs.CO.cedula.hint",
          primary: true,
          name: "documento_cedula",
          // aceita de 6 a 16 dígitos; não descarta o começo enquanto digita
          mask: (v) => v.replace(/\D/g, "").slice(0,16),
          validate: (v) => /^\d{6,16}$/.test((v || "").replace(/\D/g,""))
        }
      }
    },

    US: {
      order: ["ssn", "dl"],
      types: {
        ssn: {
          label: "docs.US.ssn.label",
          placeholder: "docs.US.ssn.placeholder",
          hint: "docs.US.ssn.hint",
          primary: true,
          name: "documento_ssn",
          mask: (v) => {
            const d = v.replace(/\D/g, "").slice(0,9);
            return d
              .replace(/^(\d{3})(\d)/, "$1-$2")
              .replace(/^(\d{3})\-(\d{2})(\d+)/, "$1-$2-$3");
          },
          validate: (v) => /^(\d{3}\-\d{2}\-\d{4}|\d{9})$/.test(v)
        },
        dl: {
          label: "docs.US.dl.label",
          placeholder: "docs.US.dl.placeholder",
          hint: "docs.US.dl.hint",
          primary: false,
          name: "documento_dl",
          mask: (v) => v.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0,16),
          validate: (v) => /^[A-Z0-9]{5,16}$/.test(v.toUpperCase())
        }
      }
    },

    IT: {
      order: ["cf"],
      types: {
        cf: {
          label: "docs.IT.cf.label",
          placeholder: "docs.IT.cf.placeholder",
          hint: "docs.IT.cf.hint",
          primary: true,
          name: "documento_cf",
          mask: (v) => v.toUpperCase().replace(/[^A-Z0-9]/g,"").slice(0,16),
          validate: (v) => /^[A-Z0-9]{16}$/.test(v.toUpperCase())
        }
      }
    },

    DO: {
      order: ["cedula"],
      types: {
        cedula: {
          label: "docs.DO.cedula.label",
          placeholder: "docs.DO.cedula.placeholder",
          hint: "docs.DO.cedula.hint",
          primary: true,
          name: "documento_cedula",
          mask: (v) => {
            const d = v.replace(/\D/g, "").slice(0,11);
            return d
              .replace(/^(\d{3})(\d)/, "$1-$2")
              .replace(/^(\d{3})\-(\d{7})(\d{1,2})$/, "$1-$2-$3");
          },
          validate: (v) => /^(\d{3}\-\d{7}\-\d|\d{11})$/.test(v)
        }
      }
    }
  };

  function getCountryDocSchema(code) {
    const cc = (code || "").toUpperCase();
    return DOC_SCHEMAS[cc] || {
      order: ["generic"],
      types: {
        generic: {
          label: "docs.defaultLabel",
          placeholder: "docs.defaultPlaceholder",
          hint: "docs.defaultHint",
          primary: true,
          name: "documento_generic",
          mask: (v) => v.toUpperCase().replace(/[^\dA-Z]/g,"").slice(0,32),
          validate: (v) => (v || "").trim().length >= 4
        }
      }
    };
  }

  function i18nText(key, fallback) {
    try {
      if (window.I18N) {
        if (typeof I18N.t === "function") return I18N.t(key) || fallback || key;
        if (typeof I18N.currentLocale === "function" && I18N.dict) {
          const loc = I18N.currentLocale() || "en";
          const dict = I18N.dict[loc] || {};
          const parts = String(key).split(".");
          let cur = dict; for (const p of parts) { if (cur && p in cur) cur = cur[p]; else return fallback || key; }
          return (typeof cur === "string") ? cur : (fallback || key);
        }
      }
    } catch {}
    return fallback || key;
  }

  function buildDocInput({id, def, isPrimary}) {
    const wrapper = document.createElement("div");
    wrapper.className = "field";
    wrapper.dataset.docId = id;

    const label = document.createElement("label");
    const span = document.createElement("span");
    span.textContent = i18nText(def.label, id.toUpperCase());
    label.appendChild(span);

    const input = document.createElement("input");
    input.type = "text";
    input.autocomplete = "off";
    input.required = true;
    input.dataset.docInput = "1";
    input.dataset.docId = id;

    input.name = isPrimary ? "documento_valor" : def.name;
    input.id   = isPrimary ? "documento_valor" : def.name;

    const placeholder = i18nText(def.placeholder, "");
    if (placeholder) input.setAttribute("placeholder", placeholder);

    const hint = document.createElement("p");
    hint.className = "hint";
    hint.id = isPrimary ? "doc_hint" : `doc_hint_${id}`;
    hint.textContent = i18nText(def.hint, "");

    input.addEventListener("input", () => {
      const cur = input.value || "";
      try { input.value = def.mask ? def.mask(cur) : cur; } catch { input.value = cur; }
    });
    input.addEventListener("blur", () => {
      const ok = def.validate ? !!def.validate(input.value || "") : true;
      input.classList.toggle("is-invalid", !ok);
    });

    label.htmlFor = input.id;

    wrapper.appendChild(label);
    wrapper.appendChild(input);
    wrapper.appendChild(hint);
    return wrapper;
  }

  function renderDocFieldsForCountry(countryCode) {
    const container = document.getElementById("doc_fields");
    const select = document.getElementById("doc_tipo");
    if (!container || !select) return;

    const schema = getCountryDocSchema(countryCode);
    select.innerHTML = "";
    schema.order.forEach(id => {
      const opt = document.createElement("option");
      opt.value = id;
      opt.textContent = i18nText(schema.types[id].label, id.toUpperCase());
      select.appendChild(opt);
    });

    function redraw() {
      const chosen = select.value || schema.order[0];
      container.innerHTML = "";

      const mainDef = schema.types[chosen];
      container.appendChild(buildDocInput({id: chosen, def: mainDef, isPrimary: true}));

      schema.order
        .filter(id => id !== chosen)
        .forEach(id => {
          const def = schema.types[id];
          if (!def) return;
          container.appendChild(buildDocInput({id, def, isPrimary: false}));
        });
    }

    select.removeEventListener("_doc_redraw", select._doc_redraw);
    select._doc_redraw = redraw;
    select.addEventListener("change", redraw);
    redraw();
  }

  function onCountryChangedForDocs() {
    const sel = document.getElementById("pais");
    const code = (sel && sel.value) ? sel.value.toUpperCase() : "BR";
    renderDocFieldsForCountry(code);
  }

  function _collectStep1DocsInto(collectObj) {
    const inputs = document.querySelectorAll("#doc_fields [data-doc-input]");
    let primarySet = false;
    inputs.forEach(inp => {
      const name = inp.name;
      const val  = (inp.value || "").trim();
      if (!val) return;
      if (name === "documento_valor" && !primarySet) {
        collectObj.documento_valor = val;
        primarySet = true;
      } else {
        collectObj[name] = val;
      }
    });

    const tipoSel = document.getElementById("doc_tipo");
    if (tipoSel && tipoSel.value) {
      collectObj.documento_tipo = tipoSel.value.toUpperCase();
    }
  }

  function getCurrentMainDocDef() {
    const cc = ($("#pais").value || storage.pais || "BR").toUpperCase();
    const schema = getCountryDocSchema(cc);
    const chosen = ($("#doc_tipo").value || schema.order[0]);
    return (schema.types && schema.types[chosen]) ? schema.types[chosen] : null;
  }

  // CEP/CP por país (máscara leve)
  const onlyDigits = (s) => (s || "").replace(/[^\d]/g, "");
  function maskPostalByCountry(pais, v) {
    const code = (pais || "").toUpperCase();
    const d = onlyDigits(v);
    if (code === "BR") return d.replace(/^(\d{0,5})(\d{0,3}).*$/, (_, a, b) => (a || "") + (b ? "-" + b : ""));
    if (code === "PT") return d.replace(/^(\d{0,4})(\d{0,3}).*$/, (_, a, b) => (a || "") + (b ? "-" + b : ""));
    if (code === "ES") return d.slice(0, 5);
    return v.slice(0, 12);
  }

  // --------------------------- intl-tel-input ------------------------------
  let iti = null;
  let itiUtilsReady = false;

  function waitForIntlUtils(maxMs = 800) {
    return new Promise(resolve => {
      if (window.intlTelInputUtils) { itiUtilsReady = true; return resolve(true); }
      const t0 = performance.now();
      (function tick(){
        if (window.intlTelInputUtils) { itiUtilsReady = true; return resolve(true); }
        if (performance.now() - t0 > maxMs) return resolve(false);
        requestAnimationFrame(tick);
      })();
    });
  }

  async function initIntlTelInput() {
    const input = $("#tel");
    if (!input || !window.intlTelInput) return;

    const initialCC = ($("#pais").value || storage.pais || "BR").toLowerCase();

    iti = window.intlTelInput(input, {
      separateDialCode: true,
      nationalMode: true,
      formatOnDisplay: true,
      allowDropdown: true,
      autoPlaceholder: "polite",
      initialCountry: initialCC,
      utilsScript: "/static/intl-tel-input/build/js/utils.js", // lazy
    });

    waitForIntlUtils().then(() => {
      try {
        input.value = iti.getNumber(intlTelInputUtils.numberFormat.NATIONAL) || input.value;
      } catch {}
    });

    input.addEventListener("countrychange", () => {
      const c = iti.getSelectedCountryData();
      storage.telISO2 = (c?.iso2 || "").toLowerCase();
      storage.telDDI  = (c?.dialCode || "");
      storage.syncDDI = false;
      $("#tel_iso2").value = storage.telISO2 || "";
      $("#tel_ddi").value  = storage.telDDI  || "";
    });

    const san = debounce(sanitizeDial, 0);
    input.addEventListener("input", san);
    input.addEventListener("paste", () => setTimeout(sanitizeDial, 0));
  }

  function sanitizeDial() {
    if (!iti) return;
    const input = $("#tel");
    const c = iti.getSelectedCountryData();
    if (!c?.dialCode) return;

    let v = (input.value || "").replace(/[^\d+]/g, "");
    const plusDial = "+" + c.dialCode;

    if (v.startsWith(plusDial)) {
      v = v.slice(plusDial.length);
      v = v.replace(/^0+/, "");
    }
    input.value = v;
  }

  function getE164() {
    const input = $("#tel");
    if (!iti) return "";

    if (itiUtilsReady && window.intlTelInputUtils) {
      try {
        const n = iti.getNumber(intlTelInputUtils.numberFormat.E164) || "";
        return n;
      } catch {}
    }

    const raw = (input.value || "").replace(/[^\d]/g, "");
    const c = iti.getSelectedCountryData();
    const dial = (c?.dialCode || "").replace(/[^\d]/g, "");
    if (!raw) return "";
    return dial ? `+${dial}${raw}` : `+${raw}`;
  }

  async function prefillPhone(e164OrNational, iso2Guess) {
    if (!iti) return;
    try {
      if (iso2Guess) iti.setCountry(iso2Guess.toLowerCase());
      iti.setNumber(e164OrNational || "");
      await waitForIntlUtils();
    } catch {
      const digits = (e164OrNational || "").replace(/[^\d]/g, "");
      $("#tel").value = digits;
    }
  }

  // ----------------------------- Pré-seleção país --------------------------
  async function detectCountryCodeFromServer() {
    try {
      const r = await fetch(API.detectIP, { method: "POST" });
      const data = await r.json();
      const cc = (data && data.countryCode ? String(data.countryCode).toUpperCase() : "");
      return cc || null;
    } catch {
      return null;
    }
  }

  async function applyCountry(ccMaybe) {
    const formSelect = $("#pais");
    let cc = (ccMaybe || "").toUpperCase();

    if (!cc) {
      if (!formSelect.value) formSelect.value = "BR";
      cc = formSelect.value.toUpperCase();
    } else {
      formSelect.value = cc;
    }

    storage.pais = cc;

    if (iti) {
      iti.setCountry(cc.toLowerCase());
      const c = iti.getSelectedCountryData();
      storage.telISO2 = c?.iso2 || cc.toLowerCase();
      storage.telDDI  = c?.dialCode || "";
      $("#tel_iso2").value = storage.telISO2 || "";
      $("#tel_ddi").value  = storage.telDDI  || "";
    }

    // Atualiza i18n
    if (window.I18N) {
      if (typeof window.I18N.setLocaleByCountry === "function") {
        window.I18N.setLocaleByCountry(cc);
      } else if (typeof window.I18N.autoInit === "function") {
        window.I18N.autoInit();
      }
      if (typeof window.I18N.apply === "function" && !window.I18N.__autoAppliedOnce) {
        window.I18N.apply();
        window.I18N.__autoAppliedOnce = true;
      }
    }

    // Reconstroi os campos de documentos conforme país
    onCountryChangedForDocs();
    return cc;
  }

  // ----------------------------- Step 0 draft ------------------------------
  async function saveDraftStep0() {
    const pais = ($("#pais").value || "").toUpperCase();
    const email = $("#email").value.trim();

    if (!pais || !email) { toast(TT("msg.step0.fillCountryEmail"), "warn"); return null; }

    const telHasInput = ($("#tel").value || "").trim().length > 0;
    if (!telHasInput) { toast(TT("msg.step0.fillPhone"), "warn"); return null; }

    const e164 = getE164();
    if (!e164 || !/^\+\d{6,15}$/.test(e164)) {
      toast(TT("msg.phone.invalid"), "warn");
      return null;
    }

    const c = iti ? iti.getSelectedCountryData() : null;
    const tel_iso2 = (c?.iso2 || storage.telISO2 || "").toLowerCase();
    const tel_ddi  = (c?.dialCode || storage.telDDI || "");
    const origem_form = `coletor-multipais|tel_iso2=${tel_iso2}|tel_ddi=+${tel_ddi}`;

    const payload = {
      id: storage.id || undefined,
      pais,
      country_name: $("#country_name").value.trim() || undefined,
      email,
      telefone: e164,
      telefone_e164: e164,
      ...UTM,
      origem_form,
      passo_atual: 1
    };

    const r = await fetch(API.saveDraft, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!data.ok) { toast(TT("msg.draft.saveFail"), "err"); return null; }
    if (data.id) storage.id = data.id;
    storage.pais = pais;
    toast(TT("msg.draft.saved"), "ok");
    return data.id;
  }

  // ---------------------------- Steps 1–3 ----------------------------------
  async function saveStep(n) {
    const id = storage.id;
    if (!id) { toast(TT("msg.step.idMissing"), "err"); return false; }

    const collect = {};
    switch (n) {
      case 1: {
        collect.nome_completo = $("#nome_completo").value.trim();
        collect.data_nascimento = $("#data_nascimento").value || null;
        collect.cidade_nascimento = $("#cidade_nascimento").value.trim();

        // 🚨 obrigatórios: nome, data, cidade
        if (!collect.nome_completo || !collect.data_nascimento || !collect.cidade_nascimento) {
          toast(TT("msg.address.fillRequired"), "warn");
          return false;
        }

        // NOVO: coleta documentos (principal + extras) e tipo selecionado
        _collectStep1DocsInto(collect);

        // validação do documento principal usando o schema atual
        const mainDef = getCurrentMainDocDef();
        const mainVal = (collect.documento_valor || "").trim();
        const ok = mainDef && mainDef.validate ? !!mainDef.validate(mainVal) : !!mainVal;
        if (!ok) { toast(TT("msg.doc.invalidForCountry"), "warn"); return false; }

        break;
      }
      case 2:
        collect.orgao_emissor = $("#orgao_emissor").value.trim();
        collect.nome_pai = $("#nome_pai").value.trim();
        collect.nome_mae = $("#nome_mae").value.trim();
        collect.nome_curso = $("#nome_curso").value.trim();

        // 🚨 obrigatórios etapa 2
        if (!collect.orgao_emissor || !collect.nome_pai || !collect.nome_mae || !collect.nome_curso) {
          toast(TT("msg.address.fillRequired"), "warn");
          return false;
        }
        break;
      case 3:
        collect.data_fim_curso_superior = $("#data_fim_curso_superior").value || null;
        collect.cidade_fim_curso = $("#cidade_fim_curso").value.trim();
        collect.instituto_secundaria = $("#instituto_secundaria").value.trim();
        collect.data_fim_secundaria = $("#data_fim_secundaria").value || null;

        // 🚨 obrigatórios etapa 3
        if (
          !collect.data_fim_curso_superior ||
          !collect.cidade_fim_curso ||
          !collect.instituto_secundaria ||
          !collect.data_fim_secundaria
        ) {
          toast(TT("msg.address.fillRequired"), "warn");
          return false;
        }
        break;
      default:
        return true;
    }

    const r = await fetch(API.step(n), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, ...collect }),
    });

    // 👇 Protege contra 500/HTML no back-end
    if (!r.ok) {
      toast(TT("msg.step.saveFail").replace("{n}", String(n)), "err");
      return false;
    }

    let data;
    try {
      data = await r.json();
    } catch (e) {
      toast(TT("msg.step.saveFail").replace("{n}", String(n)), "err");
      return false;
    }

    if (!data.ok) {
      toast(TT("msg.step.saveFail").replace("{n}", String(n)), "err");
      return false;
    }
    toast(TT("msg.step.saved").replace("{n}", String(n)), "ok");
    return true;
  }

// ------------------------------- Uploads ---------------------------------
const MAX_UPLOAD_BYTES = 8 * 1024 * 1024;
const ALLOWED_MIME = new Set(["image/jpeg", "image/png", "application/pdf"]);


// ============================ Upload Progress UI =========================
function uploadProgressShow(){
  const box = document.getElementById("uploadProgressBox");
  if(box) box.hidden = false;
}

function uploadProgressHide(){
  const box = document.getElementById("uploadProgressBox");
  if(box) box.hidden = true;
}

function uploadProgressSet(percent){
  const circle = document.getElementById("uploadProgressCircle");
  const label  = document.getElementById("uploadPercent");

  percent = Math.max(0, Math.min(100, percent|0));

  if(circle) circle.setAttribute("stroke-dasharray", percent + ",100");
  if(label)  label.textContent = percent + "%";
}


// ---------------------------- Upload individual --------------------------
async function uploadOne(file, tipo, progressCb) {

  const id = storage.id;

  if (!id) {
    toast(TT("msg.step.idMissing"), "err");
    return false;
  }

  if (!file) return true;

  if (file.size > MAX_UPLOAD_BYTES) {
    toast(TT("msg.upload.fileTooBig").replace("{name}", file.name), "warn");
    return false;
  }

  if (!ALLOWED_MIME.has(file.type)) {
    toast(TT("msg.upload.mimeNotAllowed").replace("{type}", file.type), "warn");
    return false;
  }

  const fd = new FormData();
  fd.append("id", id);
  fd.append("tipo", tipo);
  fd.append("file", file);

  return new Promise((resolve)=>{

    const xhr = new XMLHttpRequest();

    xhr.upload.onprogress = (e)=>{
      if(e.lengthComputable && progressCb){
        const pct = Math.round((e.loaded / e.total) * 100);
        progressCb(pct);
      }
    };

    xhr.onload = ()=>{
      try{
        const data = JSON.parse(xhr.responseText);

        if(!data.ok){
          toast(TT("msg.upload.fail").replace("{kind}", tipo), "err");
          resolve(false);
          return;
        }

        resolve(true);

      }catch{
        toast(TT("msg.upload.fail").replace("{kind}", tipo), "err");
        resolve(false);
      }
    };

    xhr.onerror = ()=>{
      toast(TT("msg.upload.fail").replace("{kind}", tipo), "err");
      resolve(false);
    };

    xhr.open("POST", API.upload);
    xhr.send(fd);

  });
}



// --------------------------- Upload Step 4 -------------------------------
async function handleUploadsStep4() {

  const btn = document.getElementById("btn-confirm");

  const fCarnet = $("#up_carnet").files[0];
  const fSign   = $("#up_sign").files[0];
  const fDocF   = $("#up_doc_f").files[0];
  const fDocB   = $("#up_doc_b").files[0];

  if (!fCarnet || !fSign || !fDocF || !fDocB) {
    toast(TT("msg.address.fillRequired"), "warn");
    return false;
  }

  btn.disabled = true;

  uploadProgressShow();
  uploadProgressSet(0);

  const files = [
    {file: fCarnet, tipo:"FOTO_CARNET"},
    {file: fSign,   tipo:"ASSINATURA"},
    {file: fDocF,   tipo:"DOC_FRENTE"},
    {file: fDocB,   tipo:"DOC_VERSO"}
  ];

  for(let i=0;i<files.length;i++){

    const ok = await uploadOne(files[i].file, files[i].tipo, (pct)=>{

      const base = (i / files.length) * 100;
      const part = pct / files.length;

      uploadProgressSet(Math.round(base + part));

    });

    if(!ok){
      uploadProgressHide();
      btn.disabled = false;
      return false;
    }
  }

  uploadProgressSet(100);

  setTimeout(()=>{
    uploadProgressHide();
  },400);

  return true;
}



// --------------------------- Confirmar envio -----------------------------
async function confirmAndSubmit() {

  const id = storage.id;

  if (!id) {
    toast(TT("msg.confirm.idMissing"), "err");
    return;
  }

  const consent = $("#consent").checked;

  if (!consent) {
    toast(TT("msg.address.fillRequired"), "warn");
    return;
  }

  const okUploads = await handleUploadsStep4();

  if (!okUploads) return;

  const pais = ($("#pais").value || storage.pais || "").toUpperCase();
  const email = $("#email").value.trim();
  const e164  = getE164();

  if (!e164) {
    toast(TT("msg.phone.invalid"), "warn");
    return;
  }

  const payload = {
    id,
    consentimento: !!consent,
    pais,
    email,
    telefone: e164
  };

  try{

    const r = await fetch(API.submit,{
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body:JSON.stringify(payload)
    });

    if(!r.ok){
      toast(TT("msg.confirm.fail"), "err");
      return;
    }

    const data = await r.json();

    if(!data.ok){
      toast(TT("msg.confirm.fail"), "err");
      return;
    }

    $("#confirm_ok").textContent = TT("msg.confirm.okLabel");
    toast(TT("msg.confirm.okToast"), "ok");

    showStep("step5");

  }catch{
    toast(TT("msg.confirm.fail"), "err");
  }
}


// postal-auto.js — único módulo de CEP/código postal autopreenchido ==============================================

(function () {
  // ===== Utils =====
  const $ = (sel) => document.querySelector(sel);
  const on = (el, ev, fn) => el && el.addEventListener(ev, fn, { passive: true });
  const debounce = (fn, ms=400) => {
    let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
  };

  // Se já existir no seu projeto, mantenha; aqui é fallback "passa-ativo".
  const maskPostalByCountry = window.maskPostalByCountry || ((code, v) => v);

  // Marca/Desmarca “autopreenchido”
  const setIfEmptyOrAuto = (sel, val) => {
    const el = $(sel);
    if (!el || val == null) return;
    if (!el.value || el.dataset.auto === "1") {
      el.value = val;
      el.dataset.auto = "1";
    }
  };
  const disableAutoOnInput = (sel) => {
    const el = $(sel);
    if (!el || el._autoBound) return;
    on(el, "input", () => { delete el.dataset.auto; });
    el._autoBound = true;
  };

  // ===== Núcleo =====
  async function fetchPostal(pais, postalRaw) {
    const body = JSON.stringify({ pais: (pais||"").toUpperCase(), postal: postalRaw });
    const r = await fetch("/geo/postal", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body
    });
    if (!r.ok) return { ok: false };
    return r.json(); // contrato plano: { ok, countryCode, postal, state, city, district?, street?, provider }
  }

  function fillFromResponse(resp, rawPostal) {
    // Mapeia campos que teu back já retorna (PLANO)
    setIfEmptyOrAuto("#addr1",        resp.street || "");
    setIfEmptyOrAuto("#city",         resp.city   || "");
    setIfEmptyOrAuto("#state_region", resp.state  || "");
    if (resp.province_code) setIfEmptyOrAuto("#province_code", resp.province_code);

    // Normaliza o input do CEP/código, se mudou
    const pais = (resp.countryCode || "").toUpperCase();
    if (resp.postal && resp.postal !== rawPostal) {
      const el = $("#postal");
      if (el) el.value = maskPostalByCountry(pais, resp.postal);
    }

    // Feedback leve
    const note = $("#addr_ok");
    const msg  = (window.TT && TT("msg.address.autofilled")) || "Endereço preenchido automaticamente.";
    if (note) {
      note.textContent = msg;
      setTimeout(() => { if (note.textContent === msg) note.textContent = ""; }, 4000);
    }
    if (window.toast) toast(msg, "ok");
  }

  async function doPostalLookup() {
    const paisEl   = $("#pais");
    const postalEl = $("#postal");
    if (!paisEl || !postalEl) return;

    const pais = (paisEl.value || (window.storage && storage.pais) || "").toUpperCase();
    const raw  = (postalEl.value || "").trim();
    if (!pais || !raw) return;

    // Validações mínimas por país (evita bater na API cedo demais)
    const digits = raw.replace(/\D/g, "");
    if (pais === "BR" && digits.length !== 8) return;
    if (pais === "ES" && digits.length !== 5) return;
    if (pais === "PT" && !(digits.length === 7 || /^\d{4}-\d{3}$/.test(raw))) return;
    if (!["BR", "ES", "PT"].includes(pais) && digits.length < 3) return;

    try {
      const resp = await fetchPostal(pais, raw);
      if (!resp || !resp.ok) {
        if (window.toast) toast("CEP/Código postal não encontrado.", "warn");
        return;
      }
      fillFromResponse(resp, raw);
    } catch { /* silencioso */ }
  }

  // ===== Inicialização (única) =====
  function initPostalAuto() {
    const postal = $("#postal");
    if (!postal || postal._bindDone) return; // evita duplicidade
    postal._bindDone = true;

    // Máscara leve por país
    on(postal, "input", () => {
      const pais = ($("#pais")?.value || (window.storage && storage.pais) || "").toUpperCase();
      const cur  = postal.value;
      const masked = maskPostalByCountry(pais, cur);
      if (masked !== cur) postal.value = masked;
    });

    // Se o usuário digitar manualmente, não sobrescrever depois
    ["#addr1","#city","#state_region","#province_code"].forEach(disableAutoOnInput);

    // Lookup com debounce (uma única função e um único binding)
    const debouncedLookup = debounce(doPostalLookup, 400);
    on(postal, "keyup",  debouncedLookup);
    on(postal, "change", debouncedLookup);
    on(postal, "blur",   debouncedLookup);
  }

  // ===== API pública opcional =====
  window.PreencherPorCEP = async function (pais, cep) {
    const resp = await fetchPostal(pais, cep);
    if (resp && resp.ok) fillFromResponse(resp, cep);
    return resp;
  };

  // Auto-init no DOM pronto
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initPostalAuto);
  } else {
    initPostalAuto();
  }
})();


// --------------------------- Salvar Endereço -----------------------------
async function saveAddress() {
  const id = storage.id;
  if (!id) { toast(TT("msg.step.idMissing"), "err"); return; }

  const addr1        = ($("#addr1").value || "").trim();
  const addrNumber   = ($("#addr_number").value || "").trim();
  const addr2        = ($("#addr2").value || "").trim();
  const postal       = ($("#postal").value || "").trim();
  const city         = ($("#city").value || "").trim();
  const stateRegion  = ($("#state_region").value || "").trim();
  const provinceCode = ($("#province_code").value || "").trim();
  const pais         = ($("#pais").value || storage.pais || "").toUpperCase();

  // Validação do número
  const num = addrNumber.toUpperCase().replace(/\s+/g, "");
  const isSN = (num === "S/N" || num === "SN");
  const isNA = (num === "N/A" || num === "NA");
  const hasNumberLike = /^[0-9]+[A-Z]?$/.test(num);
  if (!isSN && !isNA && !hasNumberLike) {
    toast(TT("msg.addrNumber.required"), "warn");
    $("#addr_number").classList.add("is-invalid");
    $("#addr_number").focus();
    return;
  } else {
    $("#addr_number").classList.remove("is-invalid");
  }

  // Campos mínimos
  if (!addr1 || !city || !stateRegion || !postal) {
    toast(TT("msg.address.fillRequired"), "warn");
    return;
  }

  const payload = {
    id,
    pais,
    address_line1: addr1,
    address_number: (isNA ? "N/A" : num),
    address_line2: addr2 || undefined,
    postal_code: postal,
    city,
    state_region: stateRegion,
    province_code: provinceCode || undefined
  };

  try {
    const r = await fetch(API.submitAddress, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await r.json();
    if (!data.ok) { toast(TT("msg.address.fail"), "err"); return; }

    // Feedback
    const okInline = TT("msg.address.okInline");
    const okNode = document.getElementById("addr_ok");
    if (okNode) {
      okNode.textContent = okInline;
      setTimeout(() => { if (okNode.textContent === okInline) okNode.textContent = ""; }, 3000);
    }
    toast(okInline, "ok");

    // ✅ Redireciona SOMENTE após salvar o endereço
    const email = ($("#email").value || localStorage.getItem("last_login_email") || "").trim().toLowerCase();
    try { localStorage.setItem("last_login_email", email); } catch {}
    window.location.assign(`/painel/ui?email=${encodeURIComponent(email)}`);

  } catch {
    toast(TT("msg.address.fail"), "err");
  }
}

  // -------------------- Autosave + Restore (localStorage) ------------------
  const LS_KEY = "lead_autosave_v1";

  function snapshotStep0() {
    return {
      pais: ($("#pais").value || "").toUpperCase(),
      email: $("#email").value || "",
      tel: $("#tel").value || "",
      tel_iso2: $("#tel_iso2").value || "",
      tel_ddi: $("#tel_ddi").value || "",
      country_name: $("#country_name").value || ""
    };
  }
  function snapshotStep1() {
    // documento_valor continua existindo (campo principal dinâmico)
    return {
      nome_completo: $("#nome_completo").value || "",
      data_nascimento: $("#data_nascimento").value || "",
      cidade_nascimento: $("#cidade_nascimento").value || "",
      documento_valor: ($("#documento_valor")?.value || "")
    };
  }
  function snapshotStep2() {
    return {
      orgao_emissor: $("#orgao_emissor").value || "",
      nome_pai: $("#nome_pai").value || "",
      nome_mae: $("#nome_mae").value || "",
      nome_curso: $("#nome_curso").value || ""
    };
  }
  function snapshotStep3() {
    return {
      data_fim_curso_superior: $("#data_fim_curso_superior").value || "",
      cidade_fim_curso: $("#cidade_fim_curso").value || "",
      instituto_secundaria: $("#instituto_secundaria").value || "",
      data_fim_secundaria: $("#data_fim_secundaria").value || ""
    };
  }
  function snapshotAddress() {
    return {
      address_line1: $("#addr1").value || "",
      addr_number: $("#addr_number").value || "",
      address_line2: $("#addr2").value || "",
      postal_code: $("#postal").value || "",
      city: $("#city").value || "",
      state_region: $("#state_region").value || "",
      province_code: $("#province_code").value || ""
    };
  }

  function saveLocal(partial) {
    const cur = JSON.parse(localStorage.getItem(LS_KEY) || "{}");
    const merged = { ...cur, ...partial, lead_id: storage.id || cur.lead_id || "" };
    localStorage.setItem(LS_KEY, JSON.stringify(merged));
  }

  function loadLocal() {
    try { return JSON.parse(localStorage.getItem(LS_KEY) || "{}"); } catch { return {}; }
  }

  function restoreIntoFields(data = {}) {
    // step0
    if (data.pais) $("#pais").value = data.pais;
    if (data.email) $("#email").value = data.email;
    if (data.country_name) $("#country_name").value = data.country_name;

    if (data.pais && iti) iti.setCountry(String(data.pais).toLowerCase());
    if (data.tel) $("#tel").value = data.tel;
    if (data.tel_iso2) $("#tel_iso2").value = data.tel_iso2;
    if (data.tel_ddi)  $("#tel_ddi").value  = data.tel_ddi;

    // step1
    if (data.nome_completo) $("#nome_completo").value = data.nome_completo;
    if (data.data_nascimento) $("#data_nascimento").value = data.data_nascimento;
    if (data.cidade_nascimento) $("#cidade_nascimento").value = data.cidade_nascimento;

    // documento principal será recolocado após render dos doc fields
    // mas se já existir o input #documento_valor renderizado, aplicamos:
    if (data.documento_valor && $("#documento_valor")) {
      $("#documento_valor").value = data.documento_valor;
    }

    // step2
    if (data.orgao_emissor) $("#orgao_emissor").value = data.orgao_emissor;
    if (data.nome_pai) $("#nome_pai").value = data.nome_pai;
    if (data.nome_mae) $("#nome_mae").value = data.nome_mae;
    if (data.nome_curso) $("#nome_curso").value = data.nome_curso;

    // step3
    if (data.data_fim_curso_superior) $("#data_fim_curso_superior").value = data.data_fim_curso_superior;
    if (data.cidade_fim_curso) $("#cidade_fim_curso").value = data.cidade_fim_curso;
    if (data.instituto_secundaria) $("#instituto_secundaria").value = data.instituto_secundaria;
    if (data.data_fim_secundaria) $("#data_fim_secundaria").value = data.data_fim_secundaria;

    // address
    if (data.address_line1) $("#addr1").value = data.address_line1;
    if (data.addr_number)   $("#addr_number").value = data.addr_number;   // <--- ADICIONE ESTA LINHA
    if (data.address_line2) $("#addr2").value = data.address_line2;
    if (data.postal_code)   $("#postal").value = data.postal_code;
    if (data.city)          $("#city").value = data.city;
    if (data.state_region)  $("#state_region").value = data.state_region;
    if (data.province_code) $("#province_code").value = data.province_code;
  }

  const debLocal = debounce(() => {
    saveLocal({
      ...snapshotStep0(),
      ...snapshotStep1(),
      ...snapshotStep2(),
      ...snapshotStep3(),
      ...snapshotAddress(),
      passo_atual: stepsOrder.findIndex(s => !$("#" + s).hidden)
    });
  }, 300);

  // Salva no servidor também (quando já há email/tel) — agora incluindo docs extras
  const debRemote = debounce(async () => {
    const s0 = snapshotStep0();
    if (!s0.email) return;
    if (!($("#tel").value || "").trim()) return;

    let telefone_e164 = "";
    try { telefone_e164 = getE164(); } catch {}

    const payload = {
      id: storage.id || undefined,
      pais: s0.pais || undefined,
      email: s0.email || undefined,
      telefone: telefone_e164 || undefined,
      telefone_e164: telefone_e164 || undefined,
      country_name: s0.country_name || undefined,
      ...snapshotStep2(),
      ...snapshotStep3(),
      ...snapshotAddress(),
    };

    // junta step1 + documentos dinâmicos
    Object.assign(payload, snapshotStep1());
    _collectStep1DocsInto(payload);

    try {
      const r = await fetch(API.saveDraft, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await r.json();
      if (data && data.id) {
        storage.id = data.id;
        saveLocal({ lead_id: data.id });
      }
    } catch {}
  }, 800);

  // ------------------------------ Bindings ---------------------------------
  function bind() {
    const yr = $("#yr"); if (yr) yr.textContent = new Date().getFullYear();

    initTheme();
    storage.syncDDI = true;

    $("#pais")?.addEventListener("change", () => {
      const code = ($("#pais").value || "BR").toUpperCase();
      storage.pais = code;

      // Sincroniza telefone (opcional)
      if (storage.syncDDI && iti) {
        iti.setCountry(code.toLowerCase());
        const c = iti.getSelectedCountryData();
        storage.telISO2 = c?.iso2 || code.toLowerCase();
        storage.telDDI  = c?.dialCode || "";
        $("#tel_iso2").value = storage.telISO2 || "";
        $("#tel_ddi").value  = storage.telDDI  || "";
      }

      // i18n e documentos
      if (window.I18N && typeof window.I18N.setLocaleByCountry === "function") {
        window.I18N.setLocaleByCountry(code);
      }
      if (window.I18N && typeof window.I18N.apply === "function") {
        window.I18N.apply();
      }
      onCountryChangedForDocs();
    });

    function bindYearMask() {
      const y = document.getElementById("data_fim_secundaria");
      if (!y) return;
      y.addEventListener("input", () => {
        let v = (y.value || "").replace(/[^\d]/g, "").slice(0,4);
        y.value = v;
      });
      y.addEventListener("blur", () => {
        const v = y.value;
        const n = parseInt(v, 10);
        const ok = /^\d{4}$/.test(v) && n >= 1900 && n <= 2100;
        y.classList.toggle("is-invalid", !ok && v !== "");
      });
    }

    bindYearMask();

    $("#btn-step0-next")?.addEventListener("click", async () => {
      const id = await saveDraftStep0();
      if (id) showStep("step1");
    });
    $("#btn-step1-next")?.addEventListener("click", async () => { if (await saveStep(1)) showStep("step2"); });
    $("#btn-step2-next")?.addEventListener("click", async () => { if (await saveStep(2)) showStep("step3"); });
    $("#btn-step3-next")?.addEventListener("click", async () => { if (await saveStep(3)) showStep("step4"); });
    $("#btn-confirm")?.addEventListener("click", async () => { await confirmAndSubmit(); });
    $("#btn-save-address")?.addEventListener("click", async () => { await saveAddress(); });

    $$("button[data-action='back']").forEach(btn => {
      btn.addEventListener("click", () => {
        const target = btn.getAttribute("data-target");
        const sid = stepsOrder[Number(target)] || "step0";
        showStep(sid);
      });
    });

    // Autosave (local e remoto), com debounce
    document.addEventListener("input", debLocal, true);
    document.addEventListener("change", debLocal, true);
    document.addEventListener("input", debRemote, true);
    document.addEventListener("change", debRemote, true);

    window.addEventListener("beforeunload", () => {
      try { debLocal(); } catch {}
    });
  }

  // --------------------------------- Boot ----------------------------------
  function guessFromNavigator() {
    const l = (navigator.language || "en").toLowerCase();
    if (l.startsWith("pt")) return "BR";
    if (l.startsWith("es")) return "ES";
    return "US";
  }

  async function boot() {
    await initIntlTelInput();

    // 0) Restaura do localStorage (antes de aplicar país)
    const local = loadLocal();
    if (local && Object.keys(local).length) {
      restoreIntoFields(local);
    }

    // 1) Descobre país via servidor, aplica e constrói doc fields
    const ccServer = await detectCountryCodeFromServer();
    const applied = await applyCountry(ccServer || guessFromNavigator());

    // Após render dos campos de documento, se havia documento salvo local, repõe
    const loc2 = loadLocal();
    if (loc2 && loc2.documento_valor && $("#documento_valor")) {
      $("#documento_valor").value = loc2.documento_valor;
    }

    // 2) Se já existe lead salvo, busca rascunho completo
    const leadId = storage.id || local.lead_id || "";
    if (leadId) {
      try {
        const r = await fetch(`/draft/${encodeURIComponent(leadId)}`);
        if (r.ok) {
          const resp = await r.json();
          const data = resp && resp.data ? resp.data.lead || {} : {};
          // Reaplica país se vier do servidor
          const serverPais = (data.pais || applied || "").toUpperCase();
          if (serverPais) await applyCountry(serverPais);
          // Restaura campos padrão
          restoreIntoFields({
            ...data,
            documento_valor: data.documento_valor || loc2.documento_valor || ""
          });
          // Documento após render
          if (data.documento_valor && $("#documento_valor")) {
            $("#documento_valor").value = data.documento_valor;
          }
          // Telefone
          if (data.telefone_e164) await prefillPhone(data.telefone_e164, data.tel_iso2);
        }
      } catch {}
    }

    // Garante render inicial de docs
    onCountryChangedForDocs();

    bind();

    if (storage.id) toast(TT("msg.boot.resume"), "ok");
    else toast(TT("msg.boot.welcome"), "ok");

    showStep("step0");
  }

  // ------------------------------ Exposição --------------------------------
  window.Web = {
    async prefill({ pais, email, phoneE164, phoneISO2, countryName } = {}) {
      if (pais) {
        await applyCountry(pais.toUpperCase());
      }
      if (typeof email === "string") $("#email").value = email;
      if (typeof countryName === "string") $("#country_name").value = countryName;
      if (phoneE164) await prefillPhone(phoneE164, phoneISO2 || (pais ? pais.toLowerCase() : undefined));
    },

    setTheme(theme) {
      applyTheme(theme === "dark" ? "theme-dark" : theme === "auto" ? "theme-auto" : "theme-light");
    },

    setLocale(locale) {
      if (window.I18N && typeof window.I18N.setLocale === "function") {
        window.I18N.setLocale(locale);
        if (typeof window.I18N.apply === "function") window.I18N.apply();
        // Redesenha labels de doc com novo idioma
        onCountryChangedForDocs();
      }
    },

    setLocaleByCountry(cc) {
      if (window.I18N && typeof window.I18N.setLocaleByCountry === "function") {
        window.I18N.setLocaleByCountry((cc||"").toUpperCase());
        if (typeof window.I18N.apply === "function") window.I18N.apply();
        onCountryChangedForDocs();
      }
    }
  };

  // Start
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
