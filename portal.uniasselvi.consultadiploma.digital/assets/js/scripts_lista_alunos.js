document.addEventListener("DOMContentLoaded", function () {
    document.getElementById("searchBox").value = ""; // Garante que a pesquisa inicia vazia

    // Verifica se há uma notificação armazenada no localStorage ao carregar a página
    let mensagemSalva = localStorage.getItem("notificacaoMensagem");
    let tipoSalvo = localStorage.getItem("notificacaoTipo");

    if (mensagemSalva) {
        mostrarNotificacao(mensagemSalva, tipoSalvo);
        localStorage.removeItem("notificacaoMensagem"); // Remove a mensagem após exibir
        localStorage.removeItem("notificacaoTipo");
    }
});

let alunoID, acaoAtual;

// 🔍 **Filtro de Pesquisa Dinâmica**
function filtrarAlunos() {
    let input = document.getElementById("searchBox").value.toLowerCase();
    let linhas = document.querySelectorAll("#alunosTable tbody tr");

    linhas.forEach((linha) => {
        let nome = linha.cells[1].textContent.toLowerCase();
        let curso = linha.cells[2].textContent.toLowerCase();
        let instituicao = linha.cells[3].textContent.toLowerCase();

        linha.style.display = (nome.includes(input) || curso.includes(input) || instituicao.includes(input)) ? "" : "none";
    });
}

// 🟢🔴 **Confirmação para Ativar/Desativar**
function confirmarAcao(id, acao) {
    alunoID = id;
    acaoAtual = acao;
    document.getElementById("popupTitulo").innerText = `Confirmar ${acao}`;
    document.getElementById("popupConfirmacao").style.display = "flex";
}

// 🔄 **Executar Ativação/Desativação e Atualizar**
function executarAcao() {
    fetch(`acoes_aluno.php?id=${alunoID}&acao=${acaoAtual}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                localStorage.setItem("notificacaoMensagem", "Alteração realizada com sucesso!");
                localStorage.setItem("notificacaoTipo", "success");
                location.reload(); // Atualiza a página automaticamente mantendo a notificação
            } else {
                mostrarNotificacao("Erro ao alterar status.", "error");
            }
        })
        .catch(error => mostrarNotificacao("Erro ao conectar com o servidor.", "error"));

    fecharPopup();
}

// 🗑 **Confirmação para Exclusão com Senha**
function confirmarExclusao(id) {
    alunoID = id;
    document.getElementById("popupExclusao").style.display = "flex";
}

// 🚨 **Executar Exclusão Somente com Senha Correta**
function executarExclusao() {
    let senha = document.getElementById("senhaConfirmacao").value.trim();

    if (senha !== "1234") {
        mostrarNotificacao("Senha incorreta! A exclusão não foi realizada.", "error");
        return;
    }

    fetch(`acoes_aluno.php?id=${alunoID}&acao=excluir`, { method: "POST" })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                localStorage.setItem("notificacaoMensagem", "Aluno excluído com sucesso!");
                localStorage.setItem("notificacaoTipo", "success");
                location.reload(); // Atualiza mantendo a notificação
            } else {
                mostrarNotificacao("Erro ao excluir aluno.", "error");
            }
        })
        .catch(error => mostrarNotificacao("Erro ao conectar com o servidor.", "error"));

    fecharPopup();
}

// ❌ **Fechar Popups**
function fecharPopup() {
    document.getElementById("popupConfirmacao").style.display = "none";
    document.getElementById("popupExclusao").style.display = "none";
}

// ✏ **Redireciona para Editar Aluno**
function editarAluno(id) {
    window.location.href = `editar_aluno.php?id=${id}`;
}

// 🔔 **Função para exibir a notificação personalizada**
function mostrarNotificacao(mensagem, tipo = "success") {
    let notificacao = document.getElementById("notification");
    notificacao.textContent = mensagem;
    notificacao.classList.remove("hidden", "error", "show");

    if (tipo === "error") {
        notificacao.classList.add("error");
    }

    notificacao.classList.add("show");

    // Remove a notificação após 5 segundos
    setTimeout(() => {
        notificacao.classList.remove("show");
        setTimeout(() => {
            notificacao.classList.add("hidden");
        }, 500); // Esconde suavemente após 5s
    }, 5000);
}
