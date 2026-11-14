let dadosOriginais = {};

// Habilita a edição do campo
function habilitarEdicao(campo) {
    let input = document.querySelector(`input[name="${campo}"]`);
    if (!dadosOriginais[campo]) {
        dadosOriginais[campo] = input.value; // Salva o valor original
    }
    input.disabled = false;
    input.focus();

    // Aplica máscara para campos de data
    if (campo.includes("data")) {
        input.addEventListener("input", aplicarMascaraData);
    }
}

// Cancela a edição e restaura os valores originais
function cancelarEdicao() {
    for (let campo in dadosOriginais) {
        let input = document.querySelector(`input[name="${campo}"]`);
        input.value = dadosOriginais[campo];
        input.disabled = true;
    }
    dadosOriginais = {};
}

// Aplica máscara no campo de data (DD/MM/YYYY)
function aplicarMascaraData(event) {
    let valor = event.target.value.replace(/\D/g, ""); // Remove caracteres não numéricos

    if (valor.length >= 2) {
        valor = valor.substring(0, 2) + "/" + valor.substring(2);
    }
    if (valor.length >= 5) {
        valor = valor.substring(0, 5) + "/" + valor.substring(5, 9);
    }

    event.target.value = valor.substring(0, 10); // Limita a 10 caracteres (DD/MM/YYYY)
}

// Converte datas para o formato SQL (YYYY-MM-DD)
function converterDataParaSQL(data) {
    let partes = data.split("/");
    if (partes.length === 3) {
        return `${partes[2]}-${partes[1]}-${partes[0]}`;
    }
    return data;
}

// Salva a edição via AJAX
function salvarEdicao() {
    let formData = new FormData(document.getElementById("editarAlunoForm"));

    // Converte campos de data antes de enviar
    formData.forEach((valor, chave) => {
        if (chave.includes("data")) {
            formData.set(chave, converterDataParaSQL(valor));
        }
    });

    fetch("salvar_edicao_aluno.php", {
        method: "POST",
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            persistirNotificacao("Alteração salva com sucesso!", "success");
            document.querySelectorAll("input").forEach(input => input.disabled = true);
            dadosOriginais = {}; // Limpa dados originais após salvar
            location.reload(); // Recarrega a página automaticamente
        } else {
            persistirNotificacao("Erro ao salvar alteração: " + data.error, "error");
        }
    })
    .catch(error => console.error("Erro:", error));
}

// Enviar upload dos documentos feito
function enviarArquivo(campo) {
    let inputFile = document.getElementById(campo);
    let formData = new FormData();
    formData.append(campo, inputFile.files[0]);
    formData.append('id', document.querySelector('input[name="id"]').value);

    fetch("upload_arquivo.php", {
        method: "POST",
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        let statusDiv = document.getElementById(`status_${campo}`);
        if (data.success) {
            statusDiv.innerHTML = `<span style="color: green;">✔ Upload realizado com sucesso!</span>`;
        } else {
            statusDiv.innerHTML = `<span style="color: red;">❌ Erro: ${data.error}</span>`;
        }
    })
    .catch(error => console.error("Erro:", error));
}

// 🔔 **Exibir Notificação Persistente**
function persistirNotificacao(mensagem, tipo = "success") {
    localStorage.setItem("notificacao", JSON.stringify({ mensagem, tipo }));
}

// 🔔 **Exibir a notificação na tela**
function mostrarNotificacao() {
    let notificacaoData = JSON.parse(localStorage.getItem("notificacao"));
    if (!notificacaoData) return;

    let notificacao = document.getElementById("notification");
    notificacao.textContent = notificacaoData.mensagem;
    notificacao.classList.remove("hidden", "error", "show");

    if (notificacaoData.tipo === "error") {
        notificacao.classList.add("error");
    }

    notificacao.classList.add("show");

    // Remove a notificação após 5 segundos
    setTimeout(() => {
        notificacao.classList.remove("show");
        setTimeout(() => {
            notificacao.classList.add("hidden");
            localStorage.removeItem("notificacao"); // Remove do localStorage após exibição
        }, 500);
    }, 5000);
}

// 🔄 **Exibir notificação ao carregar a página**
document.addEventListener("DOMContentLoaded", () => {
    mostrarNotificacao();
});
