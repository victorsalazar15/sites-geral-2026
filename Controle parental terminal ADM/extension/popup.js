"use strict";

document.addEventListener("DOMContentLoaded", async () => {
  var dashUrl = chrome.runtime.getURL("dashboard.html");
  try {
    var tabs = await chrome.tabs.query({ url: dashUrl });
    if (tabs.length > 0) {
      await chrome.tabs.update(tabs[0].id, { active: true });
      await chrome.windows.update(tabs[0].windowId, { focused: true });
    } else {
      await chrome.tabs.create({ url: dashUrl });
    }
  } catch (_) {
    await chrome.tabs.create({ url: dashUrl });
  }
  window.close();
});
