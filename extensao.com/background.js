const API_URL = "https://seudominio.com/api/redirects.json";

const TEMPO_ATUALIZACAO_MINUTOS = 5;

async function atualizarRegras() {
  try {
    console.log("Consultando API de redirecionamentos...");

    const response = await fetch(API_URL, {
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error(`Erro ao consultar API: ${response.status}`);
    }

    const redirects = await response.json();

    if (!Array.isArray(redirects)) {
      throw new Error("A resposta da API precisa ser uma lista JSON.");
    }

    const regras = [];

    redirects.forEach((item, index) => {
      if (!item.from || !item.to || item.active === false) {
        return;
      }

      const id = index + 1;

      regras.push({
        id,
        priority: item.priority || 1,
        action: {
          type: "redirect",
          redirect: {
            url: item.to
          }
        },
        condition: {
          urlFilter: converterUrlParaFiltro(item.from),
          resourceTypes: ["main_frame"]
        }
      });
    });

    const regrasAntigas = await chrome.declarativeNetRequest.getDynamicRules();
    const idsAntigos = regrasAntigas.map(rule => rule.id);

    await chrome.declarativeNetRequest.updateDynamicRules({
      removeRuleIds: idsAntigos,
      addRules: regras
    });

    await chrome.storage.local.set({
      ultimaAtualizacao: new Date().toISOString(),
      totalRegras: regras.length,
      ultimoErro: null
    });

    console.log(`Regras atualizadas com sucesso. Total: ${regras.length}`);
  } catch (error) {
    console.error("Erro ao atualizar regras:", error);

    await chrome.storage.local.set({
      ultimoErro: String(error),
      ultimaTentativa: new Date().toISOString()
    });
  }
}

function converterUrlParaFiltro(url) {
  const parsed = new URL(url);

  let filtro = `||${parsed.hostname}`;

  if (parsed.pathname && parsed.pathname !== "/") {
    filtro += parsed.pathname;
  } else {
    filtro += "/";
  }

  return filtro;
}

chrome.runtime.onInstalled.addListener(() => {
  atualizarRegras();

  chrome.alarms.create("atualizarRegras", {
    periodInMinutes: TEMPO_ATUALIZACAO_MINUTOS
  });
});

chrome.runtime.onStartup.addListener(() => {
  atualizarRegras();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "atualizarRegras") {
    atualizarRegras();
  }
});