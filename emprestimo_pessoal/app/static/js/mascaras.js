/* Mascaras de digitacao e alternador de visibilidade de senha.
   Aplica-se por atributo data-mascara, sem precisar de codigo por tela:

     <input data-mascara="cpf">
     <input data-mascara="telefone">
     <input data-mascara="data">
     <input data-mascara="moeda">
     <input data-mascara="cep">
     <input data-mascara="agencia">

   Para a senha, envolva o campo em .campo-senha e o olho aparece sozinho.   */
(function () {
    "use strict";

    function digitos(valor) {
        return (valor || "").replace(/\D/g, "");
    }

    var formatadores = {
        cpf: function (v) {
            v = digitos(v).slice(0, 11);
            if (v.length > 9) return v.replace(/(\d{3})(\d{3})(\d{3})(\d{1,2})/, "$1.$2.$3-$4");
            if (v.length > 6) return v.replace(/(\d{3})(\d{3})(\d{1,3})/, "$1.$2.$3");
            if (v.length > 3) return v.replace(/(\d{3})(\d{1,3})/, "$1.$2");
            return v;
        },
        telefone: function (v) {
            v = digitos(v).slice(0, 11);
            if (v.length > 10) return v.replace(/(\d{2})(\d{5})(\d{1,4})/, "($1) $2-$3");
            if (v.length > 6) return v.replace(/(\d{2})(\d{4})(\d{1,4})/, "($1) $2-$3");
            if (v.length > 2) return v.replace(/(\d{2})(\d{1,5})/, "($1) $2");
            if (v.length > 0) return "(" + v;
            return v;
        },
        data: function (v) {
            v = digitos(v).slice(0, 8);
            if (v.length > 4) return v.replace(/(\d{2})(\d{2})(\d{1,4})/, "$1/$2/$3");
            if (v.length > 2) return v.replace(/(\d{2})(\d{1,2})/, "$1/$2");
            return v;
        },
        cep: function (v) {
            v = digitos(v).slice(0, 8);
            if (v.length > 5) return v.replace(/(\d{5})(\d{1,3})/, "$1-$2");
            return v;
        },
        agencia: function (v) {
            return digitos(v).slice(0, 6);
        },
        moeda: function (v) {
            var n = digitos(v);
            if (!n) return "";
            n = n.replace(/^0+/, "") || "0";
            while (n.length < 3) n = "0" + n;
            var centavos = n.slice(-2);
            var inteiros = n.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
            return inteiros + "," + centavos;
        }
    };

    function aplicar(campo) {
        var tipo = campo.dataset.mascara;
        var formatar = formatadores[tipo];
        if (!formatar) return;
        // Evita registrar o listener duas vezes quando a tela reaplica as mascaras.
        if (campo.dataset.mascaraPronta === tipo) return;
        campo.dataset.mascaraPronta = tipo;

        campo.setAttribute("inputmode", tipo === "moeda" || tipo === "data" ? "numeric" : "numeric");
        if (tipo === "cpf") campo.setAttribute("placeholder", campo.placeholder || "000.000.000-00");
        if (tipo === "data") campo.setAttribute("placeholder", campo.placeholder || "dd/mm/aaaa");
        if (tipo === "telefone") campo.setAttribute("placeholder", campo.placeholder || "(00) 00000-0000");

        function formatarCampo() {
            var antes = campo.value;
            var depois = formatar(antes);
            if (antes !== depois) {
                var noFim = campo.selectionStart === antes.length;
                campo.value = depois;
                if (noFim) campo.setSelectionRange(depois.length, depois.length);
            }
        }

        campo.addEventListener("input", formatarCampo);
        campo.addEventListener("blur", formatarCampo);
        if (campo.value) formatarCampo();
    }

    var OLHO_ABERTO =
        '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" ' +
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
        '<path d="M1.5 12S5 5.5 12 5.5 22.5 12 22.5 12 19 18.5 12 18.5 1.5 12 1.5 12z"/>' +
        '<circle cx="12" cy="12" r="3.2"/></svg>';

    var OLHO_FECHADO =
        '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" ' +
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
        '<path d="M3 3l18 18"/>' +
        '<path d="M10.6 6.1A9.8 9.8 0 0112 6c7 0 10.5 6 10.5 6a18 18 0 01-3.6 4.2"/>' +
        '<path d="M6.8 7.8A18 18 0 001.5 12S5 18 12 18a9.9 9.9 0 004-.8"/>' +
        '<path d="M9.8 9.9a3.2 3.2 0 004.4 4.4"/></svg>';

    function montarOlho(campo) {
        if (campo.dataset.olhoPronto) return;
        campo.dataset.olhoPronto = "1";

        var caixa = campo.closest(".campo-senha");
        if (!caixa) return;

        var botao = document.createElement("button");
        botao.type = "button";
        botao.className = "olho-senha";
        botao.innerHTML = OLHO_ABERTO;
        botao.setAttribute("aria-label", "Mostrar senha");
        botao.title = "Mostrar senha";

        botao.addEventListener("click", function () {
            var mostrando = campo.type === "text";
            campo.type = mostrando ? "password" : "text";
            botao.innerHTML = mostrando ? OLHO_ABERTO : OLHO_FECHADO;
            var texto = mostrando ? "Mostrar senha" : "Ocultar senha";
            botao.setAttribute("aria-label", texto);
            botao.title = texto;
            campo.focus();
        });

        caixa.appendChild(botao);
    }

    function iniciar() {
        document.querySelectorAll("[data-mascara]").forEach(aplicar);
        document.querySelectorAll('.campo-senha input[type="password"]').forEach(montarOlho);
    }

    // Telas que trocam campos por script chamam isto para reaplicar as mascaras.
    window.aplicarMascaras = iniciar;

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciar);
    } else {
        iniciar();
    }
})();
