    var ufNaturalidadeSalva = "";
    var naturalidadeSalva = "";

    new dgCidadesEstados({
        estado: document.getElementById('UFNaturalidade'),
        cidade: document.getElementById('Naturalidade'),
        estadoVal: ufNaturalidadeSalva,
        cidadeVal: naturalidadeSalva
    });

    $(function() {
        $('.select2-naturalidade, #IdentidadeOrgaoEmis').select2({
            width: '100%',
            language: {
                noResults: function() {
                    return 'Nenhum resultado encontrado';
                },
                searching: function() {
                    return 'Buscando...';
                }
            }
        });

        var $nacionalidade = $('#Nacionalidade');
        var $ufNaturalidade = $('#UFNaturalidade');
        var $naturalidadeBrasil = $('#Naturalidade');
        var $passaporte = $('#Passaporte');
        var $paisOrigem = $('#PaisOrigem');
        var $naturalidadeEstrangeira = $('#NaturalidadeEstrangeira');
        var $documentosBrasileiros = $('#Identidade, #IdentidadeDataEmis, #IdentidadeOrgaoEmis, #UFIdentidade');
        var $sexo = $('#Sexo');
        var $certificadoReservista = $('#CertificadoMilitar');
        var $telefonesContato = $('#Celular, #Telefone');
        var $form = $('#formInscricaoPfPasso01');
        var $senha = $('#Senha');
        var $senhaConfirmacao = $('#SenhaConfirmacao');
        var $boxAlterarSenha = $('#boxAlterarSenha');
        var $btnAlterarSenhaCadastrada = $('#btnAlterarSenhaCadastrada');
        var $btnManterSenhaCadastrada = $('#btnManterSenhaCadastrada');
        var senhaJaDefinida = false;
        var alterandoSenha = !senhaJaDefinida || !$boxAlterarSenha.hasClass('d-none');

        function valorCampo($campo) {
            return String($campo.val() || '').trim();
        }

        function aplicarMascaraTelefone(valor) {
            var numeros = String(valor || '').replace(/\D/g, '').slice(0, 11);

            if (numeros.length <= 10) {
                return numeros
                    .replace(/(\d{2})(\d)/, '($1) $2')
                    .replace(/(\d{4})(\d)/, '$1-$2');
            }

            return numeros
                .replace(/(\d{2})(\d)/, '($1) $2')
                .replace(/(\d{5})(\d)/, '$1-$2');
        }

        function aplicarMascaraData(valor) {
            var numeros = String(valor || '').replace(/\D/g, '').slice(0, 8);

            return numeros
                .replace(/(\d{2})(\d)/, '$1/$2')
                .replace(/(\d{2})(\d)/, '$1/$2');
        }

        function feedbackDestino($campo) {
            var $select2 = $campo.next('.select2-container');
            var $passwordField = $campo.closest('.inscricao-pf-password-field');

            if ($passwordField.length) {
                return $passwordField;
            }

            return $select2.length ? $select2 : $campo;
        }

        function aplicarEstado($campo, valido, mensagem, mostrarErro) {
            var $feedback = $campo.siblings('.invalid-feedback').first();

            if (!$feedback.length) {
                $feedback = $('<div class="invalid-feedback"></div>');
                feedbackDestino($campo).after($feedback);
            }

            if (!mostrarErro || valido) {
                $campo.removeClass('is-invalid');
                if ($feedback.text() === mensagem) {
                    $feedback.text('');
                }
                return true;
            }

            $campo.addClass('is-invalid');
            $feedback.text(mensagem);
            return false;
        }

        function validarObrigatorio($campo, mensagem, mostrarErro) {
            if ($campo.prop('disabled') || $campo.closest('.d-none').length) {
                aplicarEstado($campo, true, mensagem, mostrarErro);
                return true;
            }

            return aplicarEstado($campo, valorCampo($campo) !== '', mensagem, mostrarErro);
        }

        function validarDataMaxima($campo, mensagemObrigatoria, mensagemMaxima, mostrarErro) {
            if (!validarObrigatorio($campo, mensagemObrigatoria, mostrarErro)) {
                return false;
            }

            var max = $campo.attr('max');
            var valor = valorCampo($campo);
            var valido = !max || valor <= max;
            return aplicarEstado($campo, valido, mensagemMaxima, mostrarErro);
        }

        function validarNumerico($campo, mensagemObrigatoria, tamanhoMaximo, mostrarErro) {
            if (!validarObrigatorio($campo, mensagemObrigatoria, mostrarErro)) {
                return false;
            }

            var numeros = valorCampo($campo).replace(/\D/g, '');
            var valido = numeros.length <= tamanhoMaximo;
            return aplicarEstado($campo, valido, 'Informe no maximo ' + tamanhoMaximo + ' digitos.', mostrarErro);
        }

        function validarEmail($campo, mostrarErro) {
            if (!validarObrigatorio($campo, 'Informe o e-mail.', mostrarErro)) {
                return false;
            }

            return aplicarEstado($campo, /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(valorCampo($campo)), 'Informe um e-mail valido.', mostrarErro);
        }

        function validarTelefoneObrigatorio($campo, mensagemObrigatoria, mostrarErro) {
            if (!validarObrigatorio($campo, mensagemObrigatoria, mostrarErro)) {
                return false;
            }

            var numeros = valorCampo($campo).replace(/\D/g, '');
            return aplicarEstado($campo, numeros.length >= 10 && numeros.length <= 11, 'Informe um telefone valido.', mostrarErro);
        }

        function senhaAtendeRegras() {
            var senha = $senha.val() || '';
            var confirmacao = $senhaConfirmacao.val() || '';
            var regras = {
                length: senha.length >= 6,
                upper: /[A-Z]/.test(senha),
                lower: /[a-z]/.test(senha),
                number: /[0-9]/.test(senha),
                special: /[^A-Za-z0-9]/.test(senha),
                match: senha !== '' && senha === confirmacao
            };

            $('[data-password-rule]').each(function() {
                var regra = $(this).data('password-rule');
                $(this).toggleClass('is-ok', !!regras[regra]);
            });

            return regras.length && regras.upper && regras.lower && regras.number && regras.special;
        }

        function validarSenha(mostrarErro) {
            var senha = $senha.val() || '';
            var confirmacao = $senhaConfirmacao.val() || '';
            var deveValidarSenha = alterandoSenha || !senhaJaDefinida || senha !== '' || confirmacao !== '';
            var senhaValida = true;
            var confirmacaoValida = true;

            senhaAtendeRegras();

            if (deveValidarSenha) {
                senhaValida = aplicarEstado($senha, senhaAtendeRegras(), 'A senha deve atender todos os criterios de seguranca.', mostrarErro);
                confirmacaoValida = aplicarEstado($senhaConfirmacao, confirmacao !== '' && senha === confirmacao, 'A confirmacao deve ser igual a senha.', mostrarErro);
            } else {
                aplicarEstado($senha, true, '', mostrarErro);
                aplicarEstado($senhaConfirmacao, true, '', mostrarErro);
            }

            return senhaValida && confirmacaoValida;
        }

        function validarFormulario(mostrarErro) {
            var valido = true;
            var nacionalidade = $nacionalidade.val();
            var exigeNaturalidadeBrasil = nacionalidade === 'brasileira' || nacionalidade === 'naturalizado';
            var exigeEstrangeiro = nacionalidade === 'estrangeira';
            var exigePaisOrigem = nacionalidade === 'naturalizado' || exigeEstrangeiro;

            valido = validarObrigatorio($('#NomePF'), 'Informe o nome.', mostrarErro) && valido;
            valido = validarDataMaxima($('#DataNascimento'), 'Informe a data de nascimento.', 'A idade minima e de 16 anos.', mostrarErro) && valido;
            valido = validarObrigatorio($sexo, 'Selecione o sexo.', mostrarErro) && valido;
            valido = validarObrigatorio($nacionalidade, 'Selecione a nacionalidade.', mostrarErro) && valido;

            if (exigeNaturalidadeBrasil) {
                valido = validarObrigatorio($ufNaturalidade, 'Selecione a UF de naturalidade.', mostrarErro) && valido;
                valido = validarObrigatorio($naturalidadeBrasil, 'Informe a cidade de naturalidade.', mostrarErro) && valido;
            }

            if (exigePaisOrigem) {
                valido = validarObrigatorio($paisOrigem, 'Informe o pais de origem.', mostrarErro) && valido;
            }

            if (exigeEstrangeiro) {
                valido = validarObrigatorio($passaporte, 'Informe o passaporte.', mostrarErro) && valido;
                valido = validarObrigatorio($naturalidadeEstrangeira, 'Informe a cidade de naturalidade.', mostrarErro) && valido;
            } else {
                valido = validarObrigatorio($('#Identidade'), 'Informe o RG.', mostrarErro) && valido;
                valido = validarDataMaxima($('#IdentidadeDataEmis'), 'Informe a data de expedicao.', 'A data de expedicao nao pode ser futura.', mostrarErro) && valido;
                valido = validarObrigatorio($('#UFIdentidade'), 'Selecione a UF de expedicao.', mostrarErro) && valido;
                valido = validarObrigatorio($('#IdentidadeOrgaoEmis'), 'Selecione o orgao expedidor.', mostrarErro) && valido;
            }

            valido = validarObrigatorio($('#EstadoCivilCod'), 'Selecione o estado civil.', mostrarErro) && valido;
            valido = validarObrigatorio($('#SangueRH'), 'Selecione o grupo sanguineo e fator RH.', mostrarErro) && valido;

            if ($sexo.val() === 'M') {
                valido = validarObrigatorio($certificadoReservista, 'Informe o certificado reservista.', mostrarErro) && valido;
            } else {
                aplicarEstado($certificadoReservista, true, '', mostrarErro);
            }

            valido = validarNumerico($('#TituloEleitoral'), 'Informe o titulo eleitoral.', 14, mostrarErro) && valido;
            valido = validarNumerico($('#TituloEleitoralZona'), 'Informe a zona eleitoral.', 3, mostrarErro) && valido;
            valido = validarNumerico($('#TituloEleitoralSecao'), 'Informe a secao eleitoral.', 4, mostrarErro) && valido;
            valido = validarObrigatorio($('#UFTituloEleitoral'), 'Selecione a UF do titulo eleitoral.', mostrarErro) && valido;
            valido = validarObrigatorio($('#NomeMae'), 'Informe o nome da mae.', mostrarErro) && valido;
            valido = validarEmail($('#Email'), mostrarErro) && valido;
            valido = validarTelefoneObrigatorio($('#Celular'), 'Informe o celular.', mostrarErro) && valido;
            valido = validarSenha(mostrarErro) && valido;

            return valido;
        }

        function validarCampoAtual($campo, mostrarErro) {
            var id = $campo.attr('id');
            var nacionalidade = $nacionalidade.val();
            var exigeEstrangeiro = nacionalidade === 'estrangeira';
            var exigeNaturalidadeBrasil = nacionalidade === 'brasileira' || nacionalidade === 'naturalizado';
            var exigePaisOrigem = nacionalidade === 'naturalizado' || exigeEstrangeiro;

            switch (id) {
                case 'NomePF':
                    return validarObrigatorio($campo, 'Informe o nome.', mostrarErro);
                case 'DataNascimento':
                    return validarDataMaxima($campo, 'Informe a data de nascimento.', 'A idade minima e de 16 anos.', mostrarErro);
                case 'Sexo':
                    validarObrigatorio($campo, 'Selecione o sexo.', mostrarErro);
                    alternarCertificadoReservista();
                    return true;
                case 'Nacionalidade':
                    validarObrigatorio($campo, 'Selecione a nacionalidade.', mostrarErro);
                    alternarCamposNaturalidade();
                    return true;
                case 'UFNaturalidade':
                    return !exigeNaturalidadeBrasil || validarObrigatorio($campo, 'Selecione a UF de naturalidade.', mostrarErro);
                case 'Naturalidade':
                    return !exigeNaturalidadeBrasil || validarObrigatorio($campo, 'Informe a cidade de naturalidade.', mostrarErro);
                case 'Passaporte':
                    return !exigeEstrangeiro || validarObrigatorio($campo, 'Informe o passaporte.', mostrarErro);
                case 'PaisOrigem':
                    return !exigePaisOrigem || validarObrigatorio($campo, 'Informe o pais de origem.', mostrarErro);
                case 'NaturalidadeEstrangeira':
                    return !exigeEstrangeiro || validarObrigatorio($campo, 'Informe a cidade de naturalidade.', mostrarErro);
                case 'Identidade':
                    return exigeEstrangeiro || validarObrigatorio($campo, 'Informe o RG.', mostrarErro);
                case 'IdentidadeDataEmis':
                    return exigeEstrangeiro || validarDataMaxima($campo, 'Informe a data de expedicao.', 'A data de expedicao nao pode ser futura.', mostrarErro);
                case 'UFIdentidade':
                    return exigeEstrangeiro || validarObrigatorio($campo, 'Selecione a UF de expedicao.', mostrarErro);
                case 'IdentidadeOrgaoEmis':
                    return exigeEstrangeiro || validarObrigatorio($campo, 'Selecione o orgao expedidor.', mostrarErro);
                case 'EstadoCivilCod':
                    return validarObrigatorio($campo, 'Selecione o estado civil.', mostrarErro);
                case 'SangueRH':
                    return validarObrigatorio($campo, 'Selecione o grupo sanguineo e fator RH.', mostrarErro);
                case 'CertificadoMilitar':
                    return $sexo.val() !== 'M' || validarObrigatorio($campo, 'Informe o certificado reservista.', mostrarErro);
                case 'TituloEleitoral':
                    return validarNumerico($campo, 'Informe o titulo eleitoral.', 14, mostrarErro);
                case 'TituloEleitoralZona':
                    return validarNumerico($campo, 'Informe a zona eleitoral.', 3, mostrarErro);
                case 'TituloEleitoralSecao':
                    return validarNumerico($campo, 'Informe a secao eleitoral.', 4, mostrarErro);
                case 'UFTituloEleitoral':
                    return validarObrigatorio($campo, 'Selecione a UF do titulo eleitoral.', mostrarErro);
                case 'NomeMae':
                    return validarObrigatorio($campo, 'Informe o nome da mae.', mostrarErro);
                case 'Email':
                    return validarEmail($campo, mostrarErro);
                case 'Celular':
                    return validarTelefoneObrigatorio($campo, 'Informe o celular.', mostrarErro);
                case 'Senha':
                case 'SenhaConfirmacao':
                    return validarSenha(mostrarErro);
                default:
                    return true;
            }
        }

        function avisarFormularioInvalido() {
            var titulo = 'Revise o formulario';
            var texto = 'Alguns campos precisam ser corrigidos antes de continuar. Verifique os campos destacados em vermelho.';

            if (typeof showToast === 'function') {
                showToast(titulo, texto, 'danger');
                return;
            }

            if (typeof Swal !== 'undefined') {
                Swal.fire({
                    title: titulo,
                    text: texto,
                    icon: 'error',
                    confirmButtonText: 'Ok'
                });
            }
        }

        function alternarCamposNaturalidade() {
            var nacionalidade = $nacionalidade.val();
            var exibeNaturalidadeBrasil = nacionalidade === 'brasileira' || nacionalidade === 'naturalizado';
            var exibeNaturalizado = nacionalidade === 'naturalizado';
            var exibeEstrangeiro = nacionalidade === 'estrangeira';

            $('#campoUFNaturalidade, #campoNaturalidadeBrasil').toggleClass('d-none', !exibeNaturalidadeBrasil);
            $('#campoPassaporte, #campoNaturalidadeEstrangeira').toggleClass('d-none', !exibeEstrangeiro);
            $('#campoPaisOrigem').toggleClass('d-none', !(exibeNaturalizado || exibeEstrangeiro));

            $ufNaturalidade.prop('disabled', !exibeNaturalidadeBrasil);
            $naturalidadeBrasil.prop('disabled', !exibeNaturalidadeBrasil);
            $passaporte.prop('disabled', !exibeEstrangeiro);
            $paisOrigem.prop('disabled', !(exibeNaturalizado || exibeEstrangeiro));
            $naturalidadeEstrangeira.prop('disabled', !exibeEstrangeiro);
            $documentosBrasileiros.prop('required', !exibeEstrangeiro);
            $('.req-documento-brasileiro').toggleClass('d-none', exibeEstrangeiro);

            $ufNaturalidade.trigger('change.select2');
            $naturalidadeBrasil.trigger('change.select2');
            validarFormulario(false);
        }

        function selecionarNaturalidadeSalva() {
            if (!naturalidadeSalva || !$naturalidadeBrasil.length) {
                return;
            }

            if (!$naturalidadeBrasil.find('option').filter(function() {
                return this.value === naturalidadeSalva;
            }).length) {
                $naturalidadeBrasil.append(new Option(naturalidadeSalva, naturalidadeSalva, true, true));
            }

            $naturalidadeBrasil.val(naturalidadeSalva);
            $naturalidadeBrasil.trigger('change.select2');
        }

        $nacionalidade.on('change', alternarCamposNaturalidade);
        alternarCamposNaturalidade();

        if (ufNaturalidadeSalva) {
            $ufNaturalidade.val(ufNaturalidadeSalva);
            $ufNaturalidade.trigger('change');
        }

        selecionarNaturalidadeSalva();

        function alternarCertificadoReservista() {
            var exigeCertificadoReservista = $sexo.val() === 'M';

            $certificadoReservista.prop('required', exigeCertificadoReservista);
            $('.req-certificado-reservista').toggleClass('d-none', !exigeCertificadoReservista);
            validarFormulario(false);
        }

        $sexo.on('change', alternarCertificadoReservista);
        alternarCertificadoReservista();

        $telefonesContato.on('input', function() {
            this.value = aplicarMascaraTelefone(this.value);
        }).each(function() {
            this.value = aplicarMascaraTelefone(this.value);
        });

        $('#DataNascimento, #IdentidadeDataEmis').on('input', function() {
            this.value = aplicarMascaraData(this.value);
        });

        $form.on('input change blur', 'input, select', function() {
            validarCampoAtual($(this), true);
        });

        $senha.add($senhaConfirmacao).on('input', function() {
            validarSenha(true);
        });

        $btnAlterarSenhaCadastrada.on('click', function() {
            alterandoSenha = true;
            $boxAlterarSenha.removeClass('d-none');
            $(this).addClass('d-none');
            $senha.trigger('focus');
            validarSenha(false);
        });

        $btnManterSenhaCadastrada.on('click', function() {
            alterandoSenha = false;
            $senha.val('').removeClass('is-invalid');
            $senhaConfirmacao.val('').removeClass('is-invalid');
            $senha.attr('type', 'password');
            $senhaConfirmacao.attr('type', 'password');
            $('[data-password-rule]').removeClass('is-ok');
            $('[data-password-toggle]').attr('title', 'Mostrar senha').attr('aria-label', 'Mostrar senha');
            $('[data-password-toggle] i').removeClass('fa-eye-slash').addClass('fa-eye');
            $boxAlterarSenha.addClass('d-none');
            $btnAlterarSenhaCadastrada.removeClass('d-none').trigger('focus');
        });

        $('[data-password-toggle]').on('click', function() {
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

        $form.on('submit', function(event) {
            if (!validarFormulario(true)) {
                event.preventDefault();
                avisarFormularioInvalido();
                $form.find('.is-invalid:visible').first().trigger('focus');
            }
        });
    });