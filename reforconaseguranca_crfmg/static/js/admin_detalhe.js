document.querySelectorAll('.andamento-editar-btn').forEach(function (botao) {
    botao.addEventListener('click', function () {
        var id = botao.dataset.target;
        document.getElementById('view-' + id).classList.add('d-none');
        document.getElementById('edit-' + id).classList.remove('d-none');
    });
});
document.querySelectorAll('.andamento-cancelar-edicao').forEach(function (botao) {
    botao.addEventListener('click', function () {
        var id = botao.dataset.target;
        document.getElementById('edit-' + id).classList.add('d-none');
        document.getElementById('view-' + id).classList.remove('d-none');
    });
});
