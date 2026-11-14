document.addEventListener('DOMContentLoaded', function () {
    var cards = document.querySelectorAll('.anexo-card[data-obrigatorio="true"]');
    var contador = document.getElementById('contadorObrigatorios');
    var barra = document.getElementById('barraProgresso');
    var total = cards.length;

    function atualizarContador() {
        var satisfeitos = 0;
        cards.forEach(function (card) {
            var jaEnviado = card.dataset.satisfeito === 'true';
            var input = card.querySelector('input[type="file"]');
            var temSelecionado = input && input.files && input.files.length > 0;
            if (jaEnviado || temSelecionado) satisfeitos += 1;
        });
        contador.textContent = satisfeitos + ' de ' + total + ' anexados';
        barra.style.width = Math.round((satisfeitos / total) * 100) + '%';
    }

    document.querySelectorAll('.anexo-card input[type="file"]').forEach(function (input) {
        input.addEventListener('change', atualizarContador);
    });
});
