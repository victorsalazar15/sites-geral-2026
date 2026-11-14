/* Simulador da landing page. Usa a mesma formula Price do servidor:
   PMT = PV * i * (1+i)^n / ((1+i)^n - 1)                              */
(function () {
    "use strict";

    var sliderValor = document.getElementById("sim-valor");
    var sliderParcelas = document.getElementById("sim-parcelas");
    if (!sliderValor || !sliderParcelas) {
        return;
    }

    var taxa = parseFloat(sliderValor.dataset.taxa) / 100;
    var saidaValor = document.getElementById("saida-valor");
    var saidaParcelas = document.getElementById("saida-parcelas");
    var saidaPrestacao = document.getElementById("saida-prestacao");
    var saidaTotal = document.getElementById("saida-total");
    var saidaJuros = document.getElementById("saida-juros");
    var logado = sliderValor.dataset.logado === "1";
    var botoes = [
        document.getElementById("btn-continuar"),
        document.getElementById("btn-criar-conta")
    ].filter(Boolean);

    function moeda(numero) {
        return numero.toLocaleString("pt-BR", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
    }

    function prestacaoPrice(principal, juros, meses) {
        if (juros === 0) {
            return principal / meses;
        }
        var fator = Math.pow(1 + juros, meses);
        return (principal * juros * fator) / (fator - 1);
    }

    function atualizar() {
        var principal = parseInt(sliderValor.value, 10);
        var meses = parseInt(sliderParcelas.value, 10);
        var prestacao = prestacaoPrice(principal, taxa, meses);
        var total = prestacao * meses;

        saidaValor.textContent = "R$ " + moeda(principal);
        saidaParcelas.textContent = meses + "x";
        saidaPrestacao.textContent = "R$ " + moeda(prestacao);
        saidaTotal.textContent = "R$ " + moeda(total);
        saidaJuros.textContent = "R$ " + moeda(total - principal);

        // Leva a simulacao adiante: o formulario de proposta ja abre preenchido.
        var solicitar = "/conta/solicitar?valor=" + principal + "&parcelas=" + meses;
        var destino = logado
            ? solicitar
            : "/conta/criar?proximo=" + encodeURIComponent(solicitar);

        botoes.forEach(function (botao) {
            botao.setAttribute("href", destino);
        });
    }

    sliderValor.addEventListener("input", atualizar);
    sliderParcelas.addEventListener("input", atualizar);
    atualizar();
})();
