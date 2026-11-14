"use strict";

var API = "https://controle.confiaro.com/api";

var BROWSER_LABELS = {
  chrome: "Chrome",
  edge: "Edge",
  firefox: "Firefox",
  opera: "Opera",
  outro: "Outro",
};

var BROWSER_COLORS = {
  chrome: "#4285f4",
  edge: "#0078d4",
  firefox: "#ff7139",
  opera: "#ff1b2d",
  outro: "#6b7280",
};

// --- State ---

var accessToken = null;
var refreshToken = null;
var devices = [];
var selectedDeviceId = null;
var cookieData = {};
var selectedProfiles = {};

// --- DOM cache ---

var el = {};

// --- Init ---

document.addEventListener("DOMContentLoaded", async function () {
  el = {
    loginScreen: document.getElementById("login-screen"),
    dashScreen: document.getElementById("dashboard-screen"),
    loginEmail: document.getElementById("login-email"),
    loginPassword: document.getElementById("login-password"),
    loginBtn: document.getElementById("login-btn"),
    loginError: document.getElementById("login-error"),
    userName: document.getElementById("user-name"),
    logoutBtn: document.getElementById("logout-btn"),
    refreshBtn: document.getElementById("refresh-btn"),
    devicesList: document.getElementById("devices-list"),
    mainScroll: document.getElementById("main-scroll"),
    emptyState: document.getElementById("empty-state"),
    cookieBrowser: document.getElementById("cookie-browser"),
    deviceName: document.getElementById("device-name"),
    deviceMeta: document.getElementById("device-meta"),
    browsersContainer: document.getElementById("browsers-container"),
    injectBar: document.getElementById("inject-bar"),
    selectAll: document.getElementById("select-all"),
    selectInfo: document.getElementById("select-info"),
    injectBtn: document.getElementById("inject-btn"),
    progressWrap: document.getElementById("progress-wrap"),
    progressFill: document.getElementById("progress-fill"),
    progressText: document.getElementById("progress-text"),
    injectStatus: document.getElementById("inject-status"),
  };

  el.loginPassword.addEventListener("keydown", function (e) {
    if (e.key === "Enter") doLogin();
  });
  el.loginEmail.addEventListener("keydown", function (e) {
    if (e.key === "Enter") el.loginPassword.focus();
  });
  el.loginBtn.addEventListener("click", doLogin);
  el.logoutBtn.addEventListener("click", doLogout);
  el.refreshBtn.addEventListener("click", function () {
    loadDevices();
  });
  el.selectAll.addEventListener("change", toggleSelectAll);
  el.injectBtn.addEventListener("click", doInject);

  try {
    var stored = await chrome.storage.local.get([
      "accessToken",
      "refreshToken",
      "userName",
    ]);
    if (stored.accessToken && stored.refreshToken) {
      accessToken = stored.accessToken;
      refreshToken = stored.refreshToken;
      showDashboard(stored.userName || "");
      loadDevices();
    }
  } catch (_) {}
});

// =============================================
//  Screens
// =============================================

function showLogin() {
  el.loginScreen.classList.add("active");
  el.dashScreen.classList.remove("active");
}

function showDashboard(userName) {
  el.loginScreen.classList.remove("active");
  el.dashScreen.classList.add("active");
  if (userName) el.userName.textContent = userName;
}

// =============================================
//  API helper with JWT refresh
// =============================================

async function api(url, opts) {
  if (!opts) opts = {};
  if (!opts.headers) opts.headers = {};
  if (accessToken) opts.headers["Authorization"] = "Bearer " + accessToken;
  if (!opts.headers["Content-Type"])
    opts.headers["Content-Type"] = "application/json";

  var resp = await fetch(url, opts);

  if (resp.status === 401 && refreshToken) {
    var rr = await fetch(API + "/auth/refresh/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: refreshToken }),
    });
    if (rr.ok) {
      var data = await rr.json();
      accessToken = data.access;
      await chrome.storage.local.set({ accessToken: accessToken });
      opts.headers["Authorization"] = "Bearer " + accessToken;
      resp = await fetch(url, opts);
    } else {
      await doLogout();
      throw new Error("Sessao expirada. Faca login novamente.");
    }
  }

  if (!resp.ok) {
    var detail = "";
    try {
      var body = await resp.json();
      detail = body.detail || body.error || JSON.stringify(body);
    } catch (_) {
      detail = "Erro " + resp.status;
    }
    throw new Error(detail);
  }

  return resp.json();
}

// =============================================
//  Login / Logout
// =============================================

async function doLogin() {
  var email = el.loginEmail.value.trim();
  var password = el.loginPassword.value;

  hideLoginError();

  if (!email || !password) {
    showLoginError("Preencha usuario/e-mail e senha.");
    return;
  }

  el.loginBtn.disabled = true;
  el.loginBtn.textContent = "Entrando...";

  try {
    var resp = await fetch(API + "/auth/login/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: email,
        password: password,
        device_identifier: "extension-cookie-injector",
        device_name: "Extensao Injetor de Cookies",
      }),
    });

    if (!resp.ok) {
      var msg = "Usuario ou senha invalidos.";
      try {
        var b = await resp.json();
        if (b.detail) msg = b.detail;
      } catch (_) {}
      throw new Error(msg);
    }

    var data = await resp.json();
    accessToken = data.access;
    refreshToken = data.refresh;

    await chrome.storage.local.set({
      accessToken: accessToken,
      refreshToken: refreshToken,
      userName: email,
    });

    showDashboard(email);
    loadDevices();
  } catch (e) {
    showLoginError(e.message);
  } finally {
    el.loginBtn.disabled = false;
    el.loginBtn.textContent = "Entrar";
  }
}

async function doLogout() {
  accessToken = null;
  refreshToken = null;
  devices = [];
  selectedDeviceId = null;
  cookieData = {};
  selectedProfiles = {};

  try {
    await chrome.storage.local.remove([
      "accessToken",
      "refreshToken",
      "userName",
    ]);
  } catch (_) {}

  el.loginEmail.value = "";
  el.loginPassword.value = "";
  el.devicesList.innerHTML = "";
  showLogin();
}

function showLoginError(msg) {
  el.loginError.textContent = msg;
  el.loginError.style.display = "block";
}

function hideLoginError() {
  el.loginError.style.display = "none";
}

// =============================================
//  Devices
// =============================================

async function loadDevices() {
  el.devicesList.innerHTML =
    '<div class="loading-msg">Carregando dispositivos...</div>';

  try {
    devices = await api(API + "/ext/devices/");
    renderDevices();
  } catch (e) {
    el.devicesList.innerHTML =
      '<div class="loading-msg">Erro: ' + esc(e.message) + "</div>";
  }
}

function renderDevices() {
  el.devicesList.innerHTML = "";

  if (!devices.length) {
    el.devicesList.innerHTML =
      '<div class="loading-msg">Nenhum dispositivo encontrado.</div>';
    return;
  }

  var byOwner = {};
  for (var i = 0; i < devices.length; i++) {
    var d = devices[i];
    var owner = d.owner || "Meus dispositivos";
    if (!byOwner[owner]) byOwner[owner] = [];
    byOwner[owner].push(d);
  }

  var owners = Object.keys(byOwner);
  var showLabel = owners.length > 1;

  for (var oi = 0; oi < owners.length; oi++) {
    var ownerName = owners[oi];

    if (showLabel) {
      var lbl = document.createElement("div");
      lbl.className = "owner-label";
      lbl.textContent = ownerName;
      el.devicesList.appendChild(lbl);
    }

    var devs = byOwner[ownerName];
    for (var di = 0; di < devs.length; di++) {
      el.devicesList.appendChild(createDeviceCard(devs[di]));
    }
  }
}

function createDeviceCard(d) {
  var card = document.createElement("div");
  card.className = "device-card" + (d.id === selectedDeviceId ? " active" : "");
  card.dataset.id = d.id;

  var lastSeen = d.last_seen
    ? new Date(d.last_seen).toLocaleString("pt-BR")
    : "nunca";

  var tagsHtml = "";
  if (d.browsers && d.browsers.length) {
    tagsHtml = '<div class="d-tags">';
    for (var bi = 0; bi < d.browsers.length; bi++) {
      var bName = d.browsers[bi];
      var cls = bName.toLowerCase();
      tagsHtml += '<span class="b-tag ' + cls + '">' + esc(bName) + "</span>";
    }
    tagsHtml += "</div>";
  }

  card.innerHTML =
    '<div class="d-name">' +
    esc(d.name || d.device_identifier) +
    "</div>" +
    '<div class="d-meta">' +
    d.cookie_count +
    " dominios capturados</div>" +
    '<div class="d-meta">Ultimo acesso: ' +
    lastSeen +
    "</div>" +
    tagsHtml;

  card.addEventListener("click", function () {
    selectDevice(d);
  });

  return card;
}

// =============================================
//  Device selection -> load cookies
// =============================================

async function selectDevice(device) {
  selectedDeviceId = device.id;

  var cards = document.querySelectorAll(".device-card");
  for (var i = 0; i < cards.length; i++) {
    cards[i].classList.toggle(
      "active",
      parseInt(cards[i].dataset.id) === device.id
    );
  }

  el.emptyState.style.display = "none";
  el.cookieBrowser.style.display = "block";
  el.injectBar.style.display = "block";
  el.deviceName.textContent = device.name || device.device_identifier;
  el.deviceMeta.textContent = device.cookie_count + " dominios capturados";
  el.browsersContainer.innerHTML =
    '<div class="loading-msg">Carregando cookies...</div>';
  el.injectBtn.disabled = true;
  el.progressWrap.style.display = "none";
  hideInjectStatus();
  selectedProfiles = {};
  cookieData = {};

  try {
    cookieData = await api(API + "/ext/cookies/" + device.id + "/");
    renderCookieTree();
  } catch (e) {
    el.browsersContainer.innerHTML =
      '<div class="loading-msg">Erro: ' + esc(e.message) + "</div>";
  }
}

// =============================================
//  Cookie tree rendering
// =============================================

function renderCookieTree() {
  el.browsersContainer.innerHTML = "";

  var keys = Object.keys(cookieData);
  if (!keys.length) {
    el.browsersContainer.innerHTML =
      '<div class="loading-msg">Nenhum cookie capturado neste dispositivo.</div>';
    el.injectBtn.disabled = true;
    el.injectBar.style.display = "none";
    return;
  }

  var byBrowser = {};
  for (var ki = 0; ki < keys.length; ki++) {
    var key = keys[ki];
    var g = cookieData[key];
    var b = g.browser || "outro";
    if (!byBrowser[b]) {
      byBrowser[b] = {
        label: BROWSER_LABELS[b] || b,
        color: BROWSER_COLORS[b] || BROWSER_COLORS.outro,
        profiles: [],
      };
    }
    byBrowser[b].profiles.push({
      key: key,
      profile: g.profile || "Default",
      cookies: g.cookies || [],
      domain_count: g.domain_count || 0,
    });
  }

  var browserKeys = Object.keys(byBrowser);
  for (var bi = 0; bi < browserKeys.length; bi++) {
    var bKey = browserKeys[bi];
    var bData = byBrowser[bKey];
    el.browsersContainer.appendChild(createBrowserSection(bKey, bData));
  }

  el.selectAll.checked = true;
  el.selectAll.indeterminate = false;
  updateSelectionInfo();
  el.injectBtn.disabled = false;
}

function createBrowserSection(browserKey, bData) {
  var section = document.createElement("div");
  section.className = "browser-section";

  var totalCookies = 0;
  var totalDomains = 0;
  for (var i = 0; i < bData.profiles.length; i++) {
    totalCookies += bData.profiles[i].cookies.length;
    totalDomains += bData.profiles[i].domain_count;
  }

  var title = document.createElement("div");
  title.className = "browser-title";
  title.innerHTML =
    '<span class="arrow open">&#9654;</span>' +
    '<span class="dot" style="background:' +
    bData.color +
    '"></span>' +
    '<span class="bname">' +
    esc(bData.label) +
    "</span>" +
    '<span class="bcount">' +
    bData.profiles.length +
    " perfil(is) &middot; " +
    totalDomains +
    " dominios &middot; " +
    totalCookies +
    " cookies</span>";

  section.appendChild(title);

  var profilesDiv = document.createElement("div");
  profilesDiv.className = "browser-profiles";

  for (var pi = 0; pi < bData.profiles.length; pi++) {
    profilesDiv.appendChild(createProfileRow(bData.profiles[pi]));
  }

  section.appendChild(profilesDiv);

  title.addEventListener("click", function () {
    profilesDiv.classList.toggle("collapsed");
    title.querySelector(".arrow").classList.toggle("open");
  });

  return section;
}

function createProfileRow(p) {
  var row = document.createElement("div");
  row.className = "profile-row";

  selectedProfiles[p.key] = true;

  var domainMap = {};
  for (var ci = 0; ci < p.cookies.length; ci++) {
    var c = p.cookies[ci];
    var d = (c.domain || "").replace(/^\./, "");
    if (!domainMap[d]) domainMap[d] = 0;
    domainMap[d]++;
  }
  var domainEntries = Object.entries(domainMap).sort(function (a, b) {
    return b[1] - a[1];
  });

  var head = document.createElement("div");
  head.className = "profile-head";

  var cb = document.createElement("input");
  cb.type = "checkbox";
  cb.checked = true;
  cb.dataset.key = p.key;
  cb.addEventListener("change", function () {
    if (cb.checked) {
      selectedProfiles[p.key] = true;
    } else {
      delete selectedProfiles[p.key];
    }
    updateSelectionInfo();
  });
  cb.addEventListener("click", function (e) {
    e.stopPropagation();
  });
  head.appendChild(cb);

  var info = document.createElement("div");
  info.className = "profile-info";
  info.innerHTML =
    '<div class="pname">' +
    esc(p.profile) +
    "</div>" +
    '<div class="pmeta">' +
    p.domain_count +
    " dominios &middot; " +
    p.cookies.length +
    " cookies</div>";
  head.appendChild(info);

  if (domainEntries.length > 0) {
    var expandBtn = document.createElement("span");
    expandBtn.className = "expand-btn";
    expandBtn.textContent = "Ver dominios";
    expandBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      var dl = row.querySelector(".domain-list");
      if (!dl) return;
      var isOpen = dl.classList.contains("open");
      dl.classList.toggle("open");
      expandBtn.textContent = isOpen ? "Ver dominios" : "Ocultar";
    });
    head.appendChild(expandBtn);
  }

  row.appendChild(head);

  if (domainEntries.length > 0) {
    var domainList = document.createElement("div");
    domainList.className = "domain-list";

    for (var di = 0; di < domainEntries.length; di++) {
      var domain = domainEntries[di][0];
      var count = domainEntries[di][1];
      var item = document.createElement("div");
      item.className = "domain-item";
      item.innerHTML =
        '<span class="dn">' +
        esc(domain || "(vazio)") +
        "</span>" +
        '<span class="dc">' +
        count +
        " cookie" +
        (count > 1 ? "s" : "") +
        "</span>";
      domainList.appendChild(item);
    }

    row.appendChild(domainList);
  }

  return row;
}

// =============================================
//  Selection
// =============================================

function toggleSelectAll() {
  var checked = el.selectAll.checked;
  selectedProfiles = {};

  var cbs = document.querySelectorAll(".profile-head input[type=checkbox]");
  for (var i = 0; i < cbs.length; i++) {
    cbs[i].checked = checked;
    if (checked) selectedProfiles[cbs[i].dataset.key] = true;
  }

  updateSelectionInfo();
}

function updateSelectionInfo() {
  var selKeys = Object.keys(selectedProfiles);
  var count = selKeys.length;
  var totalCookies = 0;
  for (var i = 0; i < selKeys.length; i++) {
    var k = selKeys[i];
    if (cookieData[k]) totalCookies += cookieData[k].cookies.length;
  }

  el.selectInfo.textContent =
    count + " perfil(is) selecionado(s) (" + totalCookies + " cookies)";
  el.injectBtn.disabled = count === 0;

  var totalCbs = document.querySelectorAll(
    ".profile-head input[type=checkbox]"
  ).length;
  if (count === 0) {
    el.selectAll.checked = false;
    el.selectAll.indeterminate = false;
  } else if (count === totalCbs) {
    el.selectAll.checked = true;
    el.selectAll.indeterminate = false;
  } else {
    el.selectAll.checked = false;
    el.selectAll.indeterminate = true;
  }
}

// =============================================
//  Injection
// =============================================

async function doInject() {
  var selKeys = Object.keys(selectedProfiles);
  if (selKeys.length === 0) return;

  el.injectBtn.disabled = true;
  el.injectBtn.textContent = "Injetando...";
  el.progressWrap.style.display = "block";
  el.progressFill.style.width = "0%";
  el.progressText.textContent = "";
  hideInjectStatus();

  var total = 0;
  for (var i = 0; i < selKeys.length; i++) {
    if (cookieData[selKeys[i]]) total += cookieData[selKeys[i]].cookies.length;
  }

  if (total === 0) {
    el.injectBtn.textContent = "Injetar cookies selecionados";
    el.injectBtn.disabled = false;
    el.progressWrap.style.display = "none";
    showInjectStatus("info", "Nenhum cookie para injetar nos perfis selecionados.");
    return;
  }

  var done = 0;
  var ok = 0;
  var errors = 0;
  var errorDomains = [];

  for (var ki = 0; ki < selKeys.length; ki++) {
    var key = selKeys[ki];
    if (!cookieData[key]) continue;
    var cookies = cookieData[key].cookies;

    for (var ci = 0; ci < cookies.length; ci++) {
      var c = cookies[ci];
      try {
        // Cookies __Host-*: ChromeAPI exige domain omitido e path="/".
        // Backend ja envia sem domain, mas defendemos aqui tambem pra caso
        // de versao antiga do backend servir com domain.
        var setArgs = {
          url: c.url,
          name: c.name,
          value: c.value,
          path: c.path,
          secure: c.secure,
          httpOnly: c.httpOnly,
          sameSite: c.sameSite,
          expirationDate: c.expirationDate,
        };
        if (!c.name.startsWith("__Host-") && c.domain) {
          setArgs.domain = c.domain;
        }
        await chrome.cookies.set(setArgs);
        ok++;
      } catch (e) {
        errors++;
        console.warn(
          "Falha ao injetar cookie " + c.name + " em " + (c.domain || c.url) + ":",
          chrome.runtime.lastError ? chrome.runtime.lastError.message : e.message
        );
        var dom = (c.domain || "").replace(/^\./, "") || new URL(c.url).hostname;
        if (errorDomains.indexOf(dom) === -1 && errorDomains.length < 5) {
          errorDomains.push(dom);
        }
      }
      done++;

      if (done % 20 === 0 || done === total) {
        var pct = Math.round((done / total) * 100);
        el.progressFill.style.width = pct + "%";
        el.progressText.textContent =
          done + " / " + total + " (" + pct + "%)";
      }
    }
  }

  el.progressFill.style.width = "100%";
  el.progressText.textContent = done + " / " + total + " (100%)";

  el.injectBtn.textContent = "Injetar cookies selecionados";
  el.injectBtn.disabled = Object.keys(selectedProfiles).length === 0;

  if (errors === 0) {
    showInjectStatus(
      "success",
      ok +
        " cookies injetados com sucesso de " +
        selKeys.length +
        " perfil(is)."
    );
  } else {
    var msg = ok + " cookies injetados, " + errors + " falharam.";
    if (errorDomains.length > 0) {
      msg += " Dominios com erro: " + errorDomains.join(", ");
      if (errorDomains.length >= 5) msg += "...";
    }
    showInjectStatus(errors > ok ? "error" : "info", msg);
  }
}

function showInjectStatus(type, msg) {
  el.injectStatus.className = "status-msg " + type;
  el.injectStatus.textContent = msg;
}

function hideInjectStatus() {
  el.injectStatus.className = "status-msg";
  el.injectStatus.textContent = "";
}

// =============================================
//  Helpers
// =============================================

function esc(s) {
  var d = document.createElement("div");
  d.textContent = s || "";
  return d.innerHTML;
}
