document.addEventListener("DOMContentLoaded", function () {
    // 🔹 Abertura e Fechamento Suave das Seções de Detalhes
    document.querySelectorAll(".toggle-button").forEach(button => {
        button.addEventListener("click", function () {
            let target = document.getElementById(this.dataset.target);

            if (!target) return;

            if (!target.classList.contains("open")) {
                // Fecha qualquer outra seção aberta antes de abrir a nova
                document.querySelectorAll(".details-content").forEach(content => {
                    content.style.maxHeight = "0px";
                    content.classList.remove("open");
                });

                document.querySelectorAll(".toggle-button").forEach(btn => {
                    btn.classList.remove("active");
                });

                // Abre suavemente a seção
                target.style.display = "block";
                target.style.maxHeight = target.scrollHeight + "px";
                target.classList.add("open");
                this.classList.add("active");
            } else {
                // Fecha suavemente a seção
                target.style.maxHeight = "0px";
                setTimeout(() => {
                    target.style.display = "none";
                }, 300);
                target.classList.remove("open");
                this.classList.remove("active");
            }
        });
    });

    // 🔹 Botões de Download com Alerta Caso o Arquivo Não Esteja Disponível
    document.querySelectorAll(".download-button").forEach(button => {
        button.addEventListener("click", function () {
            let filePath = this.getAttribute("data-file");
            let fileType = this.getAttribute("data-type");

            if (!filePath || filePath === "NULL") {
                mostrarAlerta(`O arquivo de ${fileType} ainda não está disponível.`);
            } else {
                window.location.href = filePath;
            }
        });
    });
});

// 🔹 Função para Exibir Notificações Personalizadas
function mostrarAlerta(mensagem) {
    let alerta = document.createElement("div");
    alerta.className = "custom-alert";
    alerta.innerHTML = mensagem;

    document.body.appendChild(alerta);

    setTimeout(() => {
        alerta.style.opacity = "0";
        setTimeout(() => {
            alerta.remove();
        }, 300);
    }, 2000);
}
