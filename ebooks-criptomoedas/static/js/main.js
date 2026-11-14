// Interacoes do site: menu mobile e realce do link ativo.
(function () {
  "use strict";

  var toggle = document.getElementById("navToggle");
  var nav = document.getElementById("siteNav");

  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.classList.toggle("open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });

    // Fecha o menu ao clicar em um link (mobile).
    nav.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("click", function () {
        nav.classList.remove("open");
        toggle.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      });
    });
  }

  // Marca o link de navegacao correspondente a pagina atual.
  var path = window.location.pathname;
  if (nav) {
    nav.querySelectorAll("a").forEach(function (a) {
      var href = a.getAttribute("href");
      if (href === path || (path === "/" && href === "/")) {
        a.style.color = "var(--text)";
      }
    });
  }

  // Conversao do Google Ads no clique de qualquer botao de WhatsApp.
  // So dispara se o gtag estiver carregado e a conversao configurada no .env.
  function fireConversion(which) {
    var conv = window.SITE_CONV || {};
    var sendTo = conv[which];
    if (typeof window.gtag === "function" && sendTo) {
      window.gtag("event", "conversion", { send_to: sendTo });
    }
  }
  var waLinks = document.querySelectorAll(
    'a[href*="wa.me"], a[href*="api.whatsapp.com"], a[href*="whatsapp://"]'
  );
  waLinks.forEach(function (a) {
    a.addEventListener("click", function () { fireConversion("whatsapp"); });
  });

  // Lazy-load de videos do YouTube: so carrega o player quando a pessoa clica.
  // Isso mantem a home leve mesmo com varios videos.
  function activateVideo(card) {
    var id = card.getAttribute("data-yt");
    if (!id || card.querySelector("iframe")) return;
    var title = card.getAttribute("data-title") || "Video";
    var iframe = document.createElement("iframe");
    // youtube-nocookie: nao planta cookie ate o visitante dar play.
    iframe.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(id) +
                 "?autoplay=1&rel=0";
    iframe.title = title;
    iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; " +
                   "gyroscope; picture-in-picture; web-share";
    iframe.referrerPolicy = "strict-origin-when-cross-origin";
    iframe.allowFullscreen = true;
    card.innerHTML = "";
    card.appendChild(iframe);
  }
  document.querySelectorAll(".video-card").forEach(function (card) {
    card.addEventListener("click", function () { activateVideo(card); });
    card.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); activateVideo(card); }
    });
  });
})();
