$(function () {
    var $form = $('#formInscricaoPfPasso04');
    var ufSalva = $form.data('uf-salva') || 'MG';
    var cidadeSalva = $form.data('cidade-salva') || '';

    new dgCidadesEstados({
        estado: document.getElementById('uf_instituicao'),
        cidade: document.getElementById('cidade_instituicao'),
        estadoVal: ufSalva,
        cidadeVal: cidadeSalva
    });

    $('.select2-instituicao').select2({
        width: '100%',
        language: {
            noResults: function () { return 'Nenhum resultado encontrado'; },
            searching: function () { return 'Buscando...'; }
        }
    });

    $('#data_colacao_grau').on('input', function () {
        var numeros = String(this.value || '').replace(/\D/g, '').slice(0, 8);
        this.value = numeros
            .replace(/(\d{2})(\d)/, '$1/$2')
            .replace(/(\d{2})(\d)/, '$1/$2');
    });
});
