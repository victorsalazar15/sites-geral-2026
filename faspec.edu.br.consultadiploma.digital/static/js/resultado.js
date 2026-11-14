// static/js/resultado.js - Versão completa e funcional

document.addEventListener("DOMContentLoaded", function () {

    // 1. Toggle dos blocos "Dados da IES" e "Dados do Curso"
    const toggleButtons = document.querySelectorAll(".toggle-button");

    toggleButtons.forEach(button => {
        button.addEventListener("click", function () {
            const targetId = this.getAttribute("data-target");
            const content = document.getElementById(targetId);

            if (content) {
                // Toggle: abre/fecha o bloco
                if (content.classList.contains("show")) {
                    content.classList.remove("show");
                    this.classList.remove("active"); // opcional: muda estilo do botão
                } else {
                    // Fecha outros abertos (opcional, mas melhora UX)
                    document.querySelectorAll(".details-content.show").forEach(el => {
                        el.classList.remove("show");
                    });
                    document.querySelectorAll(".toggle-button.active").forEach(el => {
                        el.classList.remove("active");
                    });

                    content.classList.add("show");
                    this.classList.add("active");
                }
            }
        });
    });

    // 2. Verificação de existência de arquivos antes de download
    const botoesDownload = document.querySelectorAll(".xml-button, .rvdd-button");

    botoesDownload.forEach(botao => {
        botao.addEventListener("click", async function (e) {
            const url = this.getAttribute("href");

            // Se for botão desabilitado (sem href), não faz nada
            if (!url || url === "#" || url === "null") {
                e.preventDefault();
                mostrarMensagemIndisponivel(this);
                return;
            }

            try {
                const resposta = await fetch(url, { method: "HEAD" });

                if (!resposta.ok) {
                    e.preventDefault();
                    mostrarMensagemIndisponivel(this);
                }
                // Se OK, deixa o link prosseguir normalmente (download)

            } catch (err) {
                e.preventDefault();
                mostrarMensagemIndisponivel(this);
            }
        });
    });
});

// Função de alerta de documento indisponível
function mostrarMensagemIndisponivel(botao) {
    // Evita duplicar mensagens
    if (botao.nextElementSibling && botao.nextElementSibling.classList.contains("doc-indisponivel")) {
        return;
    }

    const aviso = document.createElement("div");
    aviso.className = "doc-indisponivel";
    aviso.innerText = "Documento ainda não disponível.";

    botao.insertAdjacentElement("afterend", aviso);

    // Remove após 4 segundos com fade out
    setTimeout(() => {
        aviso.classList.add("sumindo");
        setTimeout(() => {
            aviso.remove();
        }, 500); // tempo da animação CSS
    }, 4000);
}
