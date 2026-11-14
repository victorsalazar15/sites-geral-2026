// Atualizacao automatica da tela de consulta.
// A cada intervalo consulta a API; se o estado mudou no painel admin,
// recarrega a pagina para refletir o novo progresso/status sem acao do usuario.
(function () {
  "use strict";

  var raiz = document.querySelector(".pagina-acomp");
  if (!raiz) return;

  var protocolo = raiz.getAttribute("data-protocolo");
  var atualizado = raiz.getAttribute("data-atualizado") || "";
  if (!protocolo) return;

  var INTERVALO = 5000; // 5s

  function verificar() {
    fetch("/api/solicitacao/" + encodeURIComponent(protocolo), { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("falha");
        return r.json();
      })
      .then(function (d) {
        if (d && d.atualizado_em && d.atualizado_em !== atualizado) {
          location.reload();
        }
      })
      .catch(function () { /* silencioso: tenta de novo no proximo ciclo */ });
  }

  setInterval(verificar, INTERVALO);
})();
