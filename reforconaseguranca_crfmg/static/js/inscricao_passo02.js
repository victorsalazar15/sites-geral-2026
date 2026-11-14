$(function () {
    var $form = $('#formInscricaoPfPasso02');
    var ufSalva = $form.data('uf-salva') || 'MG';
    var cidadeSalva = $form.data('cidade-salva') || '';

    new dgCidadesEstados({
        estado: document.getElementById('uf'),
        cidade: document.getElementById('cidade'),
        estadoVal: ufSalva,
        cidadeVal: cidadeSalva
    });

    $('.select2-endereco').select2({
        width: '100%',
        language: {
            noResults: function () { return 'Nenhum resultado encontrado'; },
            searching: function () { return 'Buscando...'; }
        }
    });

    var $cep = $('#cep');
    var $uf = $('#uf');
    var $cidade = $('#cidade');
    var $logradouro = $('#logradouro');
    var $bairro = $('#bairro');
    var cepUrlBase = $form.data('cep-url');
    var ultimoCepBuscado = '';

    function selecionaCidade(nomeCidade) {
        if (!nomeCidade) {
            return;
        }
        if (!$cidade.find('option').filter(function () { return this.value === nomeCidade; }).length) {
            $cidade.append(new Option(nomeCidade, nomeCidade, true, true));
        }
        $cidade.val(nomeCidade);
        $cidade.trigger('change.select2');
    }

    $cep.on('input', function () {
        var numeros = String(this.value || '').replace(/\D/g, '').slice(0, 8);
        this.value = numeros.replace(/(\d{5})(\d)/, '$1-$2');

        if (numeros.length !== 8 || numeros === ultimoCepBuscado) {
            return;
        }
        ultimoCepBuscado = numeros;

        $.getJSON(cepUrlBase.replace('000000000', numeros))
            .done(function (dados) {
                if (!dados || !dados.ok) {
                    return;
                }
                if (dados.logradouro && !valorCampo($logradouro)) {
                    $logradouro.val(dados.logradouro);
                }
                if (dados.bairro && !valorCampo($bairro)) {
                    $bairro.val(dados.bairro);
                }
                if (dados.uf) {
                    $uf.val(dados.uf);
                    $uf[0].dispatchEvent(new Event('change'));
                }
                selecionaCidade(dados.cidade);
            })
            .fail(function () {
                if (typeof showToast === 'function') {
                    showToast('CEP não encontrado', 'Confira o CEP ou preencha o endereço manualmente.', 'warning');
                }
            });
    });

    function valorCampo($campo) {
        return String($campo.val() || '').trim();
    }
});
