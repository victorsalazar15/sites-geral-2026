document.addEventListener('DOMContentLoaded', function () {
    var form = document.getElementById('formAgendamento');

    // dados injetados pelo servidor via data-* (nao via <script> inline --
    // o CSP do site bloqueia script-src que nao seja 'self')
    var LOCAIS = JSON.parse(form.dataset.locais);
    var SERVICOS = JSON.parse(form.dataset.servicos);
    var URL_DIAS = form.dataset.urlDias;
    var URL_HORARIOS = form.dataset.urlHorarios;

    var passoAtual = 1;
    var hojeIso = form.dataset.hoje;
    var hoje = new Date(hojeIso + 'T00:00:00');
    var mesAtual = hoje.getMonth() + 1;
    var anoAtual = hoje.getFullYear();

    var campoLocal = document.getElementById('campoLocal');
    var campoServico = document.getElementById('campoServico');
    var campoData = document.getElementById('campoData');
    var campoHorario = document.getElementById('campoHorario');
    var btnConfirmar = document.getElementById('btnConfirmarAgendamento');

    var NOMES_MESES = [
        'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
        'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
    ];
    var NOMES_DIAS_SEMANA = [
        'domingo', 'segunda-feira', 'terça-feira', 'quarta-feira',
        'quinta-feira', 'sexta-feira', 'sábado',
    ];

    function localPorCodigo(codigo) {
        return LOCAIS.find(function (item) { return item.codigo === codigo; });
    }

    function servicoPorCodigo(codigo) {
        return SERVICOS.find(function (item) { return item.codigo === codigo; });
    }

    function mostrarPasso(numero) {
        document.querySelectorAll('.agendamento-step').forEach(function (secao) {
            secao.classList.toggle('d-none', secao.dataset.step !== String(numero));
        });
        document.querySelectorAll('[data-stepper]').forEach(function (item) {
            var passo = parseInt(item.dataset.stepper, 10);
            item.classList.toggle('is-active', passo === numero);
            item.classList.toggle('is-done', passo < numero);
        });
        document.querySelectorAll('.agendamento-stepper__linha').forEach(function (linha, indice) {
            linha.classList.toggle('is-done', indice + 1 < numero);
        });
        passoAtual = numero;
        window.scrollTo({ top: 0, behavior: 'smooth' });
        if (numero === 4) {
            carregarMes();
        }
    }

    function validarPasso1() {
        var nome = document.getElementById('nome');
        var email = document.getElementById('email');
        var ok = true;
        if (!nome.value.trim()) {
            nome.classList.add('is-invalid');
            ok = false;
        } else {
            nome.classList.remove('is-invalid');
        }
        if (!email.value.trim() || email.value.indexOf('@') === -1) {
            email.classList.add('is-invalid');
            ok = false;
        } else {
            email.classList.remove('is-invalid');
        }
        return ok;
    }

    document.querySelectorAll('.agendamento-btn-proximo').forEach(function (botao) {
        botao.addEventListener('click', function () {
            if (passoAtual === 1 && !validarPasso1()) return;
            if (passoAtual === 2 && !campoLocal.value) return;
            if (passoAtual === 3 && !campoServico.value) return;
            mostrarPasso(parseInt(botao.dataset.proximo, 10));
        });
    });

    document.querySelectorAll('.agendamento-btn-voltar').forEach(function (botao) {
        botao.addEventListener('click', function () {
            mostrarPasso(parseInt(botao.dataset.anterior, 10));
        });
    });

    document.querySelectorAll('[data-local-opcao]').forEach(function (opcao) {
        opcao.addEventListener('click', function () {
            document.querySelectorAll('[data-local-opcao]').forEach(function (o) { o.classList.remove('is-selected'); });
            opcao.classList.add('is-selected');
            campoLocal.value = opcao.dataset.localOpcao;
            campoData.value = '';
            campoHorario.value = '';
            btnConfirmar.disabled = true;

            var local = localPorCodigo(campoLocal.value);
            document.getElementById('resumoLocalNome').textContent = local.nome;
            document.getElementById('resumoLocalEndereco').textContent = local.endereco;
            document.getElementById('guichesTexto').textContent = 'Guichês neste local: ' + local.guiches.join(', ');
        });
    });

    document.querySelectorAll('[data-servico-opcao]').forEach(function (opcao) {
        opcao.addEventListener('click', function () {
            document.querySelectorAll('[data-servico-opcao]').forEach(function (o) { o.classList.remove('is-selected'); });
            opcao.classList.add('is-selected');
            campoServico.value = opcao.dataset.servicoOpcao;

            var servico = servicoPorCodigo(campoServico.value);
            var avisoBox = document.getElementById('avisoServico');
            if (servico && servico.aviso) {
                document.getElementById('avisoServicoTexto').textContent = servico.aviso;
                avisoBox.classList.remove('d-none');
            } else {
                avisoBox.classList.add('d-none');
            }
        });
    });

    function carregarMes() {
        document.getElementById('mesAtualLabel').textContent = NOMES_MESES[mesAtual - 1] + ' ' + anoAtual;
        var url = URL_DIAS + '?local=' + encodeURIComponent(campoLocal.value) + '&ano=' + anoAtual + '&mes=' + mesAtual;
        fetch(url)
            .then(function (resp) { return resp.json(); })
            .then(function (resposta) {
                if (resposta.ok) renderizarCalendario(resposta.dias);
            });
    }

    function renderizarCalendario(statusPorDia) {
        var container = document.getElementById('calendarioDias');
        container.innerHTML = '';

        var primeiroDia = new Date(anoAtual, mesAtual - 1, 1);
        for (var i = 0; i < primeiroDia.getDay(); i++) {
            var vazio = document.createElement('div');
            vazio.className = 'agendamento-dia agendamento-dia--vazio';
            container.appendChild(vazio);
        }

        Object.keys(statusPorDia).sort().forEach(function (dataIso) {
            var status = statusPorDia[dataIso];
            var dia = parseInt(dataIso.slice(-2), 10);
            var celula = document.createElement('div');
            celula.className = 'agendamento-dia';

            var numero = document.createElement('span');
            numero.textContent = String(dia);
            celula.appendChild(numero);

            if (status === 'disponivel' || status === 'lotado') {
                var ponto = document.createElement('span');
                ponto.className = 'agendamento-dia__ponto ' + (
                    status === 'disponivel' ? 'agendamento-dia__ponto--disponivel' : 'agendamento-dia__ponto--lotado'
                );
                celula.appendChild(ponto);
            }

            if (status === 'disponivel') celula.classList.add('agendamento-dia--disponivel');
            if (status === 'lotado') celula.classList.add('agendamento-dia--lotado');
            if (dataIso === hojeIso) celula.classList.add('agendamento-dia--hoje');
            if (dataIso === campoData.value) celula.classList.add('agendamento-dia--selecionado');

            if (status === 'disponivel' || status === 'lotado') {
                celula.addEventListener('click', function (evento) {
                    selecionarData(dataIso, status, evento.currentTarget);
                });
            }
            container.appendChild(celula);
        });
    }

    function formatarDataPorExtenso(dataIso) {
        var data = new Date(dataIso + 'T00:00:00');
        var diaSemana = NOMES_DIAS_SEMANA[data.getDay()];
        var dia = data.getDate();
        var mes = NOMES_MESES[data.getMonth()].toLowerCase();
        var ano = data.getFullYear();
        return diaSemana + ', ' + dia + ' de ' + mes + ' de ' + ano;
    }

    function selecionarData(dataIso, status, elemento) {
        campoData.value = dataIso;
        campoHorario.value = '';
        btnConfirmar.disabled = true;
        document.querySelectorAll('.agendamento-dia').forEach(function (c) { c.classList.remove('agendamento-dia--selecionado'); });
        elemento.classList.add('agendamento-dia--selecionado');

        document.getElementById('dataEscolhidaLabel').textContent = formatarDataPorExtenso(dataIso);

        var listaHorarios = document.getElementById('listaHorarios');
        if (status !== 'disponivel') {
            listaHorarios.innerHTML = '<p class="text-muted small mb-0">Nenhum horário disponível nesta data.</p>';
            return;
        }

        listaHorarios.innerHTML = '<p class="text-muted small mb-0">Carregando horários...</p>';
        var url = URL_HORARIOS + '?local=' + encodeURIComponent(campoLocal.value) + '&data=' + dataIso;
        fetch(url)
            .then(function (resp) { return resp.json(); })
            .then(function (resposta) {
                if (!resposta.ok || !resposta.horarios.length) {
                    listaHorarios.innerHTML = '<p class="text-muted small mb-0">Nenhum horário disponível nesta data.</p>';
                    return;
                }
                var grade = document.createElement('div');
                grade.className = 'agendamento-horarios__grade';
                resposta.horarios.forEach(function (item) {
                    var botao = document.createElement('button');
                    botao.type = 'button';
                    botao.className = 'agendamento-horario-btn';
                    botao.innerHTML = item.horario + ' <span class="agendamento-horario-btn__guiche">· ' + item.guiche + '</span>';
                    botao.addEventListener('click', function () {
                        grade.querySelectorAll('.agendamento-horario-btn').forEach(function (b) { b.classList.remove('is-selected'); });
                        botao.classList.add('is-selected');
                        campoHorario.value = item.horario;
                        btnConfirmar.disabled = false;
                    });
                    grade.appendChild(botao);
                });
                listaHorarios.innerHTML = '';
                listaHorarios.appendChild(grade);
            });
    }

    document.getElementById('mesAnterior').addEventListener('click', function () {
        mesAtual -= 1;
        if (mesAtual < 1) { mesAtual = 12; anoAtual -= 1; }
        carregarMes();
    });
    document.getElementById('mesProximo').addEventListener('click', function () {
        mesAtual += 1;
        if (mesAtual > 12) { mesAtual = 1; anoAtual += 1; }
        carregarMes();
    });
});
