$('[data-password-toggle]').on('click', function () {
    var $botao = $(this);
    var $campo = $('#' + $botao.data('password-toggle'));
    var estaVisivel = $campo.attr('type') === 'text';
    var novoTipo = estaVisivel ? 'password' : 'text';
    var novoTitulo = estaVisivel ? 'Mostrar senha' : 'Ocultar senha';
    var novoIcone = estaVisivel ? 'fa-eye' : 'fa-eye-slash';

    $campo.attr('type', novoTipo);
    $botao.attr('title', novoTitulo).attr('aria-label', novoTitulo);
    $botao.find('i').removeClass('fa-eye fa-eye-slash').addClass(novoIcone);
});
