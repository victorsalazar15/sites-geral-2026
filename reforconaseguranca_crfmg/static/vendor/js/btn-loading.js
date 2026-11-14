/**
 * Plugin de loading para botões e formulários.
 * - Formulários com classe .js-submit-loading: ao enviar, o botão submit mostra "Aguarde..."
 * - Botões/links com classe .js-btn-loading: ao clicar, mostram "Aguarde..." até a navegação ou conclusão
 */
(function ($) {
    'use strict';

    $.fn.loading = function (disabled, text) {
        disabled = disabled !== false;
        var displayText = (text !== undefined && text !== '') ? text : '<i class="fa fa-spinner fa-spin"></i> Aguarde...';
        return this.each(function () {
            $(this).html(displayText).prop('disabled', disabled);
        });
    };

    $.fn.resetLoading = function (text) {
        text = text || 'Ok';
        return this.each(function () {
            $(this).html(text).prop('disabled', false);
        });
    };

    $.fn.retorno = function (type, title, text) {
        type = type || '';
        title = title || '';
        text = text || '';
        return this.each(function () {
            $(this).empty().html('<div class="alert alert-' + type + '"><b>' + title + '</b><br>' + text + '</div>');
        });
    };

    // Formulários: ao submeter, aplicar loading no botão de submit
    $(document).on('submit', '.js-submit-loading', function () {
        var $form = $(this);
        var btnSelector = $form.data('submit-btn') || 'button[type="submit"]';
        var $btn = $form.find(btnSelector).first();
        if (!$btn.length) return;
        if ($btn.prop('disabled')) return;
        var textoOriginal = $btn.html();
        $btn.data('texto-original', textoOriginal);
        $btn.loading(true, '<i class="fa fa-spinner fa-spin"></i> Aguarde...');
    });

    // Botões e links: ao clicar, mostrar loading (para navegação, download, etc.)
    $(document).on('click', '.js-btn-loading', function () {
        var $el = $(this);
        if ($el.prop('disabled')) return false;
        var textoOriginal = $el.html();
        $el.data('texto-original', textoOriginal);
        $el.loading(true, '<i class="fa fa-spinner fa-spin"></i> Aguarde...');
        // Deixa o link/button seguir (navegação ou submit); para botões type="button" que fazem AJAX, use resetLoading no callback
    });
})(jQuery);
