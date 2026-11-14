document.querySelectorAll('.inscricao-pf-tipo-card input[type="radio"]').forEach(function (radio) {
    function atualizar() {
        document.querySelectorAll('.inscricao-pf-tipo-card').forEach(function (card) {
            card.classList.toggle('is-checked', card.querySelector('input').checked);
        });
    }
    radio.addEventListener('change', atualizar);
    if (radio.checked) atualizar();
});
