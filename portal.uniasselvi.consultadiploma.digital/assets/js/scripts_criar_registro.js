document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("registroForm");
    const cpfInput = document.getElementById("cpf");
    const submitButton = form.querySelector("button[type='submit']");
    const fileInputs = form.querySelectorAll("input[type='file']");
    
    // Encapsular os popups no contexto específico do registro
    const popupConfirmacao = document.getElementById("popupConfirmacaoRegistro");
    const confirmarEnvio = document.getElementById("confirmarEnvioRegistro");
    const cancelarEnvio = document.getElementById("cancelarEnvioRegistro");

    const popupSucesso = document.getElementById("popupRegistroSucesso");
    const codigoConsultaSpan = document.getElementById("codigoConsulta");

    // 🔹 Restaurar valores dos campos ao carregar a página
    restaurarCampos();

    // 🔹 Salvar valores digitados para manter após reload
    form.querySelectorAll("input, textarea, select").forEach(campo => {
        campo.addEventListener("input", () => salvarCampo(campo));
    });

    // 🔹 Validação do CPF
    function validarCPF(cpf) {
        cpf = cpf.replace(/\D/g, "");
        if (cpf.length !== 11) return false;
        let soma = 0, resto;

        for (let i = 0; i < 9; i++) soma += parseInt(cpf.charAt(i)) * (10 - i);
        resto = (soma * 10) % 11;
        if (resto === 10 || resto === 11) resto = 0;
        if (resto !== parseInt(cpf.charAt(9))) return false;

        soma = 0;
        for (let i = 0; i < 10; i++) soma += parseInt(cpf.charAt(i)) * (11 - i);
        resto = (soma * 10) % 11;
        if (resto === 10 || resto === 11) resto = 0;
        if (resto !== parseInt(cpf.charAt(10))) return false;

        return true;
    }

    cpfInput.addEventListener("blur", function () {
        if (!validarCPF(cpfInput.value)) {
            persistirNotificacao("CPF inválido. Digite um CPF válido.", "error");
            cpfInput.value = "";
            salvarCampo(cpfInput);
        }
    });

    // 🔹 Confirmação antes do envio do formulário (Popup)
    form.addEventListener("submit", function (event) {
        event.preventDefault(); // Evita o envio imediato

        let camposObrigatorios = form.querySelectorAll("input[required], textarea[required], select[required]");
        let preenchido = true;

        camposObrigatorios.forEach(campo => {
            if (!campo.value.trim()) {
                preenchido = false;
                campo.style.border = "2px solid red"; // Destaca campos vazios
                setTimeout(() => campo.style.border = "", 2000);
            }
        });

        if (!preenchido) {
            persistirNotificacao("Preencha todos os campos obrigatórios antes de enviar.", "error");
            return;
        }

        // Exibe o popup de confirmação
        popupConfirmacao.classList.remove("hidden");
        popupConfirmacao.classList.add("show");
    });

    // 🔹 Confirma e envia o formulário ao clicar em "Sim"
    confirmarEnvio.addEventListener("click", function () {
        submitButton.innerText = "Enviando...";
        submitButton.disabled = true;

        // Fecha o pop-up de confirmação
        popupConfirmacao.classList.remove("show");
        popupConfirmacao.classList.add("hidden");

        // Enviar o formulário via AJAX
        let formData = new FormData(form);
        fetch("salvar_registro.php", {
            method: "POST",
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                codigoConsultaSpan.textContent = data.codigoConsulta;
                popupSucesso.classList.remove("hidden");
                popupSucesso.classList.add("show");
                limparCamposSalvos();
            } else {
                persistirNotificacao("Erro ao salvar registro: " + data.error, "error");
            }
        })
        .catch(error => console.error("Erro:", error));
    });

    // 🔹 Cancela o envio ao clicar em "Cancelar"
    cancelarEnvio.addEventListener("click", function () {
        popupConfirmacao.classList.remove("show");
        popupConfirmacao.classList.add("hidden");
    });

    // 🔹 Fechar popup de sucesso
    window.fecharPopupRegistro = function () {
        popupSucesso.classList.remove("show");
        popupSucesso.classList.add("hidden");
    };

    // 🔹 Copiar código de consulta
    window.copiarCodigoConsulta = function () {
        navigator.clipboard.writeText(codigoConsultaSpan.textContent).then(() => {
            persistirNotificacao("Código copiado com sucesso!", "success");
        }).catch(() => {
            persistirNotificacao("Erro ao copiar código.", "error");
        });
    };

    // 🔄 **Exibir notificação ao carregar a página**
    let notificacaoData = JSON.parse(localStorage.getItem("notificacao"));
    if (notificacaoData && Date.now() - notificacaoData.tempo < 5000) {
        mostrarNotificacao();
    } else {
        localStorage.removeItem("notificacao");
    }

    // 🔹 **Salvar os campos preenchidos localmente**
    function salvarCampo(campo) {
        localStorage.setItem(`campo_${campo.name}`, campo.value);
    }

    // 🔄 **Restaurar os campos preenchidos ao carregar**
    function restaurarCampos() {
        form.querySelectorAll("input, textarea, select").forEach(campo => {
            let valorSalvo = localStorage.getItem(`campo_${campo.name}`);
            if (valorSalvo) {
                campo.value = valorSalvo;
            }
        });
    }

    // 🧹 **Limpar os campos salvos após envio**
    function limparCamposSalvos() {
        form.querySelectorAll("input, textarea, select").forEach(campo => {
            localStorage.removeItem(`campo_${campo.name}`);
        });
    }
});
